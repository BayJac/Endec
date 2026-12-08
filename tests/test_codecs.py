"""Vecteurs de conversion et validation des données encodées."""

import unittest

from endec.codecs import (
    decode_ascii,
    decode_ascii85,
    decode_base64,
    decode_base85,
    encode_ascii,
)
from endec.formats import FORMATS


class AsciiTests(unittest.TestCase):
    def test_decimal_notation(self) -> None:
        self.assertEqual(
            encode_ascii(b"\x00 ZETA\x7f"), b"0 32 90 69 84 65 127"
        )
        self.assertEqual(
            decode_ascii(b"\t0000 32\r\n090\f127\v"), b"\x00 Z\x7f"
        )
        self.assertEqual(decode_ascii(b"0" * 5000 + b"65"), b"A")

    def test_ascii_rejects_non_ascii_bytes(self) -> None:
        with self.assertRaises(ValueError):
            encode_ascii(b"abc\x80")

    def test_ascii_rejects_invalid_decimal_tokens(self) -> None:
        for data in (
            b"128", b"-1", b"+1", b"0x41", b"6_5", b"65,66", b"\xa0",
            b"9" * 5000,
        ):
            with self.subTest(data=data[:15]), self.assertRaises(ValueError):
                decode_ascii(data)


class BaseCodecsTests(unittest.TestCase):
    def test_reference_vectors(self) -> None:
        vectors = {
            # RFC 4648, section 10.
            "base64": (
                (b"", b""), (b"f", b"Zg=="), (b"fo", b"Zm8="),
                (b"foo", b"Zm9v"), (b"foob", b"Zm9vYg=="),
                (b"fooba", b"Zm9vYmE="), (b"foobar", b"Zm9vYmFy"),
            ),
            # 84 et 85 en base 85, avec l'alphabet de la RFC 1924.
            "base85": (
                (b"\0" * 4, b"00000"),
                (b"\0\0\0\x54", b"0000~"),
                (b"\0\0\0\x55", b"00010"),
                (b"\0", b"00"),
            ),
            "ascii85": (
                (b"Man ", b"9jqo^"),
                (b"\0" * 4, b"z"),
                (b"\0" * 3, b"!!!!"),
            ),
        }
        for format_name, pairs in vectors.items():
            codec = FORMATS[format_name]
            assert codec is not None
            for raw, encoded in pairs:
                with self.subTest(format_name=format_name, raw=raw):
                    self.assertEqual(codec.encode(raw), encoded)
                    self.assertEqual(codec.decode(encoded), raw)

    def test_binary_round_trip(self) -> None:
        for format_name, codec in FORMATS.items():
            if codec is None:
                continue
            alphabet = range(128 if format_name == "ascii" else 256)
            for data in (b"", bytes(alphabet), b"\x00\x7f\x00"):
                with self.subTest(format_name=format_name, size=len(data)):
                    self.assertEqual(codec.decode(codec.encode(data)), data)

        for codec in (FORMATS["base85"], FORMATS["ascii85"]):
            assert codec is not None
            for size in range(1, 8):
                data = b"\xff" * size
                self.assertEqual(codec.decode(codec.encode(data)), data)

    def test_base64_rejects_invalid_alphabet_and_padding(self) -> None:
        for data in (
            b"Zg", b"Zg=", b"Zg===", b"Zh==", b"Zm9=", b"Zm9v=",
            b"Zg==Zg==", b"Zg==\n", b"Z g==", b"_w==", b"Zg?=",
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_base64(data)

    def test_base85_rejects_invalid_groups(self) -> None:
        for data in (b"0", b"000000", b"01", b"0000 ", b"~~~~~", b"00000/"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_base85(data)

    def test_ascii85_accepts_wrappers_and_whitespace(self) -> None:
        for data in (b"<~9jq o^\n~>", b"9jqo^~>", b"\f9jq\vo^\r\t"):
            with self.subTest(data=data):
                self.assertEqual(decode_ascii85(data), b"Man ")
        self.assertEqual(decode_ascii85(b"!!!!! z"), b"\0" * 8)
        self.assertEqual(decode_ascii85(b"<~~>"), b"")

    def test_ascii85_rejects_invalid_groups_and_delimiters(self) -> None:
        for data in (
            b"!", b"z!", b"!z", b"y", b"uuuuu", b"<~z", b"<~>",
            b"<~z~ >", b"<~z~>z",
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode_ascii85(data)
