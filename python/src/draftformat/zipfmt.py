# SPDX-License-Identifier: Apache-2.0
"""The ZIP container (§4): reading under the limits of §4.5, and deterministic writing (§4.6).

Reading never trusts a declared size: every limit is enforced on the bytes actually produced while
decompressing ([LIM-2]). An entry that breaks a rule of [ZIP-1], [ZIP-2] or §4.5 is *damaged*: it
is returned with its stored bytes and a reason, and its content is not used.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

__all__ = [
    "FILE_LIMIT",
    "ENTRY_COUNT_LIMIT",
    "ENTRY_SIZE_LIMIT",
    "TOTAL_SIZE_LIMIT",
    "RATIO_LIMIT",
    "Entry",
    "Archive",
    "Refusal",
    "read_archive",
    "entry_names",
    "write_archive",
]

MiB = 1024 * 1024
FILE_LIMIT = 128 * MiB
ENTRY_COUNT_LIMIT = 512
ENTRY_SIZE_LIMIT = 64 * MiB
TOTAL_SIZE_LIMIT = 128 * MiB
RATIO_LIMIT = 200

_LOCAL = b"PK\x03\x04"
_CENTRAL = b"PK\x01\x02"
_END = b"PK\x05\x06"
_END64_LOCATOR = b"PK\x06\x07"
_DESCRIPTOR = b"PK\x07\x08"

_LOCAL_HEADER = struct.Struct("<4sHHHHHIIIHH")
_CENTRAL_HEADER = struct.Struct("<4sHHHHHHIIIHHHHHII")
_END_RECORD = struct.Struct("<4sHHHHIIH")


class Refusal(Exception):
    """The archive cannot be read at all: ``code`` is ``not-a-draft`` or ``over-limits``."""

    def __init__(self, code: str, reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


@dataclass
class Entry:
    """One member of the archive."""

    index: int
    """Zero-based position in the archive."""
    raw_name: bytes
    name: str | None
    """The name decoded as UTF-8, or None when it is not valid UTF-8 ([ZIP-4])."""
    flags: int
    method: int
    crc: int
    compressed_size: int
    size: int
    """The uncompressed size the archive declares."""
    raw: bytes
    """The entry's data as stored in the archive."""
    data: bytes | None = None
    """The uncompressed bytes, or None when the entry is damaged."""
    damage: str | None = None
    """Why the entry is damaged, or None."""

    @property
    def bytes_to_keep(self) -> bytes:
        """The bytes an editor writes back for this entry: its content, or as stored when damaged."""
        return self.data if self.data is not None else self.raw


@dataclass
class Archive:
    entries: list[Entry]
    directory_damaged: bool
    """True when the central directory could not be read and entries came from local headers."""


def _find_end_record(buf: bytes) -> int | None:
    """Where the end of central directory record begins, or None."""
    floor = max(0, len(buf) - _END_RECORD.size - 0xFFFF)
    at = len(buf) - _END_RECORD.size
    while at >= floor:
        at = buf.rfind(_END, floor, at + 4)
        if at < 0:
            return None
        comment_length = struct.unpack_from("<H", buf, at + 20)[0] if at + 22 <= len(buf) else -1
        if at + _END_RECORD.size + comment_length == len(buf):
            return at
        at -= 1
    return None


class _DirectoryDamaged(Exception):
    pass


def _read_directory(buf: bytes) -> list[Entry] | None:
    """Entries from the central directory, or None when it is missing or damaged."""
    end = _find_end_record(buf)
    if end is None:
        return None
    (_, disk, directory_disk, count_here, count, directory_size, directory_offset, _) = (
        _END_RECORD.unpack_from(buf, end)
    )
    if (
        count == 0xFFFF
        or directory_size == 0xFFFFFFFF
        or directory_offset == 0xFFFFFFFF
        or (end >= 20 and buf[end - 20 : end - 16] == _END64_LOCATOR)
    ):
        raise Refusal("not-a-draft", "the archive uses ZIP64, which this reader does not read")
    if count > ENTRY_COUNT_LIMIT:
        raise Refusal("over-limits", f"the archive declares {count} entries")
    if disk != 0 or directory_disk != 0 or count_here != count:
        return None
    if directory_offset + directory_size > end:
        return None
    entries: list[Entry] = []
    at = directory_offset
    try:
        for index in range(count):
            if at + _CENTRAL_HEADER.size > end:
                raise _DirectoryDamaged
            fields = _CENTRAL_HEADER.unpack_from(buf, at)
            (sig, _made, _needed, flags, method, _time, _date, crc, csize, usize,
             name_length, extra_length, comment_length, _disk, _internal, _external,
             local_offset) = fields
            if sig != _CENTRAL:
                raise _DirectoryDamaged
            name_start = at + _CENTRAL_HEADER.size
            at = name_start + name_length + extra_length + comment_length
            if at > end:
                raise _DirectoryDamaged
            raw_name = buf[name_start : name_start + name_length]
            raw = b""
            damage = None
            if local_offset + _LOCAL_HEADER.size <= len(buf) and buf[local_offset : local_offset + 4] == _LOCAL:
                local = _LOCAL_HEADER.unpack_from(buf, local_offset)
                data_start = local_offset + _LOCAL_HEADER.size + local[9] + local[10]
                if data_start + csize <= len(buf):
                    raw = buf[data_start : data_start + csize]
                else:
                    damage = "its data runs past the end of the file"
            else:
                damage = "its local header is missing"
            entries.append(
                Entry(index, raw_name, _decode_name(raw_name), flags, method, crc, csize, usize, raw,
                      damage=damage)
            )
    except _DirectoryDamaged:
        return None
    if at != directory_offset + directory_size:
        return None
    return entries


