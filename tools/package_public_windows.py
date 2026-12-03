"""Build a public Windows ZIP without Google SDK, device state, or user data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import APP_VERSION

FOLDER = "Lazarus-Agent"
ALLOWED_FILES = ("Lazarus-Agent.exe", "portable.flag", "环境自检.cmd")
MAX_RELEASE_ASSET_BYTES = 2 * 1024 ** 3


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def regular_file(path: Path, root: Path) -> None:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Not a regular release file: {path}")
    if path.resolve() != root and root not in path.resolve().parents:
        raise ValueError(f"Release file escapes source directory: {path}")
    if getattr(path.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Release file is a reparse point: {path}")


def inputs(dist: Path, readme: Path) -> dict[str, Path]:
    dist = dist.resolve(strict=True)
    internal = dist / "_internal"
    if not internal.is_dir() or internal.is_symlink():
        raise FileNotFoundError("PyInstaller one-dir runtime is required")
    runtime = dist / "env" / "webview2"
    if not (runtime / "msedgewebview2.exe").is_file():
        raise FileNotFoundError("Fixed Version WebView2 is required for the public Windows ZIP")
    if runtime.is_symlink() or (getattr(runtime.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"WebView2 runtime is a reparse point: {runtime}")
    files = {name: dist / name for name in ALLOWED_FILES}
    files["使用说明.md"] = readme.resolve(strict=True)
    for path in internal.rglob("*"):
        if path.is_symlink() or (getattr(path.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"PyInstaller runtime contains a reparse point: {path}")
        if path.is_file():
            files[(Path("_internal") / path.relative_to(internal)).as_posix()] = path
    for path in runtime.rglob("*"):
        if path.is_symlink() or (getattr(path.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"WebView2 contains a reparse point: {path}")
        if path.is_file():
            files[(Path("env/webview2") / path.relative_to(runtime)).as_posix()] = path
    for path in files.values():
        regular_file(path, dist if path != readme.resolve() else readme.resolve())
    return dict(sorted(files.items()))


def build(dist: Path, readme: Path, output: Path) -> dict:
    if output.exists():
        raise FileExistsError(f"Release candidate already exists: {output}")
    files = inputs(dist, readme)
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"schema": 1, "version": APP_VERSION, "edition": "online-runtime",
                "files": [{"path": name, "bytes": path.stat().st_size, "sha256": sha256(path)}
                          for name, path in files.items()],
                "excluded": ["android-sdk", "jre", "apktool", "runtimes", "data", "models", "output", "temp", "third-party APKs"]}
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=1, allowZip64=True) as bundle:
        bundle.writestr(FOLDER + "/", b"")
        bundle.writestr(FOLDER + "/old_apk/", b"")
        for name, path in files.items():
            bundle.write(path, FOLDER + "/" + name)
        bundle.writestr(FOLDER + "/RELEASE-MANIFEST.json",
                        json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    if output.stat().st_size >= MAX_RELEASE_ASSET_BYTES:
        raise ValueError(f"Archive exceeds GitHub's per-asset limit: {output}")
    return verify(output)


def verify(archive: Path) -> dict:
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        manifest = json.loads(bundle.read(FOLDER + "/RELEASE-MANIFEST.json"))
        expected = {FOLDER + "/", FOLDER + "/old_apk/", FOLDER + "/RELEASE-MANIFEST.json"}
        expected.update(FOLDER + "/" + item["path"] for item in manifest["files"])
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError("Public ZIP contains unexpected or duplicate entries")
        for item in manifest["files"]:
            name = FOLDER + "/" + item["path"]
            if any(name.startswith(FOLDER + "/" + banned + "/") for banned in manifest["excluded"]):
                raise ValueError(f"Private or SDK content in public ZIP: {name}")
            digest = hashlib.sha256()
            size = 0
            with bundle.open(name) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
                    size += len(chunk)
            if size != item["bytes"] or digest.hexdigest() != item["sha256"]:
                raise ValueError(f"Public ZIP checksum mismatch: {name}")
    return {"archive": str(archive.resolve()), "bytes": archive.stat().st_size,
            "sha256": sha256(archive), "version": manifest["version"],
            "file_count": len(manifest["files"]), "exe_sha256": next(
                item["sha256"] for item in manifest["files"] if item["path"] == "Lazarus-Agent.exe")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--readme", type=Path, default=ROOT / "公开版使用说明.md")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "交付" / f"Lazarus-Agent-windows-x64-online-v{APP_VERSION}.zip")
    args = parser.parse_args()
    print(json.dumps(build(args.dist, args.readme, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
