"""Host tests for the mayfly Mu-Silicium overlay preflight."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('prepare_mayfly_uefi', ROOT / 'scripts/prepare-mayfly-uefi.py')
PREPARE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(PREPARE)


def git(directory: Path, *args: str) -> str:
    result = subprocess.run(
        ['git', '-C', str(directory), *args],
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


class PrepareMayflyUefiTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'Mu-Silicium'
        self.overlay = Path(temporary.name) / 'overlay'
        self.root.mkdir()
        self.overlay.mkdir()
        git(self.root, 'init', '-q')
        git(self.root, 'config', 'user.name', 'UniXNU test')
        git(self.root, 'config', 'user.email', 'unixnu-test@example.invalid')

        for relative in PREPARE.REQUIRED_TARGET_FILES:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('upstream\n')
        for relative in PREPARE.REQUIRED_TARGET_DIRS:
            (self.root / relative).mkdir(parents=True, exist_ok=True)

        (self.overlay / 'BootShim').mkdir(parents=True)
        (self.overlay / 'BootShim/BootShim.S').write_text('mayfly boot shim\n')
        (self.overlay / 'Resources/Configs').mkdir(parents=True)
        (self.overlay / 'Resources/Configs/mayfly.toml').write_text('[uefi_fd]\nbase = 1\nsize = 2\n')
        (self.overlay / 'Platforms/Xiaomi/mayflyPkg').mkdir(parents=True)
        (self.overlay / 'Platforms/Xiaomi/mayflyPkg/mayfly.dsc').write_text('mayfly package\n')
        git(self.root, 'add', '.')
        git(self.root, 'commit', '-qm', 'upstream fixture')

    def prepare(self, **kwargs):
        options = {
            'required_submodules': (),
            'required_vendor_raw': (),
        }
        options.update(kwargs)
        return PREPARE.prepare(
            self.root,
            self.overlay,
            expected_commit=None,
            **options,
        )

    def test_copy_is_idempotent_and_installs_config(self):
        changed = self.prepare()
        self.assertEqual(set(changed), {
            Path('BootShim/BootShim.S'),
            Path('Resources/Configs/mayfly.toml'),
            Path('Platforms/Xiaomi/mayflyPkg/mayfly.dsc'),
        })
        self.assertEqual((self.root / 'Resources/Configs/mayfly.toml').read_text().splitlines()[0], '[uefi_fd]')
        self.assertEqual(self.prepare(), [])

    def test_local_edit_is_not_overwritten(self):
        self.prepare()
        target = self.root / 'BootShim/BootShim.S'
        target.write_text('local edit\n')
        with self.assertRaisesRegex(PREPARE.OverlayError, 'local changes'):
            self.prepare()
        self.assertEqual(target.read_text(), 'local edit\n')

    def test_previous_overlay_copy_can_be_updated(self):
        self.prepare()
        source = self.overlay / 'BootShim/BootShim.S'
        source.write_text('new mayfly boot shim\n')
        self.prepare()
        self.assertEqual((self.root / 'BootShim/BootShim.S').read_text(), 'new mayfly boot shim\n')

    def test_existing_untracked_file_is_not_overwritten(self):
        target = self.root / 'Platforms/Xiaomi/mayflyPkg/mayfly.dsc'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('untracked local file\n')
        with self.assertRaisesRegex(PREPARE.OverlayError, 'local changes'):
            self.prepare()
        self.assertEqual(target.read_text(), 'untracked local file\n')

    def test_blob_free_default_does_not_require_vendor_raw(self):
        changed = PREPARE.prepare(
            self.root, self.overlay, expected_commit=None, required_submodules=(),
        )
        self.assertEqual(len(changed), 3)

    def test_missing_external_inputs_are_reported_after_copy(self):
        with self.assertRaisesRegex(PREPARE.OverlayError, 'missing-submodule.*missing.cfg'):
            self.prepare(
                required_submodules=(Path('missing-submodule'),),
                required_vendor_raw=(Path('missing.cfg'),),
            )
        self.assertTrue((self.root / 'Resources/Configs/mayfly.toml').is_file())


if __name__ == '__main__':
    unittest.main()
