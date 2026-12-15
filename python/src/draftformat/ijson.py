# SPDX-License-Identifier: Apache-2.0
"""Strict I-JSON parsing, the canonical form and the fingerprint form (§5).

``parse`` accepts exactly the JSON of [JSON-1]: UTF-8 with no byte-order mark, no duplicate member
names, integers only (no fraction, no exponent, no leading zeros, at most 2^53 - 1 in magnitude),
well-formed strings, and at most 64 levels of nesting. Objects come back as ``dict`` in the order
their members were read, so that an editor can keep unknown members in that order ([PRE-2]).

``canonical`` writes the canonical form of [JSON-3]; ``fingerprint_form`` the JSON Canonicalization
Scheme form of [JSON-4].
"""

from __future__ import annotations

import re
from typing import Any

from .text import utf16_sort_key

__all__ = [
    "JSONError",
    "MAX_DEPTH",
    "MAX_INTEGER",
    "parse",
    "canonical",
    "canonical_bytes",
    "fingerprint_form",
    "quote",
]

MAX_DEPTH = 64
MAX_INTEGER = 2**53 - 1


class JSONError(ValueError):
    """The bytes are not I-JSON in the profile of [JSON-1]."""


_WHITESPACE = frozenset(" \t\n\r")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)")
_PLAIN = re.compile(r'[^"\\\x00-\x1f]*')
_HEX4 = re.compile(r"[0-9A-Fa-f]{4}")
_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def parse(data: bytes, max_depth: int = MAX_DEPTH) -> Any:
    """Parse ``data`` as I-JSON. Raises :class:`JSONError` when it is not."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise JSONError("starts with a byte-order mark")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise JSONError(f"not UTF-8 at byte {error.start}") from None
    return _Parser(text, max_depth).document()


class _Parser:
    __slots__ = ("s", "i", "max_depth")

    def __init__(self, text: str, max_depth: int) -> None:
        self.s = text
        self.i = 0
        self.max_depth = max_depth

    def fail(self, message: str) -> JSONError:
        return JSONError(f"{message} at character {self.i}")

    def document(self) -> Any:
        self.skip()
        value = self.value(1)
        self.skip()
        if self.i != len(self.s):
            raise self.fail("unexpected text after the value")
        return value

    def skip(self) -> None:
        s, i, n = self.s, self.i, len(self.s)
        while i < n and s[i] in _WHITESPACE:
            i += 1
        self.i = i

    def peek(self) -> str:
        return self.s[self.i] if self.i < len(self.s) else ""

    def value(self, depth: int) -> Any:
        if depth > self.max_depth:
            raise self.fail(f"nested more than {self.max_depth} levels deep")
        c = self.peek()
        if c == "{":
            return self.object(depth)
        if c == "[":
            return self.array(depth)
        if c == '"':
            return self.string()
        if c == "-" or "0" <= c <= "9":
            return self.number()
        for word, result in (("true", True), ("false", False), ("null", None)):
            if self.s.startswith(word, self.i):
                self.i += len(word)
                return result
        raise self.fail("expected a value")

    def object(self, depth: int) -> dict[str, Any]:
        self.i += 1
        self.skip()
        members: dict[str, Any] = {}
        if self.peek() == "}":
            self.i += 1
            return members
        while True:
            if self.peek() != '"':
                raise self.fail("expected a member name")
            name = self.string()
            self.skip()
            if self.peek() != ":":
                raise self.fail("expected ':'")
            self.i += 1
            self.skip()
            if name in members:
                raise self.fail(f"duplicate member name {name!r}")
            members[name] = self.value(depth + 1)
            self.skip()
            c = self.peek()
            if c == ",":
                self.i += 1
                self.skip()
            elif c == "}":
                self.i += 1
                return members
            else:
                raise self.fail("expected ',' or '}'")

    def array(self, depth: int) -> list[Any]:
        self.i += 1
        self.skip()
        items: list[Any] = []
        if self.peek() == "]":
            self.i += 1
            return items
        while True:
            items.append(self.value(depth + 1))
            self.skip()
            c = self.peek()
            if c == ",":
                self.i += 1
                self.skip()
            elif c == "]":
                self.i += 1
                return items
            else:
                raise self.fail("expected ',' or ']'")

    def hex4(self, at: int) -> int:
        if not _HEX4.fullmatch(self.s, at, at + 4):
            self.i = at
            raise self.fail("bad \\u escape")
        return int(self.s[at : at + 4], 16)

    def string(self) -> str:
        s = self.s
        i = self.i + 1
        parts: list[str] = []
        while True:
            plain = _PLAIN.match(s, i)
            assert plain is not None
            parts.append(plain.group())
            i = plain.end()
            if i >= len(s):
                self.i = i
                raise self.fail("unterminated string")
            c = s[i]
            if c == '"':
                self.i = i + 1
                return "".join(parts)
            if c != "\\":
                self.i = i
                raise self.fail("unescaped control character in a string")
            e = s[i + 1 : i + 2]
            if e in _ESCAPES:
                parts.append(_ESCAPES[e])
                i += 2
                continue
            if e != "u":
                self.i = i
                raise self.fail("bad escape")
            code = self.hex4(i + 2)
            i += 6
            if 0xD800 <= code <= 0xDBFF:
                if not s.startswith("\\u", i):
                    self.i = i
                    raise self.fail("unpaired surrogate")
                low = self.hex4(i + 2)
                if not 0xDC00 <= low <= 0xDFFF:
                    self.i = i
                    raise self.fail("unpaired surrogate")
                code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                i += 6
            elif 0xDC00 <= code <= 0xDFFF:
                self.i = i
                raise self.fail("unpaired surrogate")
            parts.append(chr(code))

    def number(self) -> int:
        match = _NUMBER.match(self.s, self.i)
        if match is None:
            raise self.fail("bad number")
        end = match.end()
        if end < len(self.s) and self.s[end] in ".eE0123456789":
            raise self.fail("not an integer (fraction, exponent or leading zero)")
        value = int(match.group())
        if abs(value) > MAX_INTEGER:
            raise self.fail("integer out of range")
        self.i = end
        return value


# Writing

_NEEDS_ESCAPE = re.compile(r'["\\\x00-\x1f]')
_ESCAPE_OUT = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _escape(match: re.Match[str]) -> str:
    c = match.group()
    return _ESCAPE_OUT.get(c) or "\\u%04x" % ord(c)


def quote(text: str) -> str:
    """A string as ECMAScript's ``JSON.stringify`` writes it (item 4 of [JSON-3])."""
    if not isinstance(text, str):
        raise TypeError(f"not a string: {text!r}")
    return '"' + _NEEDS_ESCAPE.sub(_escape, text) + '"'


