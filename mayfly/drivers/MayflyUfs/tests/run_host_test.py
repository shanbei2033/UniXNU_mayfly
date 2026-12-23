#!/usr/bin/env python3
"""Build and run the mayfly SMMU planner host test.

The repository is often checked from Windows, where the Visual Studio C++
compiler may be installed but not present in PATH.  This runner finds that
toolchain through vswhere and enters the normal VS developer environment.  On
macOS and Linux it uses CXX, clang++, g++, or c++ in that order.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[4]
SOURCE = Path(__file__).resolve().with_name("SmmuTakeoverHost.cpp")


def _vsdevcmd() -> Path | None:
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", ""))
        / "Microsoft Visual Studio/Installer/vswhere.exe",
        Path(os.environ.get("ProgramFiles", ""))
        / "Microsoft Visual Studio/Installer/vswhere.exe",
    ]
    for vswhere in candidates:
        if not vswhere.is_file():
            continue
        result = subprocess.run(
            [str(vswhere), "-latest", "-products", "*", "-property", "installationPath"],
            check=False,
            capture_output=True,
            text=True,
        )
        for line in result.stdout.splitlines():
            root = Path(line.strip())
            candidate = root / "Common7/Tools/VsDevCmd.bat"
            if candidate.is_file():
                return candidate
    return None


def _compile(output: Path) -> tuple[list[str], str]:
    requested = os.environ.get("CXX")
    compiler = shutil.which(requested) if requested else None
    if requested and not compiler:
        raise RuntimeError(f"CXX 指定的编译器不存在：{requested}")
    if not compiler:
        for name in ("clang++", "g++", "c++", "cl"):
            compiler = shutil.which(name)
            if compiler:
                break
    if not compiler:
        if os.name == "nt":
            devcmd = _vsdevcmd()
            if devcmd is not None:
                return _msvc_command(output, devcmd)
        raise RuntimeError(
            "找不到 C++17 编译器；请安装 clang++/g++，或在 Visual Studio Developer Command Prompt 中运行。"
        )

    name = Path(compiler).name.lower()
    if name in {"cl", "cl.exe"}:
        devcmd = _vsdevcmd()
        if devcmd is None:
            raise RuntimeError("找到 cl.exe，但没有找到 Visual Studio 的 VsDevCmd.bat")
        return _msvc_command(output, devcmd)
    return [
        compiler,
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Werror",
        str(SOURCE),
        "-o",
        str(output),
    ], compiler


def _msvc_command(output: Path, devcmd: Path) -> tuple[list[str], str]:
    batch = output.with_suffix(".cmd")
    batch.write_text(
        "@echo off\r\n"
        f'call "{devcmd}" -arch=x64\r\n'
        f'cl /nologo /std:c++17 /EHsc /W4 /WX "{SOURCE}" /Fe:"{output}"\r\n'
        "exit /b %errorlevel%\r\n",
        encoding="ascii",
    )
    return ["cmd", "/d", "/c", str(batch)], "MSVC via VsDevCmd"


def main() -> int:
    build_dir = ROOT / "out/mayfly-ufs-host"
    build_dir.mkdir(parents=True, exist_ok=True)
    output = build_dir / ("smmu-host.exe" if os.name == "nt" else "smmu-host")
    try:
        command, compiler = _compile(output)
    except RuntimeError as error:
        print(f"host test unavailable: {error}", file=sys.stderr)
        return 2
    print(f"compiler: {compiler}", flush=True)
    subprocess.run(command, cwd=build_dir, check=True)
    subprocess.run([str(output)], cwd=build_dir, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
