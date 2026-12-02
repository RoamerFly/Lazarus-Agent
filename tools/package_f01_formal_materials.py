"""Package the filled F01 application and supporting documents for the official form.

The public F01 upload page asks for a ZIP/RAR/7Z archive whose entries are
Word, PDF or JPG files. This tool creates a ZIP and keeps its JSON receipt
outside the archive. It cannot validate the private form's content or prove
that the authenticated site accepts the upload.
"""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "交付/F01-正式材料候选/重邮GGBond-F01-申报书及支撑材料.zip"
MAX_ARCHIVE_BYTES = 3 * 1024**3
SUPPORT_SUFFIXES = frozenset({".doc", ".docx", ".pdf", ".jpg"})


def sha256(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def _validate_file(path, allowed):
    path = Path(path)
    if not path.is_file() or path.is_symlink() or path.suffix.lower() not in allowed:
        raise ValueError(f"材料不存在或类型不符合 F01 要求：{path.name}")
    if path.stat().st_size == 0:
        raise ValueError(f"材料为空：{path.name}")
    suffix = path.suffix.lower()
    with path.open("rb") as stream:
        head = stream.read(8)
        stream.seek(max(0, path.stat().st_size - 2048))
        tail = stream.read()
    if suffix == ".docx":
        try:
            with ZipFile(path) as document:
                valid = ("[Content_Types].xml" in document.namelist() and
                         "word/document.xml" in document.namelist() and document.testzip() is None)
        except BadZipFile:
            valid = False
    elif suffix == ".doc":
        valid = head == bytes.fromhex("d0cf11e0a1b11ae1")
    elif suffix == ".pdf":
        valid = head.startswith(b"%PDF-") and b"%%EOF" in tail
    else:
        valid = head.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in tail
    if not valid:
        raise ValueError(f"文件内容与扩展名不符或文件损坏：{path.name}")
    return path


def build(application, supports, output=DEFAULT_OUTPUT):
    if not supports:
        raise ValueError("至少提供一份 PDF、Word 或 JPG 支撑材料")
    application = _validate_file(application, {".docx"})
    paths = [application, *(_validate_file(item, SUPPORT_SUFFIXES) for item in supports)]
    names = [path.name for path in paths]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("材料文件名重复，请先重命名")
    if any("/" in name or "\\" in name or name in {".", ".."} for name in names):
        raise ValueError("材料文件名无效")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".partial")
    if temporary.exists():
        raise FileExistsError(temporary)
    metadata = [{"name": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)}
                for path in paths]
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for path in paths:
                archive.write(path, arcname=path.name)
        if temporary.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError("压缩包超过官网显示的 3 GB 单文件上限")
        with ZipFile(temporary) as archive:
            if archive.testzip() is not None or archive.namelist() != names:
                raise ValueError("压缩包完整性或文件清单不符")
            for item in metadata:
                result = hashlib.sha256()
                with archive.open(item["name"]) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        result.update(block)
                if result.hexdigest() != item["sha256"]:
                    raise ValueError("压缩包内文件哈希不符：" + item["name"])
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    receipt = {"schema": 1, "role": "f01-formal-materials-local-candidate",
               "archive": str(output.resolve()), "archive_sha256": sha256(output),
               "archive_bytes": output.stat().st_size, "files": metadata,
               "format_only": True, "authenticated_upload_verified": False}
    output.with_suffix(".json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--application", type=Path, required=True,
                        help="已经填写并复核的官方 F01 申报书 DOCX")
    parser.add_argument("--support", type=Path, nargs="+", required=True,
                        help="支撑材料，仅 Word、PDF 或 JPG")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build(args.application, args.support, args.output), ensure_ascii=False))