def _scalar(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if type(value) is int:
        if abs(value) > MAX_INTEGER:
            raise ValueError(f"integer out of range: {value}")
        return str(value)
    if isinstance(value, str):
        return quote(value)
    raise TypeError(f"not a JSON value of this format: {value!r}")


def _canonical(value: Any, indent: int, out: list[str]) -> None:
    if isinstance(value, dict):
        if not value:
            out.append("{}")
            return
        pad = " " * (indent + 2)
        out.append("{\n")
        first = True
        for name, member in value.items():
            if not first:
                out.append(",\n")
            first = False
            out.append(pad)
            out.append(quote(name))
            out.append(": ")
            _canonical(member, indent + 2, out)
        out.append("\n" + " " * indent + "}")
    elif isinstance(value, list):
        if not value:
            out.append("[]")
            return
        pad = " " * (indent + 2)
        out.append("[\n")
        first = True
        for item in value:
            if not first:
                out.append(",\n")
            first = False
            out.append(pad)
            _canonical(item, indent + 2, out)
        out.append("\n" + " " * indent + "]")
    else:
        out.append(_scalar(value))


def canonical(value: Any) -> str:
    """The canonical form of [JSON-3], members in the order the dicts hold them."""
    out: list[str] = []
    _canonical(value, 0, out)
    out.append("\n")
    return "".join(out)


def canonical_bytes(value: Any) -> bytes:
    """The canonical form as UTF-8. Raises ``UnicodeEncodeError`` for an unpaired surrogate."""
    return canonical(value).encode("utf-8")


def _fingerprint(value: Any, out: list[str]) -> None:
    if isinstance(value, dict):
        out.append("{")
        for n, name in enumerate(sorted(value, key=utf16_sort_key)):
            if n:
                out.append(",")
            out.append(quote(name))
            out.append(":")
            _fingerprint(value[name], out)
        out.append("}")
    elif isinstance(value, list):
        out.append("[")
        for n, item in enumerate(value):
            if n:
                out.append(",")
            _fingerprint(item, out)
        out.append("]")
    else:
        out.append(_scalar(value))


def fingerprint_form(value: Any) -> bytes:
    """The fingerprint form of [JSON-4] (RFC 8785), as UTF-8."""
    out: list[str] = []
    _fingerprint(value, out)
    return "".join(out).encode("utf-8")
