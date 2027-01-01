"""Portable tests. Run python -m unittest discover -s plugin_tests."""

import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "games"))
from mo2_support import dos2  # noqa: E402
from mo2_support.profile import write_generated  # noqa: E402

A = "00000000-0000-0000-0000-000000000001"
B = "00000000-0000-0000-0000-000000000002"
C = "00000000-0000-0000-0000-000000000003"
TEMPLATE = f"""<save><region id="ModuleSettings"><node id="root"><children>
<node id="ModOrder"><children>
<node id="Module"><attribute id="UUID" value="{A}"/></node>
<node id="Module"><attribute id="UUID" value="{C}"/></node>
</children></node><node id="Mods"><children>
<node id="ModuleShortDesc"><attribute id="UUID" value="{dos2._CAMPAIGN}"/></node>
<node id="ModuleShortDesc"><attribute id="UUID" value="{A}"/></node>
</children></node></children></node></region></save>""".encode()


def literal(data: bytes) -> bytes:
    count, extra = divmod(len(data) - 15, 255)
    return b"\xf0" + b"\xff" * count + bytes([extra]) + data


def package(path: Path, uid: str, compression: int = 2) -> Path:
    meta = f"""<save><node id="ModuleInfo">
    <attribute id="UUID" value="{uid}"/><attribute id="Folder" value="test"/>
    <attribute id="Version" value="42"/><attribute id="Name" value="A &amp; B"/>
    </node></save>""".encode()
    content = [meta, zlib.compress(meta), literal(meta)][compression]
    entry = struct.pack(
        "<256s6I", b"Mods/test/meta.lsx", 0, len(content), len(meta), 0, compression, 0
    )
    table = struct.pack("<I", 1) + literal(entry)
    header = struct.pack(
        "<IIIHBB16sI4s", 13, len(content), len(table), 1, 0, 0, bytes(16), 40, b"LSPK"
    )
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(content + table + header)
    return path


def uuids(data: bytes, section: str = "ModOrder") -> list[str | None]:
    return [
        item.get("value")
        for item in ET.fromstring(data).findall(
            f".//node[@id='{section}']/children/node/attribute[@id='UUID']"
        )
    ]


class TestProfiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.temp = Path(folder.name)

    def test_v13_compression(self):
        for mode in range(3):
            with self.subTest(mode=mode):
                info = dos2.modules(package(self.temp / "test.pak", A, mode))
                self.assertEqual(info, [dos2.Module(A, "test", "A & B", "42")])

    def test_lz4_overlap(self):
        self.assertEqual(dos2._unpack_block(b"\x12a\x01\x00", 7), b"aaaaaaa")

    def test_malformed_blocks(self):
        for bad in (b"\xf0", b"\x00\x00\x00", b"\x01\x01", b"\x40a"):
            with self.assertRaises(ValueError):
                dos2._unpack_block(bad, 7)

    def test_reject_large_index(self):
        path = package(self.temp / "test.pak", A)
        data = bytearray(path.read_bytes())
        struct.pack_into("<I", data, struct.unpack_from("<I", data, -36)[0], 2**31)
        path.write_bytes(data)
        with self.assertRaises(ValueError):
            dos2.collect([(path, True)])

    def test_disabled_uuid_and_campaign(self):
        one = package(self.temp / "one.pak", A)
        two = package(self.temp / "two.pak", B)
        out = dos2.render(TEMPLATE, *dos2.collect([(one, False), (two, True)]))
        self.assertEqual(uuids(out), [C, B])
        self.assertEqual(uuids(out, "Mods"), [dos2._CAMPAIGN, B])
        self.assertEqual(uuids(TEMPLATE), [A, C])

    def test_conflict_and_priority(self):
        one = package(self.temp / "first" / "example.pak", A)
        two = package(self.temp / "second" / "Example.pak", B)
        other = package(self.temp / "other.pak", A)
        managed, active = dos2.collect([(one, True), (two, True)])
        self.assertEqual(managed, {A, B})
        self.assertEqual([m.uuid for m in active], [B])
        result = dos2.collect([(one, True), (two, True), (other, True)])
        self.assertEqual(uuids(dos2.render(TEMPLATE, *result)), [C, B, A])

    def test_missing_region(self):
        with self.assertRaises(ValueError):
            dos2.render(b"<save/>", set(), [])

    def test_profile_isolation(self):
        first = write_generated(self.temp, Path("one/order"), b"a")
        second = write_generated(self.temp, Path("two/order"), b"b")
        write_generated(self.temp, Path("one/order"), b"c")
        self.assertEqual(first.read_bytes(), b"c")
        self.assertEqual(second.read_bytes(), b"b")
        with self.assertRaises(ValueError):
            write_generated(self.temp, Path("../../outside"), b"bad")


if __name__ == "__main__":
    unittest.main()
