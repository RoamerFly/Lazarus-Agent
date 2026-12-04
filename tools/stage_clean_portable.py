"""Stage a clean, hash-checked portable dist under build/ without user state.

This copies only runtime files. The source dist is never modified, and an
existing output is never replaced. APK samples must be named explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat


ROOT = Path(__file__).resolve().parents[1]
MANDATORY_ROOT_FILES = ("Lazarus-Agent.exe", "portable.flag", "环境自检.cmd", "使用说明.md")
OPTIONAL_ROOT_FILES = ("LICENSE", "LICENSE.txt", "NOTICE", "NOTICE.txt", "第三方许可.md")
REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _safe_type(path: Path, *, directory: bool) -> None:
    info = path.lstat()
    if path.is_symlink() or getattr(info, "st_file_attributes", 0) & REPARSE_POINT:
        raise ValueError(f"重解析链接不得进入交付包: {path}")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError(f"交付源不是普通{'目录' if directory else '文件'}: {path}")


def _source_file(path: Path, source_root: Path) -> None:
    _safe_type(source_root, directory=True)
    relative = path.relative_to(source_root)
    current = source_root
    for part in relative.parts[:-1]:
        current /= part
        _safe_type(current, directory=True)
    _safe_type(path, directory=False)


def _files_under(directory: Path) -> dict[str, Path]:
    """Enumerate regular files, rejecting junctions at every depth."""
    _safe_type(directory, directory=True)
    result = {}
    pending = [directory]
    while pending:
        current = pending.pop()
        with os.scandir(current) as entries:
            for entry in sorted(entries, key=lambda row: row.name.casefold()):
                path = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                if entry.is_symlink() or getattr(info, "st_file_attributes", 0) & REPARSE_POINT:
                    raise ValueError(f"重解析链接不得进入交付包: {path}")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                elif stat.S_ISREG(info.st_mode):
                    result[path.relative_to(directory).as_posix()] = path
                else:
                    raise ValueError(f"交付源含特殊文件: {path}")
    return result


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _manifest_files(env: Path) -> tuple[dict[str, Path], dict[str, dict], str, int]:
    manifest_path = env / "manifest.json"
    _source_file(manifest_path, env)
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or manifest.get("schema") != 1 or not isinstance(manifest.get("files"), list):
        raise ValueError("便携环境清单格式无效")
    listed = {}
    folded = set()
    for item in manifest["files"]:
        if not isinstance(item, dict) or set(item) != {"path", "bytes", "sha256"}:
            raise ValueError("便携环境文件条目无效")
        name = item["path"]
        if (not isinstance(name, str) or not name or "\\" in name or ":" in name or "\0" in name or
                any(part in {"", ".", ".."} for part in name.split("/")) or
                name.startswith("/") or name.casefold() == "manifest.json" or
                name.split("/", 1)[0] not in {"android-sdk", "jre", "webview2", "apktool"}):
            raise ValueError("便携环境清单包含非法路径")
        if name.casefold() in folded:
            raise ValueError("便携环境清单包含重复路径")
        folded.add(name.casefold())
        if type(item["bytes"]) is not int or item["bytes"] < 0 or not isinstance(item["sha256"], str) or \
                len(item["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in item["sha256"]):
            raise ValueError("便携环境文件哈希或大小无效")
        listed[name] = item
    actual = _files_under(env)
    actual.pop("manifest.json", None)
    if set(listed) - set(actual) or sum(item["bytes"] for item in listed.values()) != manifest.get("bytes"):
        raise ValueError("便携环境清单缺失文件或大小不符")
    for name in listed:
        path = actual[name]
        item = listed[name]
        if path.stat().st_size != item["bytes"] or _digest(path) != item["sha256"]:
            raise ValueError(f"便携环境文件校验失败: {name}")
    selected = {name: actual[name] for name in listed}
    selected["manifest.json"] = manifest_path
    return selected, listed, hashlib.sha256(raw).hexdigest(), len(set(actual) - set(listed))


def _new_output(path: Path, build_root: Path) -> Path:
    _safe_type(build_root, directory=True)
    output = Path(os.path.normpath(path.absolute()))
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    resolved = output.resolve(strict=False)
    if resolved == build_root or build_root not in resolved.parents:
        raise ValueError("新交付目录必须位于本项目 build/ 下")
    current = output.parent
    while current != build_root and current != current.parent:
        if current.exists():
            _safe_type(current, directory=True)
        current = current.parent
    if current != build_root:
        raise ValueError("交付目录路径含有不受控的重解析位置")
    return output


def stage(output: Path, *, samples: tuple[str, ...] = (),
          dist: Path = ROOT / "dist", build_root: Path = ROOT / "build") -> dict:
    """Create a new clean directory and a sibling receipt; never touch source."""
    build_root = build_root.resolve(strict=True)
    output = _new_output(output, build_root)
    receipt_path = output.with_name(output.name + ".receipt.json")
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(receipt_path)
    dist = dist.absolute()
    _safe_type(dist, directory=True)
    if output == dist or dist in output.parents or output in dist.parents:
        raise ValueError("交付目录不得与源目录重叠")
    source_files: dict[str, Path] = {}
    for name in MANDATORY_ROOT_FILES + OPTIONAL_ROOT_FILES:
        path = dist / name
        if name in MANDATORY_ROOT_FILES or path.exists() or path.is_symlink():
            _source_file(path, dist)
            source_files[name] = path
    source_files.update({f"_internal/{relative}": file
                         for relative, file in _files_under(dist / "_internal").items()})
    env_files, listed, env_manifest_hash, ignored_env_files = _manifest_files(dist / "env")
    source_files.update({f"env/{relative}": file for relative, file in env_files.items()})
    selected = set()
    for name in samples:
        if (not isinstance(name, str) or not name.lower().endswith(".apk") or name in {"", ".", ".."} or
                Path(name).name != name or "/" in name or "\\" in name or ":" in name):
            raise ValueError("样本只能是 old_apk/ 下的 APK 文件名")
        if name.casefold() in selected:
            raise ValueError("不能重复选择样本")
        selected.add(name.casefold())
        source = dist / "old_apk" / name
        _source_file(source, dist)
        source_files[f"old_apk/{name}"] = source
    expected = {}
    for relative, source in sorted(source_files.items()):
        _source_file(source, dist)
        expected[relative] = {"bytes": source.stat().st_size,
                              "sha256": listed[relative[4:]]["sha256"]
                              if relative.startswith("env/") and relative != "env/manifest.json"
                              else _digest(source)}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir()
    (output / "old_apk").mkdir()
    for relative, source in sorted(source_files.items()):
        _source_file(source, dist)
        destination = output.joinpath(*relative.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        if destination.stat().st_size != expected[relative]["bytes"] or \
                _digest(destination) != expected[relative]["sha256"]:
            raise ValueError(f"交付副本校验失败: {relative}")
    inventory = [{"path": name, **expected[name]} for name in sorted(expected)]
    result = {"schema": 1, "source": str(dist), "output": str(output),
              "file_count": len(inventory), "bytes": sum(row["bytes"] for row in inventory),
              "exe_sha256": expected["Lazarus-Agent.exe"]["sha256"],
              "env_manifest_sha256": env_manifest_hash,
              "ignored_unlisted_env_file_count": ignored_env_files,
              "inventory_sha256": hashlib.sha256(json.dumps(inventory, ensure_ascii=False,
                                                              sort_keys=True).encode("utf-8")).hexdigest(),
              "included_samples": list(samples),
              "excluded_runtime_state": ["data", "data/signing", "output", "runtimes", "temp", "models"],
              "receipt": str(receipt_path)}
    with receipt_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new directory under build/")
    parser.add_argument("--sample", action="append", default=[], help="APK filename in dist/old_apk; repeatable")
    args = parser.parse_args()
    print(json.dumps(stage(args.out, samples=tuple(args.sample)), ensure_ascii=False, indent=2))
