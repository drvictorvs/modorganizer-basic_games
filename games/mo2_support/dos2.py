"""DOS2 Definitive Edition v13 package metadata and profile-local LSX generation.

Only the index and Mods/<directory>/meta.lsx are read. No extraction or external
tools. See Norbyte/lslib, LSLib/LS/PackageFormat.cs (PackageHeader13, FileEntry10).
"""

import struct
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

_ENTRY = struct.Struct("<256s6I")
_HEADER = struct.Struct("<IIIHBB16sI4s")
_LIMIT = 32 * 1024 * 1024
_CAMPAIGN = "1301db3d-1f54-4e98-9be5-5094030916e4"


@dataclass(frozen=True)
class Module:
    uuid: str
    folder: str
    name: str
    version: str
    md5: str = ""


def _unpack_block(data: bytes, expected: int) -> bytes:
    """Decode one raw LZ4 block with explicit input and output bounds."""
    pos = 0
    out = bytearray()

    def length(n: int) -> int:
        nonlocal pos
        if n == 15:
            while pos < len(data):
                extra = data[pos]
                pos += 1
                n += extra
                if extra != 255:
                    return n
            raise ValueError("Truncated block length")
        return n

    if not 0 <= expected <= _LIMIT:
        raise ValueError("Invalid block size")
    while pos < len(data):
        token = data[pos]
        pos += 1
        size = length(token >> 4)
        if pos + size > len(data) or len(out) + size > expected:
            raise ValueError("Invalid literal length")
        out.extend(data[pos : pos + size])
        pos += size
        if pos == len(data):
            break
        if pos + 2 > len(data):
            raise ValueError("Truncated offset")
        offset = data[pos] | data[pos + 1] << 8
        pos += 2
        size = 4 + length(token & 15)
        if offset == 0 or offset > len(out) or len(out) + size > expected:
            raise ValueError("Invalid back reference")
        start = len(out) - offset
        chunk = out[start : start + min(size, offset)]
        out.extend((chunk * ((size + offset - 1) // offset))[:size])
    if len(out) != expected:
        raise ValueError("Incorrect uncompressed size")
    return bytes(out)


def _metadata(xml: bytes) -> Module:
    node = ET.fromstring(xml).find(".//node[@id='ModuleInfo']")
    if node is None:
        raise ValueError("No ModuleInfo in meta.lsx")
    fields = {a.get("id"): a.get("value", "") for a in node.findall("attribute")}
    uid = str(UUID(fields.get("UUID", "")))
    folder = fields.get("Folder", "")
    if not folder or not fields.get("Version", "").isdecimal():
        raise ValueError(f"Missing folder or version for {uid}")
    return Module(uid, folder, fields.get("Name") or folder, fields["Version"],
                  fields.get("MD5", ""))


def modules(pak: Path) -> list[Module]:
    with pak.open("rb") as stream:
        total = stream.seek(0, 2)
        if total < _HEADER.size:
            raise ValueError("Missing package header")
        stream.seek(-_HEADER.size, 2)
        version, index, size, parts, flags, _, _, length, magic = _HEADER.unpack(
            stream.read(_HEADER.size)
        )
        if (version, length, magic) != (13, 40, b"LSPK") or flags & 4 or parts != 1:
            raise ValueError("Expected a single, non-solid DOS2 v13 package")
        if not 4 <= size <= _LIMIT or index + size > total - _HEADER.size:
            raise ValueError("Invalid file list")
        stream.seek(index)
        count = int.from_bytes(stream.read(4), "little")
        table = _unpack_block(stream.read(size - 4), count * _ENTRY.size)
        result: list[Module] = []
        for raw, offset, packed, unpacked, part, attrs, _crc in _ENTRY.iter_unpack(table):
            path = raw.partition(b"\0")[0].lower().replace(b"\\", b"/").split(b"/")
            if len(path) != 3 or path[0] != b"mods" or path[2] != b"meta.lsx":
                continue
            if part or offset + packed > index or max(packed, unpacked) > 2**21:
                raise ValueError("Invalid metadata entry")
            stream.seek(offset)
            data = stream.read(packed)
            match attrs & 15:
                case 0:
                    xml = data
                case 1:
                    decoder = zlib.decompressobj()
                    xml = decoder.decompress(data, unpacked + 1)
                    if not decoder.eof or len(xml) != unpacked:
                        raise ValueError("Invalid deflated metadata")
                case 2:
                    xml = _unpack_block(data, unpacked)
                case _:
                    raise ValueError("Unsupported metadata compression")
            result.append(_metadata(xml))
        return result


def collect(packages: Iterable[tuple[Path, bool]]) -> tuple[set[str], list[Module]]:
    """Identify managed UUIDs, resolving file and module conflicts by priority."""
    managed: set[str] = set()
    visible: dict[str, list[Module]] = {}
    for path, enabled in packages:
        try:
            found = modules(path)
        except (OSError, ValueError, ET.ParseError, zlib.error, struct.error) as err:
            if enabled:
                raise ValueError(f"{path.name}: {err}") from err
            continue
        managed.update(m.uuid for m in found)
        if enabled:
            name = path.name.casefold()
            visible.pop(name, None)
            visible[name] = found
    active: dict[str, Module] = {}
    for group in visible.values():
        for mod in group:
            if mod.uuid != _CAMPAIGN:
                active.pop(mod.uuid, None)
                active[mod.uuid] = mod
    managed.discard(_CAMPAIGN)
    return managed, list(active.values())


def render(template: bytes, managed: set[str], active: list[Module]) -> bytes:
    """Keep the campaign, unrelated modules and other LSX regions intact."""
    root = ET.fromstring(template)
    section = root.find(".//region[@id='ModuleSettings']/node[@id='root']")
    if section is None:
        raise ValueError("Expected a ModuleSettings region")
    children = section.find("children")
    if children is None:
        children = ET.SubElement(section, "children")

    def group(name: str) -> ET.Element:
        node = children.find(f"node[@id='{name}']")
        if node is None:
            node = ET.SubElement(children, "node", id=name)
        entries = node.find("children")
        if entries is None:
            entries = ET.SubElement(node, "children")
        for item in list(entries):
            ident = item.find("attribute[@id='UUID']")
            if ident is not None and ident.get("value", "").lower() in managed:
                entries.remove(item)
        return entries

    order, mods = group("ModOrder"), group("Mods")
    for mod in active:
        module = ET.SubElement(order, "node", id="Module")
        ET.SubElement(module, "attribute", id="UUID", value=mod.uuid, type="22")
        desc = ET.SubElement(mods, "node", id="ModuleShortDesc")
        for key, value, kind in (
            ("Folder", mod.folder, "30"),
            ("MD5", mod.md5, "23"),
            ("Name", mod.name, "22"),
            ("UUID", mod.uuid, "22"),
            ("Version", mod.version, "4"),
        ):
            ET.SubElement(desc, "attribute", id=key, value=value, type=kind)
    ET.indent(root, space="    ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
