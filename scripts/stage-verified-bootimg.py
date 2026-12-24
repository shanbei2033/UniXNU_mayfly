#!/usr/bin/env python3
"""Stage a boot image only when boot.json matches its bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--menu-only", action="store_true", help="require a boot image with no payload")
    args = parser.parse_args()
    if not args.image.is_file() or not args.report.is_file():
        parser.error("boot.img or boot.json is missing")
    evidence = json.loads(args.report.read_text())
    digest = hashlib.sha256(args.image.read_bytes()).hexdigest()
    if evidence.get("header_version") != 4:
        parser.error("boot.json does not report Android boot header v4")
    if evidence.get("image_sha256") != digest or evidence.get("image_bytes") != args.image.stat().st_size:
        parser.error("boot.img does not match the boot.json hash and size")
    if evidence.get("hardware_tested") is not False:
        parser.error("boot.json hardware_tested field is missing or unexpected")
    if args.menu_only and evidence.get("payload_included") is not False:
        parser.error("menu-only artifact must have payload_included=false")
    args.destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.image, args.destination / "boot.img")
    shutil.copyfile(args.report, args.destination / "boot.json")
    (args.destination / "boot.img.sha256").write_text(f"{digest}  boot.img\n")
    print(f"verified boot image staged: {args.image.stat().st_size} bytes sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
