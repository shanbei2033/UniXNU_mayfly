#!/usr/bin/env python3
"""Install the mayfly board overlay into a pinned Mu-Silicium checkout."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OVERLAY = ROOT / 'mayfly' / 'uefi' / 'overlay'
PINNED_MU_SILICIUM_COMMIT = '96d84defd36bc14748b9d5655cdb9aa9ac7e8035'
OVERLAY_MANIFEST = '.unixnu-mayfly-overlay.json'

REQUIRED_TARGET_FILES = (
    Path('BootShim/BootShim.S'),
    Path('Silicon/Silicium/SiliciumPkg/Sec/AArch64/ModuleEntryPoint.S'),
    Path('Silicon/Silicium/SiliciumPkg/Sec/Sec.c'),
)
REQUIRED_TARGET_DIRS = (
    Path('Platforms/Xiaomi'),
    Path('Resources/Configs'),
    Path('Silicon/Qualcomm'),
    Path('Silicon/Silicium'),
)

# These are the submodules requested by mayfly/board.toml. They are checked
# after the text overlay is installed so the board files remain available.
REQUIRED_SUBMODULES = (
    Path('Common/Mu'),
    Path('Common/Mu_OEM_Sample'),
    Path('Mu_Basecore'),
    Path('Silicium-ACPI'),
    Path('Silicon/Silicium/OpensslPkg/Library/OpensslLib/openssl'),
)

# The default mayfly board is blob-free, so RAW.inc omits these files. The
# strict command-line mode still checks them for a non-blob-free build.
REQUIRED_VENDOR_RAW = (
    Path('Binaries/mayfly/RawFiles/SecParti.cfg'),
    Path('Binaries/mayfly/RawFiles/uefipil.cfg'),
    Path('Binaries/mayfly/RawFiles/QcomChargerCfg.cfg'),
)


class OverlayError(RuntimeError):
    """A user-facing preflight failure."""


def _git(uefi: Path, *args: str) -> str:
    result = subprocess.run(
        ['git', '-C', str(uefi), *args],
        text=True,
        capture_output=True,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise OverlayError(f'git {" ".join(args)} failed: {detail}')
    return result.stdout.strip()


def _relative_files(overlay: Path) -> list[Path]:
    if not overlay.is_dir():
        raise OverlayError(f'mayfly UEFI overlay is missing: {overlay}')
    files = []
    for path in sorted(overlay.rglob('*')):
        if path.is_symlink():
            raise OverlayError(f'UEFI overlay cannot contain symlinks: {path}')
        if path.is_file():
            files.append(path.relative_to(overlay))
    if not files:
        raise OverlayError(f'mayfly UEFI overlay is empty: {overlay}')
    return files


def _check_checkout(uefi: Path, expected_commit: str | None) -> None:
    if not uefi.is_dir():
        raise OverlayError(f'Mu-Silicium checkout does not exist: {uefi}')
    if not (uefi / '.git').exists():
        raise OverlayError(f'not a Mu-Silicium git checkout: {uefi}')
    top = Path(_git(uefi, 'rev-parse', '--show-toplevel')).resolve()
    if top != uefi.resolve():
        raise OverlayError(f'UNIXNU_UEFI must point to the checkout root, not {uefi}')
    actual = _git(uefi, 'rev-parse', 'HEAD')
    if expected_commit and actual != expected_commit:
        raise OverlayError(f'{uefi}: expected Mu-Silicium commit {expected_commit}, found {actual}')
    missing = [str(path) for path in REQUIRED_TARGET_FILES if not (uefi / path).is_file()]
    missing += [str(path) for path in REQUIRED_TARGET_DIRS if not (uefi / path).is_dir()]
    if missing:
        raise OverlayError(f'{uefi}: required Mu-Silicium paths are missing: {", ".join(missing)}')


def _path_is_dirty(uefi: Path, relative: Path) -> bool:
    tracked = subprocess.run(
        ['git', '-C', str(uefi), 'ls-files', '--error-unmatch', '--', str(relative)],
        text=True,
        capture_output=True,
        check=False,
    )
    if tracked.returncode:
        # An existing untracked or ignored file is still a local edit. Do not
        # replace it merely because git status hides ignored paths.
        return True
    result = subprocess.run(
        ['git', '-C', str(uefi), 'status', '--porcelain=v1', '--untracked-files=all', '--', str(relative)],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise OverlayError(f'git status failed for {relative}: {detail}')
    return bool(result.stdout.strip())


def _load_manifest(uefi: Path) -> dict[str, str]:
    path = uefi / OVERLAY_MANIFEST
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as error:
        raise OverlayError(f'invalid overlay manifest {path}: {error}') from error
    files = data.get('files', {})
    if not isinstance(files, dict):
        raise OverlayError(f'invalid overlay manifest {path}')
    hashes = {}
    for key, value in files.items():
        if not isinstance(key, str):
            raise OverlayError(f'invalid overlay manifest {path}')
        if isinstance(value, str):
            hashes[key] = value
        elif isinstance(value, dict) and isinstance(value.get('target_sha256'), str):
            hashes[key] = value['target_sha256']
        else:
            raise OverlayError(f'invalid overlay manifest {path}')
    return hashes


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def _committed_overlay_file(overlay: Path, relative: Path) -> bytes | None:
    """Return the repository HEAD copy for the normal device overlay."""
    try:
        repo_relative = overlay.relative_to(ROOT).as_posix() + "/" + relative.as_posix()
    except ValueError:
        return None
    result = subprocess.run(
        ['git', '-C', str(ROOT), 'show', f'HEAD:{repo_relative}'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def _check_conflicts(uefi: Path, overlay: Path, files: list[Path], managed: dict[str, str]) -> None:
    conflicts = []
    for relative in files:
        source = overlay / relative
        target = uefi / relative
        if target.is_symlink():
            conflicts.append(f'{relative} (target is a symlink)')
            continue
        if not target.exists():
            if target.parent.exists() and not target.parent.is_dir():
                conflicts.append(f'{relative} (target parent is not a directory)')
            continue
        if not target.is_file():
            conflicts.append(f'{relative} (target is not a regular file)')
            continue
        if target.read_bytes() == source.read_bytes():
            continue
        # Older prepare runs installed the tracked overlay before the manifest
        # existed. Allow one migration from the repository HEAD copy.
        committed = _committed_overlay_file(overlay, relative)
        if committed is not None and target.read_bytes() == committed:
            continue
        if managed.get(relative.as_posix()) == _sha256(target):
            continue
        if _path_is_dirty(uefi, relative):
            conflicts.append(f'{relative} (existing file has local changes)')
    if conflicts:
        raise OverlayError('refusing to overwrite Mu-Silicium files with local changes: ' + '; '.join(conflicts))


def _missing_inputs(uefi: Path, required_submodules, required_vendor_raw) -> list[str]:
    missing = []
    for relative in required_submodules:
        path = uefi / relative
        if not path.is_dir() or not any(path.iterdir()):
            missing.append(f'submodule {relative}')
    for relative in required_vendor_raw:
        if not (uefi / relative).is_file():
            missing.append(f'vendor RAW file {relative}')
    return missing


def prepare(
    uefi: Path,
    overlay: Path = DEFAULT_OVERLAY,
    *,
    expected_commit: str | None = PINNED_MU_SILICIUM_COMMIT,
    required_submodules=REQUIRED_SUBMODULES,
    required_vendor_raw=(),
) -> list[Path]:
    """Copy the overlay and return changed paths.

    Missing external inputs raise after the text overlay is installed. This
    leaves the board config available while reporting the exact build blocker.
    """
    uefi = Path(uefi).expanduser().resolve()
    overlay = Path(overlay).expanduser().resolve()
    _check_checkout(uefi, expected_commit)
    files = _relative_files(overlay)
    managed = _load_manifest(uefi)
    _check_conflicts(uefi, overlay, files, managed)

    copied = []
    for relative in files:
        source = overlay / relative
        target = uefi / relative
        if target.exists() and target.read_bytes() == source.read_bytes():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied.append(relative)

    manifest = {'commit': _git(uefi, 'rev-parse', 'HEAD'),
                'files': {relative.as_posix(): {
                    'source_sha256': _sha256(overlay / relative),
                    'target_sha256': _sha256(uefi / relative),
                } for relative in files}}
    (uefi / OVERLAY_MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')

    missing = _missing_inputs(uefi, required_submodules, required_vendor_raw)
    if missing:
        raise OverlayError('mayfly UEFI overlay installed, but required build inputs are missing: ' + '; '.join(missing))
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--uefi', type=Path, default=os.environ.get('UNIXNU_UEFI'))
    # The build driver copies this script into tree/scripts, but the device
    # overlay stays in the device checkout passed as UNIXNU_DEVICE.
    device = os.environ.get('UNIXNU_DEVICE')
    parser.add_argument('--overlay', type=Path,
                        default=Path(device) / 'uefi/overlay' if device else DEFAULT_OVERLAY)
    parser.add_argument('--require-vendor-raw', action='store_true',
                        help='require the three vendor RAW files for a non-blob-free build')
    args = parser.parse_args(argv)
    if not args.uefi:
        parser.error('--uefi or UNIXNU_UEFI is required')
    try:
        copied = prepare(args.uefi, args.overlay,
                         required_vendor_raw=REQUIRED_VENDOR_RAW if args.require_vendor_raw else ())
    except OverlayError as error:
        print(f'prepare-mayfly-uefi: error: {error}', file=sys.stderr)
        return 2
    print(f'prepare-mayfly-uefi: ready ({len(copied)} files changed)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
