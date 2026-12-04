"""File tools confined to one disposable Apktool tree."""
from hash_compat import file_digest
import fnmatch
import hashlib
from pathlib import PurePosixPath
import re
import secrets
import xml.etree.ElementTree as ET


MAX_TEXT_BYTES = 512 * 1024
MAX_PATCH_BYTES = 256 * 1024
MAX_CHANGES = 64
MAX_REFERENCE_FILES = 12000
MAX_REFERENCE_BYTES = 64 * 1024 * 1024
MAX_REFERENCE_RESOURCES = 16
REFERENCE_PAGE_SIZE = 12
MAX_REFERENCE_OFFSET = 200
MAX_REFERENCE_HANDLER_CLASSES = 2
MAX_REFERENCE_HANDLER_METHODS = 3
MAX_REFERENCE_HANDLER_PREVIEW = 1500
TEXT_SUFFIXES = {".xml", ".smali", ".json", ".txt", ".csv", ".properties",
                 ".yml", ".yaml", ".js", ".html", ".css", ".ini", ".cfg", ".lua"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class Workspace:
    def __init__(self, root):
        self.root = root.resolve(strict=True)
        self.read_hashes = {}
        self.originals = {}
        self.revision = 0
        self._tool_batch_token = None
        self._tool_batch_writes = {}

    def begin_tool_batch(self):
        """Open one model reply's ordered tool calls for safe same-reply edits."""
        if self._tool_batch_token is not None:
            raise ValueError("上一批工具调用尚未结束")
        self._tool_batch_token = secrets.token_hex(16)
        self._tool_batch_writes = {}
        return self._tool_batch_token

    def end_tool_batch(self, token):
        if token != self._tool_batch_token or token is None:
            raise ValueError("工具调用批次无效")
        self._tool_batch_token = None
        self._tool_batch_writes = {}

    def refresh_after_batch_edit(self, path, original_sha256, token):
        """Refresh a read hash only after this batch's own verified prior write.

        The caller may use the returned SHA for a later edit in the same
        assistant reply. The original SHA remains required so an unrelated
        stale edit cannot be silently rebased.
        """
        if token is None or token != self._tool_batch_token:
            raise ValueError("工具调用批次无效")
        if not self.editable(path):
            raise ValueError("该文件不属于可编辑的 APK 代码或资源")
        write = self._tool_batch_writes.get(path)
        if (write is None or original_sha256 != write["original_sha256"] or
                not isinstance(original_sha256, str)):
            raise ValueError("本批次没有对应的前序编辑，请先读取当前文件")
        raw, _ = self._text(path)
        current = digest(raw)
        if current != write["current_sha256"]:
            raise ValueError("文件在本批次编辑后发生变化，请重新读取当前文件")
        self.read_hashes[path] = current
        return current

    def refresh_after_batch_line_edit(self, path, original_sha256, start_line, end_line, token):
        """Rebase line numbers only when this batch left their original range intact."""
        if token is None or token != self._tool_batch_token:
            raise ValueError("工具调用批次无效")
        if not self.editable(path):
            raise ValueError("该文件不属于可编辑的 APK 代码或资源")
        write = self._tool_batch_writes.get(path)
        if (write is None or not isinstance(original_sha256, str) or
                original_sha256 != write["original_sha256"]):
            raise ValueError("本批次没有对应的前序编辑，请先读取当前文件")
        raw, text = self._text(path)
        current = digest(raw)
        if current != write["current_sha256"]:
            raise ValueError("文件在本批次编辑后发生变化，请重新读取当前文件")
        original_lines = write["original_bytes"].decode("utf-8").splitlines(keepends=True)
        current_lines = text.splitlines(keepends=True)
        if (type(start_line) is not int or type(end_line) is not int or
                not 1 <= start_line <= end_line <= len(original_lines) or
                end_line - start_line >= 180):
            raise ValueError("替换范围无效")
        if (not write["line_coordinates_stable"] or
                len(current_lines) != len(original_lines) or
                current_lines[start_line-1:end_line] != original_lines[start_line-1:end_line]):
            raise ValueError("本批次前序编辑影响行号或目标行，请重新读取当前文件")
        self.read_hashes[path] = current
        return current

    def path(self, name):
        if (not isinstance(name, str) or not name or len(name) > 400 or
                "\\" in name or ":" in name or "\0" in name):
            raise ValueError("使用 APK 工作区内的相对路径")
        relative = PurePosixPath(name)
        if relative.is_absolute() or any(not part or part.endswith((".", " ")) or
                                        re.search(r'[<>"|?*\x00-\x1f]', part) or
                                        re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?", part)
                                        for part in name.split("/")):
            raise ValueError("文件路径越出 APK 工作区")
        path = self.root.joinpath(*relative.parts)
        for item in (path, *path.parents):
            if item == self.root:
                break
            if item.is_symlink():
                raise ValueError("工作区不允许链接或重解析点")
            if item.exists() and getattr(item.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400:
                raise ValueError("工作区不允许链接或重解析点")
        path.resolve(strict=False).relative_to(self.root)
        return path

    def editable(self, name):
        if not isinstance(name, str):
            return False
        parts = PurePosixPath(name).parts
        return (name == "AndroidManifest.xml" or
                bool(parts and (parts[0] in {"res", "assets"} or
                                parts[0] == "smali" or parts[0].startswith("smali_classes")))) and (
                    PurePosixPath(name).suffix.lower() in TEXT_SUFFIXES)

    def _text(self, name):
        path = self.path(name)
        if not path.is_file() or path.stat().st_size > MAX_TEXT_BYTES:
            raise ValueError("文件不存在或超过文本读取上限")
        raw = path.read_bytes()
        if b"\0" in raw:
            raise ValueError("该文件是二进制资源")
        return raw, raw.decode("utf-8")

    def list_files(self, pattern="*", offset=0):
        self._query(pattern, offset)
        paths = sorted(path.relative_to(self.root).as_posix()
                       for path in self.root.rglob("*") if path.is_file())
        matches = [name for name in paths if fnmatch.fnmatchcase(name, pattern)]
        return {"total": len(matches), "files": [
            {"path": name, "size": self.path(name).stat().st_size, "editable": self.editable(name)}
            for name in matches[offset:offset+80]], "next_offset": offset+80 if len(matches)>offset+80 else None}

    def read_text(self, path, start_line=1, line_count=100):
        if type(start_line) is not int or start_line < 1 or type(line_count) is not int or not 1 <= line_count <= 180:
            raise ValueError("读取范围无效")
        raw, text = self._text(path)
        sha = digest(raw)
        self.read_hashes[path] = sha
        lines = text.splitlines()
        selected = lines[start_line-1:start_line-1+line_count]
        content = "\n".join(f"{start_line+i}: {line}" for i,line in enumerate(selected))
        result = {"path": path, "sha256": sha, "total_lines": len(lines),
                  "content": content[:16000], "truncated": len(content)>16000}
        if path.endswith(".smali"):
            try:
                methods = self._smali_methods(text)
            except ValueError:
                # A malformed source still needs to be readable for repair.
                methods = []
            if methods:
                end_line = min(len(lines), start_line + line_count - 1)
                result["method_context"] = [
                    {"signature": row["signature"], "start_line": row["start_line"],
                     "end_line": row["end_line"]}
                    for row in methods if row["start_line"] <= end_line and row["end_line"] >= start_line
                ][:8]
                if start_line == 1:
                    # The first page is usually read for class orientation.
                    result["method_index"] = [
                        {"signature": row["signature"], "start_line": row["start_line"],
                         "end_line": row["end_line"], "calls": row.get("calls", [])[:3]}
                        for row in methods[:24]
                    ]
                    result["method_index_next_offset"] = 24 if len(methods) > 24 else None
        return result

    def search_text(self, query, pattern="*", offset=0, path=None):
        self._query(pattern, offset)
        if not isinstance(query, str) or not 1 <= len(query) <= 200:
            raise ValueError("请输入 1 至 200 字的搜索文本")
        if path is not None:
            scoped = self.path(path)
            if scoped.is_file() and self.editable(path):
                files = (scoped,)
            elif scoped.is_dir() and (PurePosixPath(path).parts[0] in {"res", "assets", "smali"}
                                      or PurePosixPath(path).parts[0].startswith("smali_classes")):
                files = sorted(scoped.rglob("*"))
            else:
                raise ValueError("搜索路径必须是可读取的代码/资源文件或目录")
        else:
            files = sorted(self.root.rglob("*"))
        hits = []
        scanned = 0
        for file in files:
            name = file.relative_to(self.root).as_posix()
            if not file.is_file() or not fnmatch.fnmatchcase(name, pattern) or not self.editable(name):
                continue
            scanned += 1
            if scanned > 12000:
                break
            try:
                _, text = self._text(name)
            except (ValueError, UnicodeError):
                continue
            method = None
            for number, line in enumerate(text.splitlines(), 1):
                if name.endswith(".smali"):
                    if line.startswith(".method "):
                        method = line.split()[-1]
                    elif line.startswith(".end method"):
                        method = None
                if query.casefold() in line.casefold():
                    hit = {"path": name, "line": number, "text": line[:350]}
                    if method is not None:
                        hit["method"] = method
                    hits.append(hit)
                    if len(hits) >= offset+31:
                        return {"hits": hits[offset:offset+30], "next_offset": offset+30, "scan_limited": False}
        return {"hits": hits[offset:offset+30], "next_offset": None, "scan_limited": scanned>12000}

    def trace_text_reference(self, query, offset=0):
        """Find static resource and code references for visible APK text.

        These locations are navigation hints, not proof of a click handler or
        runtime behavior. A caller must read the relevant source before editing.
        """
        if (not isinstance(query, str) or not 2 <= len(query) <= 120 or
                query != query.strip() or any(ord(char) < 32 or ord(char) == 127
                                                   for char in query) or
                type(offset) is not int or not 0 <= offset <= MAX_REFERENCE_OFFSET):
            raise ValueError("请提供 2 至 120 字的界面文字和有效的结果偏移")

        scanned = 0
        bytes_scanned = 0
        scan_limited = False
        skipped_unsafe = 0
        resource_limited = False
        result_limited = False
        seen_files = set()

        def load(name):
            nonlocal scanned, bytes_scanned, scan_limited, skipped_unsafe
            if name in seen_files:
                return None
            seen_files.add(name)
            if scanned >= MAX_REFERENCE_FILES:
                scan_limited = True
                return None
            try:
                path = self.path(name)
                size = path.stat().st_size
                if size > MAX_TEXT_BYTES:
                    scan_limited = True
                    return None
                if bytes_scanned + size > MAX_REFERENCE_BYTES:
                    scan_limited = True
                    return None
                raw, text = self._text(name)
            except (ValueError, UnicodeError, OSError):
                skipped_unsafe += 1
                return None
            scanned += 1
            bytes_scanned += len(raw)
            return raw, text

        def names(pattern):
            nonlocal scan_limited
            paths = []
            for index, path in enumerate(self.root.glob(pattern)):
                if index >= MAX_REFERENCE_FILES:
                    scan_limited = True
                    break
                if path.is_file():
                    paths.append(path)
            return (path.relative_to(self.root).as_posix() for path in sorted(paths))

        def parsed_xml(text):
            # Resource XML is untrusted input; DTD and entity declarations are
            # unnecessary for this lookup and must never be expanded.
            if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
                return None
            try:
                return ET.fromstring(text)
            except ET.ParseError:
                return None

        def xml_line(text, tag, name):
            for match in re.finditer(r"<([\w.-]+)\b[^>]*\bname\s*=\s*(['\"])(.*?)\2", text, re.S):
                if match[1] == tag and match[3] == name:
                    return text.count("\n", 0, match.start()) + 1
            return None

        public_ids = {}
        for name in names("res/values*/public.xml"):
            loaded = load(name)
            if loaded is None:
                continue
            root = parsed_xml(loaded[1])
            if root is None:
                continue
            for element in root:
                if element.tag == "public":
                    kind, resource, value = (element.get(key) for key in ("type", "name", "id"))
                    if (kind and resource and len(resource) <= 100 and value and
                            re.fullmatch(r"0x[0-9a-fA-F]{8}", value)):
                        public_ids[(kind, resource)] = value.lower()

        exact_resources, partial_resources = [], []
        needle = re.sub(r"\s+", " ", query).strip().casefold()
        for name in names("res/values*/*.xml"):
            if name.endswith("/public.xml"):
                continue
            loaded = load(name)
            if loaded is None:
                continue
            raw, text = loaded
            root = parsed_xml(text)
            if root is None:
                continue
            for element in root:
                tag = element.tag.rsplit("}", 1)[-1]
                kind = element.get("type") if tag == "item" else tag
                if kind not in {"string", "plurals", "array", "string-array"}:
                    continue
                resource = element.get("name")
                if not resource or len(resource) > 100 or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", resource):
                    continue
                visible = re.sub(r"\s+", " ", "".join(element.itertext())).strip().casefold()
                if needle not in visible:
                    continue
                destination = exact_resources if visible == needle else partial_resources
                if len(destination) >= MAX_REFERENCE_RESOURCES:
                    resource_limited = True
                    continue
                public_kind = "array" if kind == "string-array" else kind
                destination.append({"path": name, "line": xml_line(text, tag, resource),
                                    "type": public_kind, "name": resource,
                                    "id": public_ids.get((public_kind, resource)),
                                    "sha256": digest(raw)})

        resources = (exact_resources + partial_resources)[:MAX_REFERENCE_RESOURCES]
        if len(exact_resources) + len(partial_resources) > MAX_REFERENCE_RESOURCES:
            resource_limited = True

        ids = {row["id"]: f'{row["type"]}/{row["name"]}'
               for row in resources if row["id"]}
        symbols = {f'R${row["type"]};->{row["name"]}:': f'{row["type"]}/{row["name"]}'
                   for row in resources}
        id_pattern = (re.compile(r"(?<![0-9a-fA-F])(?:" +
                                 "|".join(re.escape(value) for value in ids) +
                                 r")(?![0-9a-fA-F])", re.I) if ids else None)
        buckets = {"resource_id": [], "resource_symbol": [], "inline_text": []}
        max_store = MAX_REFERENCE_OFFSET + REFERENCE_PAGE_SIZE + 1
        related_sources = {}

        def add(kind, name, sha, lines, number, method, reference=None):
            nonlocal result_limited
            bucket = buckets[kind]
            if len(bucket) >= max_store:
                result_limited = True
                return
            start = max(0, number - 2)
            end = min(len(lines), number + 1)
            row = {"kind": kind, "path": name, "line": number,
                   "method": method, "sha256": sha,
                   "context": "\n".join(f"{index + 1}: {lines[index][:160]}"
                                        for index in range(start, end))}
            if reference:
                row["resource"] = reference
            bucket.append(row)

        for pattern in ("smali*/**/*.smali", "assets/**/*", "res/layout*/*.xml", "res/menu*/*.xml"):
            for name in names(pattern):
                if not self.editable(name):
                    continue
                loaded = load(name)
                if loaded is None:
                    continue
                raw, text = loaded
                sha = digest(raw)
                lines = text.splitlines()
                method = None
                found_in_method = False
                for number, line in enumerate(lines, 1):
                    if name.endswith(".smali"):
                        if line.startswith(".method "):
                            method = line.split()[-1]
                        elif line.startswith(".end method"):
                            method = None
                        if id_pattern:
                            match = id_pattern.search(line)
                            if match:
                                add("resource_id", name, sha, lines, number, method,
                                    ids[match[0].lower()])
                                found_in_method = found_in_method or method is not None
                        for symbol, reference in symbols.items():
                            if symbol in line:
                                add("resource_symbol", name, sha, lines, number, method, reference)
                                found_in_method = found_in_method or method is not None
                        if "const-string" in line and needle in line.casefold():
                            add("inline_text", name, sha, lines, number, method)
                            found_in_method = found_in_method or method is not None
                    else:
                        for row in resources:
                            token = f'@{row["type"]}/{row["name"]}'
                            if token in line:
                                add("resource_symbol", name, sha, lines, number, None,
                                    f'{row["type"]}/{row["name"]}')
                        if needle in re.sub(r"\s+", " ", line).casefold():
                            add("inline_text", name, sha, lines, number, None)
                if found_in_method and len(related_sources) < MAX_REFERENCE_HANDLER_CLASSES:
                    related_sources[name] = (sha, lines, text)

        candidates = [row for kind in buckets for row in buckets[kind]]
        page = candidates[offset:offset + REFERENCE_PAGE_SIZE]
        event_hints = self._event_hints_for_references(page, related_sources)
        next_offset = (offset + REFERENCE_PAGE_SIZE
                       if len(candidates) > offset + REFERENCE_PAGE_SIZE and
                       offset + REFERENCE_PAGE_SIZE <= MAX_REFERENCE_OFFSET else None)
        if len(candidates) > MAX_REFERENCE_OFFSET + REFERENCE_PAGE_SIZE:
            result_limited = True
        return {"query": query, "resource_matches": resources,
                "candidates": page,
                "event_hints": event_hints,
                "next_offset": next_offset,
                "scan_limited": scan_limited or resource_limited or result_limited,
                "resource_limited": resource_limited,
                "files_scanned": scanned, "bytes_scanned": bytes_scanned,
                "files_skipped": skipped_unsafe,
                "interpretation": "静态候选引用和同类回调线索；不能据此断定点击处理器或运行效果。"}

    @classmethod
    def _event_hints_for_references(cls, page, sources):
        """Suggest same-class listener callbacks without asserting a binding."""
        hints = []
        for name in dict.fromkeys(row["path"] for row in page
                                  if row.get("method") and row["path"] in sources):
            sha, lines, text = sources[name]
            try:
                methods = cls._smali_methods(text)
            except ValueError:
                continue
            reference_methods = list(dict.fromkeys(row["method"] for row in page
                                                  if row["path"] == name and row.get("method")))[:3]
            registrations = []
            for method in methods:
                if method["signature"] not in reference_methods:
                    continue
                body = "\n".join(lines[method["start_line"]-1:method["end_line"]])
                for listener in re.findall(r"->((?:set|add)On[A-Za-z0-9_$]*Listener)\(", body):
                    if listener not in registrations:
                        registrations.append(listener)
                    if len(registrations) >= 4:
                        break
            origins = {signature.split("(", 1)[0] for signature in reference_methods}

            def rank(method):
                name_part = method["signature"].split("(", 1)[0]
                if any(name_part.startswith("lambda$" + origin + "$") for origin in origins):
                    return 0
                if re.fullmatch(r"on[A-Za-z0-9_$]*(?:Click|Touch|Changed|Selected|ItemClick|Action)", name_part):
                    return 1
                if "lambda$" in name_part:
                    return 2
                return 3

            ranked = sorted((method for method in methods if rank(method) < 3),
                            key=lambda method: (rank(method), method["start_line"]))
            if not registrations:
                # A visible string may be in a static label or a rendering
                # method; callbacks elsewhere in the class are too weak a hint.
                ranked = [method for method in ranked
                          if method["signature"] in reference_methods]
            chosen = ranked[:MAX_REFERENCE_HANDLER_METHODS]
            previews = []
            for method in chosen:
                body = "\n".join(f"{number}: {lines[number - 1]}"
                                 for number in range(method["start_line"], method["end_line"] + 1))
                previews.append({"signature": method["signature"],
                                 "start_line": method["start_line"],
                                 "end_line": method["end_line"],
                                 "sha256": sha,
                                 "body_preview": body[:MAX_REFERENCE_HANDLER_PREVIEW],
                                 "truncated": len(body) > MAX_REFERENCE_HANDLER_PREVIEW})
            hints.append({"path": name, "sha256": sha,
                          "reference_methods": reference_methods,
                          "listener_registrations": registrations,
                          "handler_candidates": previews,
                          "interpretation": "同一 smali 类中的静态回调候选；不能证明与该控件绑定，编辑前须读取完整方法。"})
            if len(hints) >= MAX_REFERENCE_HANDLER_CLASSES:
                break
        return hints

    @staticmethod
    def _smali_methods(text):
        """Parse method boundaries and short call hints from one smali class."""
        methods = []
        current = None
        invoked = set()
        for number, line in enumerate(text.splitlines(), 1):
            if line.startswith(".method "):
                if current is not None:
                    raise ValueError("smali 方法边界无效")
                current = {"signature": line.split()[-1], "start_line": number}
                invoked = set()
            elif line.startswith(".end method") and current is not None:
                current["end_line"] = number
                if len(invoked) > len(current.get("calls", [])):
                    current["calls_truncated"] = True
                methods.append(current)
                current = None
            elif current is not None:
                # A short call outline helps locate behavior in large classes.
                # It is navigation evidence; read_method still provides the code
                # and file hash required before any edit.
                call = re.search(r"\binvoke-[^\s]+\s+\{[^}]*\},\s+L([^;]+);->([^\s(]+)", line)
                if call:
                    owner = call[1].rsplit("/", 1)[-1]
                    symbol = f"{owner}.{call[2]}"[:90]
                    if symbol not in invoked:
                        invoked.add(symbol)
                        if len(current.get("calls", [])) < 6:
                            current.setdefault("calls", []).append(symbol)
        if current is not None:
            raise ValueError("smali 方法边界无效")
        return methods

    def list_methods(self, path, offset=0):
        """Return a bounded smali method outline before reading large bodies."""
        self._query("*", offset)
        if not isinstance(path, str) or not path.endswith(".smali") or not self.editable(path):
            raise ValueError("请提供 APK 工作区内的 smali 文件路径")
        _, text = self._text(path)
        methods = self._smali_methods(text)
        return {"path": path, "total": len(methods), "methods": methods[offset:offset+80],
                "next_offset": offset+80 if len(methods) > offset+80 else None}

    def read_method(self, path, method):
        if not isinstance(path, str) or not path.endswith(".smali") or not isinstance(method, str) or not 1 <= len(method) <= 250:
            raise ValueError("请提供 smali 路径及方法名或完整签名")
        raw, text = self._text(path)
        matches = []
        for match in re.finditer(r"(?m)^\.method ([^\r\n]+)\r?\n[\s\S]*?^\.end method", text):
            signature = match[1].split()[-1]
            if method == signature or method == signature.split("(")[0]:
                matches.append(match)
        if len(matches) != 1:
            raise ValueError("方法必须唯一匹配，重载方法请使用完整签名")
        match = matches[0]
        if len(match[0]) > 15000:
            return {"start_line": text[:match.start()].count("\n")+1,
                    "message": "方法较长，请用 read_text 分段读取"}
        sha = digest(raw)
        self.read_hashes[path] = sha
        return {"path": path, "sha256": sha, "signature": match[1],
                "content": match[0], "start_line": text[:match.start()].count("\n")+1}

    def read_stack_frame(self, class_name, method, source_line):
        """Resolve a Java crash frame to nearby smali without scanning a whole class."""
        if (not isinstance(class_name, str) or not re.fullmatch(
                r"[A-Za-z_$][A-Za-z0-9_$]*(?:\.[A-Za-z_$][A-Za-z0-9_$]*)*", class_name) or
                not isinstance(method, str) or not re.fullmatch(r"[A-Za-z_$<>][A-Za-z0-9_$<>]*", method) or
                type(source_line) is not int or not 1 <= source_line <= 1_000_000):
            raise ValueError("请提供完整类名、方法名和 Java 调用栈行号")
        relative = class_name.replace(".", "/") + ".smali"
        pattern = "smali*/" + (relative if "." in class_name else "**/" + relative)
        matches = list(self.root.glob(pattern))
        if len(matches) != 1:
            raise ValueError("调用栈类无法唯一定位到 APK smali 文件")
        path = matches[0].relative_to(self.root).as_posix()
        _, text = self._text(path)
        current = None
        found = []
        for number, line in enumerate(text.splitlines(), 1):
            if line.startswith(".method "):
                current = line.split()[-1]
            elif line.startswith(".end method"):
                current = None
            if current is not None and current.split("(")[0] == method and line.strip() == f".line {source_line}":
                found.append(number)
        if len(found) != 1:
            raise ValueError("Java 行号在该方法中无法唯一定位，请改用 read_method 或 search_text")
        result = self.read_text(path, max(1, found[0] - 14), 35)
        return {**result, "method": method, "source_line": source_line,
                "smali_line": found[0]}

    @staticmethod
    def _query(pattern, offset):
        if not isinstance(pattern, str) or not 1 <= len(pattern) <= 200 or type(offset) is not int or not 0 <= offset <= 20000:
            raise ValueError("搜索范围无效")

    def replace_text(self, path, sha256, old, new):
        if not self.editable(path):
            raise ValueError("该文件不属于可编辑的 APK 代码或资源")
        raw, text = self._text(path)
        current = digest(raw)
        if self.read_hashes.get(path) != current or sha256 != current:
            raise ValueError("请先读取当前文件并使用返回的 SHA-256")
        if (not isinstance(old, str) or not old or not isinstance(new, str) or old == new or
                len(old.encode("utf-8"))+len(new.encode("utf-8")) > MAX_PATCH_BYTES or "\0" in new):
            raise ValueError("替换内容无效或过长")
        # The model normally copies LF text from a JSON response. Apktool
        # commonly emits CRLF on Windows. Match using the file's separator.
        newline = "\r\n" if "\r\n" in text else "\n"
        old = old.replace("\r\n", "\n").replace("\n", newline)
        new = new.replace("\r\n", "\n").replace("\n", newline)
        if text.count(old) != 1:
            raise ValueError("原文必须唯一匹配，请补充上下文后重试")
        line_breaks = "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"
        safe_lines = not any(char in old or char in new for char in line_breaks)
        return self._write(path, raw, text.replace(old, new, 1),
                           line_coordinates_stable=safe_lines)

    def replace_lines(self, path, sha256, start_line, end_line, content):
        if not self.editable(path) or not isinstance(content, str) or "\0" in content:
            raise ValueError("修改内容或文件类型无效")
        if len(content.encode("utf-8")) > MAX_PATCH_BYTES:
            raise ValueError("修改内容过长")
        raw, text = self._text(path)
        current = digest(raw)
        if self.read_hashes.get(path) != current or sha256 != current:
            raise ValueError("请先读取当前文件并使用返回的 SHA-256")
        lines = text.splitlines(keepends=True)
        if (type(start_line) is not int or type(end_line) is not int or
                not 1 <= start_line <= end_line <= len(lines) or end_line-start_line >= 180):
            raise ValueError("替换范围无效")
        newline = "\r\n" if "\r\n" in text else "\n"
        updated = content.replace("\r\n", "\n").rstrip("\n").replace("\n", newline)
        if updated and lines[end_line-1].endswith("\n"):
            updated += newline
        new_text = "".join(lines[:start_line-1]) + updated + "".join(lines[end_line:])
        return self._write(path, raw, new_text,
                           line_coordinates_stable=len(lines) == len(new_text.splitlines(keepends=True)))

    def _write(self, path, raw, text, *, line_coordinates_stable=False):
        updated = text.encode("utf-8")
        if updated == raw:
            raise ValueError("替换后内容没有变化")
        if len(updated) > MAX_TEXT_BYTES:
            raise ValueError("修改后文件超过大小上限")
        if path not in self.originals and len(self.originals) >= MAX_CHANGES:
            raise ValueError("本轮已达到可修改文件数量上限")
        self.originals.setdefault(path, raw)
        self.path(path).write_bytes(updated)
        self.revision += 1
        self.read_hashes.pop(path, None)
        if self._tool_batch_token is not None:
            previous = self._tool_batch_writes.get(path)
            stable = (line_coordinates_stable and
                      len(raw.decode("utf-8").splitlines(keepends=True)) ==
                      len(text.splitlines(keepends=True)))
            self._tool_batch_writes[path] = {
                "original_sha256": previous["original_sha256"] if previous else digest(raw),
                "current_sha256": digest(updated),
                "original_bytes": previous["original_bytes"] if previous else raw,
                "line_coordinates_stable":
                    previous["line_coordinates_stable"] and stable if previous else stable,
            }
        return {"path": path, "sha256": digest(updated), "revision": self.revision}

    def create_text_file(self, path, content):
        if not self.editable(path) or not isinstance(content, str) or "\0" in content:
            raise ValueError("只能创建 APK 内的文本代码或资源")
        raw = content.encode("utf-8")
        if not raw or len(raw) > MAX_PATCH_BYTES:
            raise ValueError("新文件内容为空或超过上限")
        target = self.path(path)
        if target.exists():
            raise ValueError("文件已存在，请使用精确替换工具")
        if len(self.originals) >= MAX_CHANGES:
            raise ValueError("本轮已达到可修改文件数量上限")
        self.originals.setdefault(path, None)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        self.revision += 1
        return {"path": path, "sha256": digest(raw), "revision": self.revision}

    def restore_file(self, path):
        if path not in self.originals:
            raise ValueError("该文件在本轮没有修改")
        original = self.originals[path]
        target = self.path(path)
        if original is None:
            target.unlink()
        else:
            target.write_bytes(original)
        del self.originals[path]
        self.read_hashes.pop(path, None)
        self._tool_batch_writes.pop(path, None)
        self.revision += 1
        return {"restored": path, "revision": self.revision}

    def changes(self):
        result = []
        for name, before in self.originals.items():
            after = self.path(name).read_bytes()
            if after != before:
                result.append({"path": name, "before_sha256": digest(before) if before is not None else None,
                               "after_sha256": digest(after)})
        return result

    def copy_changes(self, destination):
        changes = self.changes()
        if not changes:
            raise ValueError("工作区没有修改")
        if sum(self.path(row["path"]).stat().st_size for row in changes) > 4 * 1024 * 1024:
            raise ValueError("本轮修改总量超过上限")
        for row in changes:
            name = row["path"]
            target = destination / name
            if row["before_sha256"] is None:
                if target.exists():
                    raise ValueError("新文件与回编树冲突")
            elif not target.is_file() or digest(target.read_bytes()) != row["before_sha256"]:
                raise ValueError("回编文件与已分析的输入不一致")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.path(name).read_bytes())
        return {"kind": "agent-patch", "files": changes}
