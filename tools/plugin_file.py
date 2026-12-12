"""A small reader for Bethesda plugin files (.esp/.esm), enough for tests to check what an xEdit script saved.

Layout (FO4): a plugin is a TES4 header record followed by groups (GRUP) of records, nested.
    record header: type (4 chars), data size (u32), flags (u32), form ID (u32), 8 more bytes  = 24 bytes
    group header:  "GRUP", total size including this header (u32), 16 more bytes              = 24 bytes
    record data:   subrecords: type (4 chars), size (u16), data. "XXXX" (u32) sets the next subrecord's size.
A record with flag 0x00040000 is compressed: u32 uncompressed size, then zlib data.
Form IDs: the top byte is an index into the plugin's master list (MAST); an index equal to the number of
masters means the plugin's own record.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

COMPRESSED = 0x00040000


def subrecords(data: bytes) -> list[tuple[str, bytes]]:
    out, pos, big = [], 0, None
    while pos + 6 <= len(data):
        kind = data[pos:pos + 4].decode("latin-1")
        size = struct.unpack_from("<H", data, pos + 4)[0]
        pos += 6
        if kind == "XXXX":
            big = struct.unpack_from("<I", data, pos)[0]
            pos += size
            continue
        if big is not None:
            size, big = big, None
        out.append((kind, data[pos:pos + size]))
        pos += size
    return out


class Plugin:
    def __init__(self, path: Path):
        raw = path.read_bytes()
        self.records: dict[tuple[str, int], list[tuple[str, bytes]]] = {}  # (type, form ID) -> subrecords
        header_size = struct.unpack_from("<I", raw, 4)[0]
        self.masters = [d.rstrip(b"\0").decode("latin-1") for k, d in subrecords(raw[24:24 + header_size]) if k == "MAST"]
        self._walk(raw, 24 + header_size, len(raw))

    def _walk(self, raw: bytes, pos: int, end: int) -> None:
        while pos < end:
            kind = raw[pos:pos + 4].decode("latin-1")
            size = struct.unpack_from("<I", raw, pos + 4)[0]
            if kind == "GRUP":
                self._walk(raw, pos + 24, pos + size)
                pos += size
                continue
            flags, form_id = struct.unpack_from("<II", raw, pos + 8)
            data = raw[pos + 24:pos + 24 + size]
            if flags & COMPRESSED:
                data = zlib.decompress(data[4:])
            self.records[(kind, form_id)] = subrecords(data)
            pos += 24 + size

    def form_id(self, master: str, local_id: int) -> int:
        """The form ID this plugin stores for a master's record."""
        index = [m.lower() for m in self.masters].index(master.lower())
        return (index << 24) | local_id

    def record(self, kind: str, master: str, local_id: int) -> dict[str, bytes] | None:
        subs = self.records.get((kind, self.form_id(master, local_id)))
        return dict(subs) if subs is not None else None