def _read_local_headers(buf: bytes) -> list[Entry]:
    """Entries read from their local headers, in order, as far as they are whole (§14.2)."""
    entries: list[Entry] = []
    at = 0
    while at + _LOCAL_HEADER.size <= len(buf) and buf[at : at + 4] == _LOCAL:
        (_, _needed, flags, method, _time, _date, crc, csize, usize, name_length,
         extra_length) = _LOCAL_HEADER.unpack_from(buf, at)
        name_start = at + _LOCAL_HEADER.size
        data_start = name_start + name_length + extra_length
        if data_start > len(buf):
            break
        raw_name = buf[name_start : name_start + name_length]
        if flags & 0x08:
            # Sizes follow the data in a descriptor. Only deflated data marks its own end.
            if method != 8:
                break
            inflater = zlib.decompressobj(-15)
            try:
                inflater.decompress(buf[data_start:], ENTRY_SIZE_LIMIT + 1)
            except zlib.error:
                break
            if not inflater.eof:
                break
            data_end = len(buf) - len(inflater.unused_data)
            after = data_end
            if buf[after : after + 4] == _DESCRIPTOR:
                after += 4
            if after + 12 > len(buf):
                break
            crc, csize, usize = struct.unpack_from("<III", buf, after)
            if csize != data_end - data_start:
                break
            next_at = after + 12
        else:
            data_end = data_start + csize
            if data_end > len(buf):
                break
            next_at = data_end
        entries.append(
            Entry(len(entries), raw_name, _decode_name(raw_name), flags, method, crc, csize, usize,
                  buf[data_start:data_end])
        )
        if len(entries) > ENTRY_COUNT_LIMIT:
            raise Refusal("over-limits", f"the archive holds more than {ENTRY_COUNT_LIMIT} entries")
        at = next_at
    return entries


def _decode_name(raw_name: bytes) -> str | None:
    try:
        return raw_name.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _extract(entry: Entry, total: int) -> int:
    """Decompress and check one entry; returns the new running total of uncompressed bytes."""
    if entry.damage is not None:
        return total
    if entry.flags & 0x01:
        entry.damage = "it is encrypted"
        return total
    if entry.method not in (0, 8):
        entry.damage = f"it uses compression method {entry.method}"
        return total
    if entry.size > ENTRY_SIZE_LIMIT:
        entry.damage = "it is larger than 64 MiB"
        return total
    if entry.method == 0:
        if entry.compressed_size != entry.size or len(entry.raw) != entry.size:
            entry.damage = "its stored size does not match its declared size"
            return total
        data = entry.raw
    else:
        if entry.size > RATIO_LIMIT * len(entry.raw):
            entry.damage = "its compression ratio is above 200 : 1"
            return total
        inflater = zlib.decompressobj(-15)
        try:
            data = inflater.decompress(entry.raw, entry.size + 1)
        except zlib.error:
            entry.damage = "its compressed data is corrupt"
            return total
        if len(data) != entry.size or not inflater.eof:
            entry.damage = "it does not inflate to its declared size"
            return total
    if zlib.crc32(data) != entry.crc:
        entry.damage = "it fails its CRC-32"
        return total
    if total + len(data) > TOTAL_SIZE_LIMIT:
        entry.damage = "it takes the archive past 128 MiB uncompressed"
        return total
    entry.data = data
    return total + len(data)


def read_archive(buf: bytes, *, local_header_recovery: bool = True) -> Archive:
    """Read every entry of ``buf``. Raises :class:`Refusal` when the archive cannot be read."""
    if len(buf) > FILE_LIMIT:
        raise Refusal("over-limits", "the file is larger than 128 MiB")
    if not buf.startswith(_LOCAL) and _find_end_record(buf) is None:
        raise Refusal("not-a-draft", "the file is not a ZIP archive")
    entries = _read_directory(buf)
    damaged = entries is None
    if entries is None:
        if not local_header_recovery or not buf.startswith(_LOCAL):
            raise Refusal("not-a-draft", "the archive's central directory cannot be read")
        entries = _read_local_headers(buf)
        if not entries:
            raise Refusal("not-a-draft", "no entry of the archive can be read")
    total = 0
    for entry in entries:
        total = _extract(entry, total)
    return Archive(entries, damaged)


def entry_names(buf: bytes) -> list[str]:
    """The decodable entry names of an archive, without decompressing anything. Never raises."""
    try:
        entries = _read_directory(buf)
        if entries is None:
            entries = _read_local_headers(buf)
    except Refusal:
        return []
    return [e.name for e in entries if e.name is not None]


def write_archive(entries: list[tuple[str, bytes]]) -> bytes:
    """A stored archive of ``(name, bytes)`` pairs, in order, as [DET-1] and [DET-2] require."""
    out = bytearray()
    directory = bytearray()
    for name, data in entries:
        raw_name = name.encode("utf-8")
        flags = 0x0800 if any(b > 0x7F for b in raw_name) else 0
        crc = zlib.crc32(data)
        offset = len(out)
        out += _LOCAL_HEADER.pack(_LOCAL, 20, flags, 0, 0x0000, 0x0021, crc, len(data), len(data),
                                  len(raw_name), 0)
        out += raw_name
        out += data
        directory += _CENTRAL_HEADER.pack(_CENTRAL, 20, 20, flags, 0, 0x0000, 0x0021, crc, len(data),
                                          len(data), len(raw_name), 0, 0, 0, 0, 0, offset)
        directory += raw_name
    directory_offset = len(out)
    out += directory
    out += _END_RECORD.pack(_END, 0, 0, len(entries), len(entries), len(directory), directory_offset, 0)
    return bytes(out)
