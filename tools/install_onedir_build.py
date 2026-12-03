"""Install a staged PyInstaller one-dir build beside the portable env.

Old desktop files are moved into ignored build/retired-desktop, never deleted.
"""
from __future__ import annotations

from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "build").resolve()
DIST = (ROOT / "dist").resolve()


def inside(path: Path, directory: Path) -> Path:
    resolved = path.resolve(strict=False)
    if resolved == directory or directory not in resolved.parents:
        raise ValueError(f"Path must be inside {directory}: {path}")
    return resolved


def install(stage: Path) -> dict[str, str]:
    stage = inside(stage, BUILD)
    staged_exe = inside(stage / "Lazarus-Agent.exe", stage)
    staged_runtime = inside(stage / "_internal", stage)
    if not staged_exe.is_file() or not staged_runtime.is_dir():
        raise FileNotFoundError("Incomplete one-dir stage")
    if not (DIST / "env").is_dir() or not (DIST / "portable.flag").is_file():
        raise FileNotFoundError("Portable environment is not assembled beside dist")
    exe = inside(DIST / "Lazarus-Agent.exe", DIST)
    runtime = inside(DIST / "_internal", DIST)
    incoming_exe = inside(DIST / "Lazarus-Agent.exe.incoming", DIST)
    if incoming_exe.exists():
        raise FileExistsError(incoming_exe)
    backup = inside(BUILD / "retired-desktop" /
                    datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), BUILD)
    if backup.exists():
        raise FileExistsError(backup)
    backup.mkdir(parents=True)
    if exe.is_file():
        shutil.copy2(exe, backup / exe.name)
    shutil.copy2(staged_exe, incoming_exe)
    old_runtime = backup / "_internal"
    if runtime.exists():
        if not runtime.is_dir() or runtime.is_symlink():
            raise ValueError("Existing runtime is not a regular directory")
        runtime.rename(old_runtime)
    try:
        staged_runtime.rename(runtime)
        incoming_exe.replace(exe)
    except Exception:
        if runtime.exists():
            runtime.rename(backup / "failed-new-runtime")
        if old_runtime.exists():
            old_runtime.rename(runtime)
        if incoming_exe.exists():
            incoming_exe.rename(backup / "failed-new-exe")
        raise
    return {"exe": str(exe), "runtime": str(runtime), "retired": str(backup)}


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=Path, required=True)
    args = cli.parse_args()
    print(install(args.stage))
