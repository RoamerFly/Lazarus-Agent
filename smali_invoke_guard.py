"""Preflight register-word counts for newly edited standard smali invokes.

This intentionally checks one narrow, deterministic property. Android's verifier
and the workbench's device test remain responsible for type and behavior checks.
"""

from collections import Counter
from dataclasses import dataclass
import re


_INVOKE = re.compile(
    r"^invoke-(virtual|super|direct|static|interface)(/range)?\s+"
    r"\{([^{}]*)\}\s*,\s*(L[^;\s]+;)->([^\s(]+)\(([^()]*)\)(\S+)$"
)
_REGISTER = re.compile(r"[vp]\d+\Z")
_REGISTER_RANGE = re.compile(r"([vp])(\d+)\s*\.\.\s*([vp])(\d+)\Z")


@dataclass(frozen=True)
class InvokeArityIssue:
    path: str
    line: int
    method: str | None
    expected: int
    actual: int
    instruction: str


def _type_width(descriptor: str, start: int, *, allow_void: bool = False):
    """Return (next position, register words), or None for unknown syntax."""
    if start >= len(descriptor):
        return None
    index = start
    while index < len(descriptor) and descriptor[index] == "[":
        index += 1
    if index >= len(descriptor):
        return None
    kind = descriptor[index]
    if kind == "L":
        end = descriptor.find(";", index + 1)
        if end <= index + 1:
            return None
        return end + 1, 1
    if kind in "ZBCSIFJD":
        return index + 1, 1 if index != start else (2 if kind in "JD" else 1)
    if kind == "V" and allow_void and index == start:
        return index + 1, 0
    return None


def _parameter_words(descriptor: str):
    index = words = 0
    while index < len(descriptor):
        parsed = _type_width(descriptor, index)
        if parsed is None:
            return None
        index, width = parsed
        words += width
    return words


def _invoke(line: str):
    # An instruction has no quoted operands. A full-line or trailing comment
    # cannot be a call and must never contribute to a diagnostic.
    code = line.split("#", 1)[0].strip()
    match = _INVOKE.fullmatch(code)
    if match is None:
        return None
    kind, range_suffix, operands, _owner, _name, params, result = match.groups()
    words = _parameter_words(params)
    returned = _type_width(result, 0, allow_void=True)
    if words is None or returned is None or returned[0] != len(result):
        return None
    if range_suffix:
        register_range = _REGISTER_RANGE.fullmatch(operands.strip())
        if register_range is None or register_range[1] != register_range[3]:
            return None
        first, last = int(register_range[2]), int(register_range[4])
        if last < first:
            return None
        actual = last - first + 1
    else:
        registers = [part.strip() for part in operands.split(",")] if operands.strip() else []
        if not all(_REGISTER.fullmatch(register) for register in registers):
            return None
        actual = len(registers)
    expected = words + (kind != "static")
    return re.sub(r"\s+", "", code), expected, actual, code


def check_changed_invokes(path: str, original: bytes | None, current: bytes):
    """Find definite arity mismatches introduced by this workspace edit.

    Compare instruction multiplicities, so whitespace-only edits and existing
    malformed calls in the original APK cannot block a build. Unknown invoke
    forms and undecodable sources fail open to avoid rejecting legacy APKs.
    """
    try:
        before = original.decode("utf-8") if original is not None else ""
        after = current.decode("utf-8")
    except UnicodeDecodeError:
        return []
    previous = Counter()
    for line in before.splitlines():
        parsed = _invoke(line)
        if parsed is not None:
            previous[parsed[0]] += 1
    issues = []
    method = None
    for line_number, line in enumerate(after.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith(".method "):
            method = stripped[len(".method "):]
        elif stripped == ".end method":
            method = None
        parsed = _invoke(line)
        if parsed is None:
            continue
        key, expected, actual, instruction = parsed
        if previous[key]:
            previous[key] -= 1
        elif expected != actual:
            issues.append(InvokeArityIssue(path, line_number, method,
                                           expected, actual, instruction))
    return issues
