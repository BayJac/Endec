"""Vecteurs indépendants pour UUencoding, XXencoding et BinHex 4.0."""

import base64
import binascii
import struct
import unittest

from endec.binhex import (
    BinHexMetadata,
    decode_binhex,
    encode_binhex,
    read_binhex,
)
from endec.uu_xx import decode_uu, decode_xx, encode_uu, encode_xx

# figure.bin encodé par uuenview 0.5.20 (`-u` et `-x`).
REFERENCE_DATA = b"\x00\x01Hello\x90AAAAA\xff"
UU_REFERENCE = b"begin 600 figure.bin\n.``%(96QL;Y!!04%!0?\\`\n`\nend\n\n"
XX_REFERENCE = b"begin 600 figure.bin\nC++36NKlgPt--EI3-ETw+\n+\nend\n\n"

# Sortie de macutils binhex 2.0b3 sur un MacBinary TEXT/ttxt avec deux forks.
HQX_REFERENCE = (
    b"(This file must be converted; you knew that already.)\n\n"
    b":#QCTCh9bC5jLD@i!9%9B9(4dH(5S!!!!!!i!!!!'5Ci!!8KPE'a[N!\"\"N!Ar5lp\n"
    b"bFh*M!*!!daF:\n"
)


def hqx_frame(packed: bytes) -> bytes:
    """Encapsule des octets préassemblés pour les tests négatifs."""
    alphabet = (
        b"!\"#$%&'()*+,-012345689@ABCDEFGHIJKLMNPQRSTUVXYZ[`abcdefhijklmpqr"
    )
    standard = (
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    )
    table = bytes.maketrans(standard, alphabet)
    encoded = base64.b64encode(packed).rstrip(b"=").translate(table)
    frame = b":" + encoded + b":"
    lines = (frame[pos : pos + 64] for pos in range(0, len(frame), 64))
    preamble = b"(This file must be converted with BinHex 4.0)\n\n"
    return preamble + b"\n".join(lines)


class UuXxTests(unittest.TestCase):
    def test_reference_frames_and_historical_uu_spaces(self) -> None:
        uu_spaces = UU_REFERENCE.replace(b"`", b" ").replace(b"\n", b"\r\n")
        self.assertEqual(
            decode_uu(b"Preamble\r\n" + uu_spaces), REFERENCE_DATA
        )
        self.assertEqual(decode_xx(XX_REFERENCE), REFERENCE_DATA)
        self.assertEqual(
            encode_uu(REFERENCE_DATA, "figure.bin"),
            UU_REFERENCE.replace(b"600", b"644").removesuffix(b"\n"),
        )
        self.assertEqual(
            encode_xx(REFERENCE_DATA, "figure.bin"),
            XX_REFERENCE.replace(b"600", b"644").removesuffix(b"\n"),
        )

    def test_line_length_and_padding_for_partial_lines(self) -> None:
        for encode, decode in ((encode_uu, decode_uu), (encode_xx, decode_xx)):
            for size in (0, 1, 2, 44, 45, 46, 47, 90):
                with self.subTest(format=encode.__name__, size=size):
                    raw = bytes(range(size))
                    wrapped = encode(raw)
                    lines = wrapped.splitlines()[1:-2]
                    sizes = range(0, size, 45)
                    expected = [
                        1 + 4 * ((min(size - i, 45) + 2) // 3) for i in sizes
                    ]
                    self.assertEqual(list(map(len, lines)), expected)
                    self.assertEqual(decode(wrapped), raw)

    def test_rejects_bad_envelope_or_line(self) -> None:
        for data in (
            UU_REFERENCE.replace(b"begin", b"BEGIN"),
            UU_REFERENCE.replace(b"600", b"698"),
            UU_REFERENCE.replace(b".``%", b"~``%"),
            UU_REFERENCE.replace(b".``%", b"-``%"),
            UU_REFERENCE.replace(b"?\\`", b"?\\!"),
            UU_REFERENCE.replace(b"\n`\n", b"\n"),
            UU_REFERENCE.replace(b"end", b"fin"),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_uu(data)
        for data in (
            XX_REFERENCE.replace(b"\n+\n", b"\n`\n"),
            XX_REFERENCE.replace(b"ETw+", b"ETw-"),
            XX_REFERENCE.replace(b"ETw+", b"ET+/"),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_xx(data)


class BinHexTests(unittest.TestCase):
    def test_macutils_forks_and_finder_metadata(self) -> None:
        for eol in (b"\n", b"\r", b"\r\n"):
            decoded = read_binhex(HQX_REFERENCE.replace(b"\n", eol))
            self.assertEqual(decoded.data, REFERENCE_DATA)
            self.assertEqual(decoded.resource_length, 6)
            self.assertEqual(
                decoded.metadata,
                BinHexMetadata("figure.bin", b"TEXT", b"ttxt", 0xA800),
            )

    def test_rle_and_wrapping(self) -> None:
        raw = b"A" * 512 + b"\x90" * 8 + bytes(range(256))
        metadata = BinHexMetadata("Résumé", b"TEXT", b"ttxt", 0xA803)
        wrapped = encode_binhex(raw, metadata)
        lines = wrapped.splitlines()
        self.assertEqual(
            lines[0], b"(This file must be converted with BinHex 4.0)"
        )
        self.assertTrue(lines[2].startswith(b":"))
        self.assertTrue(lines[-1].endswith(b":"))
        self.assertTrue(all(len(line) <= 64 for line in lines))
        decoded = read_binhex(wrapped)
        self.assertEqual(decoded.data, raw)
        self.assertEqual(decoded.resource_length, 0)
        self.assertEqual(decoded.metadata.flags, 0xA800)
        self.assertEqual(decoded.metadata.filename, "Résumé")

    def test_all_three_corrupted_crcs_are_rejected(self) -> None:
        fields = struct.pack(">B4s4sHII", 0, b"TEXT", b"ttxt", 0, 3, 3)
        header = b"\x01N" + fields
        sections = (header, b"ABC", b"XYZ")
        fields = ("en-tête", "data fork", "resource fork")
        for damaged, field in enumerate(fields):
            raw = bytearray()
            for index, chunk in enumerate(sections):
                crc = binascii.crc_hqx(chunk, 0) ^ (index == damaged)
                raw.extend(chunk + struct.pack(">H", crc))
            packed = bytes(raw).replace(b"\x90", b"\x90\x00")
            with self.subTest(field=field), self.assertRaisesRegex(
                ValueError, f"CRC.*{field}"
            ):
                decode_binhex(hqx_frame(packed))

    def test_truncation_rle_and_hqx_errors(self) -> None:
        for data in (
            HQX_REFERENCE.removesuffix(b":\n"),
            HQX_REFERENCE.replace(b":#Q", b":/Q"),
            HQX_REFERENCE.replace(b"\nbFh", b"bFh"),
            hqx_frame(b"\x90"),
            hqx_frame(b"\x90\xff"),
            hqx_frame(b"\x01N"),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_binhex(data)

    def test_metadata_size_limits(self) -> None:
        for metadata in (
            BinHexMetadata(""),
            BinHexMetadata("x" * 64),
            BinHexMetadata("Name", b"TEXT2"),
            BinHexMetadata(flags=0x10000),
        ):
            with self.subTest(metadata=metadata):
                with self.assertRaises(ValueError):
                    encode_binhex(b"", metadata)
