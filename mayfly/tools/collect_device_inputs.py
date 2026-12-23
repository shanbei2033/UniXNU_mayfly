#!/usr/bin/env python3
"""Collect read-only mayfly hardware facts from an Android boot over ADB.

All output goes under the repository's ignored out/ directory. The tool does
not run su, write partitions, install anything, or change the phone.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "out" / "mayfly-reference"
PROPERTIES = (
    "ro.product.device",
    "ro.product.model",
    "ro.boot.hardware",
    "ro.build.version.release",
    "ro.build.version.sdk",
    "ro.build.version.incremental",
    "ro.vendor.build.fingerprint",
)


def run(command: list[str], timeout: int = 15) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=False)


def save_command(out: Path, name: str, command: list[str], timeout: int = 15) -> str:
    result = run(command, timeout)
    body = result.stdout
    if result.stderr:
        body += b"\n--- stderr ---\n" + result.stderr
    if not body:
        body = b"(no output)\n"
    (out / name).write_bytes(body)
    state = "ok" if result.returncode == 0 else f"exit {result.returncode}"
    safe_command = command.copy()
    if "-s" in safe_command:
        index = safe_command.index("-s")
        if index + 1 < len(safe_command):
            safe_command[index + 1] = "<device>"
    return f"{state}: {' '.join(safe_command)}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="ADB serial when more than one device is connected")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="output folder (default: ignored out/mayfly-reference)")
    args = parser.parse_args()

    adb = shutil.which("adb")
    if not adb:
        parser.error("adb is not on PATH; install Android Platform Tools first")
    try:
        devices = run([adb, "devices"], timeout=5)
    except subprocess.TimeoutExpired:
        parser.error("adb did not respond; check the Android Platform Tools install")
    entries = [line.split()[0] for line in devices.stdout.decode(errors="replace").splitlines()[1:]
               if line.split() and line.split()[1] == "device"]
    if devices.returncode != 0:
        parser.error("adb devices failed; restart the Platform Tools server and try again")
    if args.serial:
        if args.serial not in entries:
            parser.error(f"ADB device {args.serial!r} is not authorized and online")
        serial = args.serial
    elif len(entries) == 1:
        serial = entries[0]
    elif not entries:
        parser.error("no authorized Android device found; boot mayfly into Android and enable USB debugging")
    else:
        parser.error("more than one Android device is connected; pass --serial <adb-id>")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.output.expanduser().resolve() / stamp
    out.mkdir(parents=True, exist_ok=False)
    prefix = [adb, "-s", serial]
    records = [f"UTC: {stamp}", "Access: ADB reads only; no root or partition writes.",
               f"Output: {out}"]

    prop_text = []
    for key in PROPERTIES:
        command = prefix + ["shell", "getprop", key]
        result = run(command)
        value = result.stdout.decode(errors="replace").strip()
        prop_text.append(f"{key}={value if value else '<unavailable>'}")
        records.append(f"{'ok' if result.returncode == 0 else 'failed'}: getprop {key}")
    (out / "device-properties.txt").write_text("\n".join(prop_text) + "\n", encoding="utf-8")

    for name, shell_command in (
        ("meminfo.txt", "cat /proc/meminfo"),
        ("iomem.txt", "cat /proc/iomem"),
        ("block-by-name.txt", "ls -l /dev/block/by-name"),
        ("userdata-bytes.txt", "blockdev --getsize64 /dev/block/by-name/userdata"),
    ):
        records.append(save_command(out, name, prefix + ["shell", shell_command]))

    # Binary-safe capture. A permission error is saved as a text note; it is
    # not silently replaced with another phone's or a stock DTS file.
    fdt_result = run(prefix + ["exec-out", "cat", "/sys/firmware/fdt"], timeout=15)
    if fdt_result.returncode == 0 and len(fdt_result.stdout) >= 40 and fdt_result.stdout[:4] == bytes.fromhex("d00dfeed"):
        fdt_path = out / "mayfly-live.dtb"
        fdt_path.write_bytes(fdt_result.stdout)
        digest = hashlib.sha256(fdt_result.stdout).hexdigest()
        records.append(f"ok: live FDT {fdt_path.name}, {len(fdt_result.stdout)} bytes, sha256 {digest}")
    else:
        detail = (fdt_result.stderr or fdt_result.stdout).decode(errors="replace").strip()
        (out / "live-fdt-unavailable.txt").write_text(
            "ADB could not read /sys/firmware/fdt without root. No root command was run.\n"
            + (detail + "\n" if detail else ""), encoding="utf-8")
        records.append("unavailable: /sys/firmware/fdt (the phone may require an owner-approved read-only root shell)")

    fastboot = shutil.which("fastboot")
    if fastboot:
        result = run([fastboot, "devices"], timeout=5)
        found = [line for line in result.stdout.decode(errors="replace").splitlines() if line.strip()]
        if found:
            records.append("ok: fastboot device detected; use fastboot getvar product and getvar current-slot while it remains connected")
        else:
            records.append("not in fastboot mode during this Android-side collection")

    (out / "collection.txt").write_text("\n".join(records) + "\n", encoding="utf-8")
    print(f"Read-only device inventory saved to {out}")
    print("Review device-properties.txt, meminfo.txt, iomem.txt, block-by-name.txt and mayfly-live.dtb.")
    if (out / "live-fdt-unavailable.txt").exists():
        print("The live FDT needs an owner-approved read-only capture; the tool did not request root.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
