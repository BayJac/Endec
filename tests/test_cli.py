"""Tests unitaires de l'interface EnDec."""

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from endec import __version__
from endec.cli import main


class CliTests(unittest.TestCase):
    def invoke(self, *args: str) -> tuple[int, bytes, str]:
        output, stderr = io.BytesIO(), io.StringIO()
        with io.TextIOWrapper(output, encoding="utf-8") as stdout:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                try:
                    status = main(args)
                except SystemExit as exc:
                    assert isinstance(exc.code, int)
                    status = exc.code
            stdout.flush()
            return status, output.getvalue(), stderr.getvalue()

    def test_list(self) -> None:
        status, stdout, stderr = self.invoke("--list")
        self.assertEqual(status, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(
            stdout.decode("ascii").splitlines(),
            ["ascii", "uu", "xx", "base64", "base85", "ascii85", "binhex"],
        )

    def test_version(self) -> None:
        self.assertEqual(
            self.invoke("--version"),
            (0, f"endec {__version__}\n".encode("ascii"), ""),
        )

    def test_help(self) -> None:
        status, stdout, stderr = self.invoke("--help")
        self.assertEqual(status, 0)
        for token in (b"encode", b"decode", b"--list", b"--version"):
            self.assertIn(token, stdout)
        self.assertEqual(stderr, "")

    def test_help_for_each_operation(self) -> None:
        for operation in ("encode", "decode"):
            with self.subTest(operation=operation):
                status, stdout, stderr = self.invoke(operation, "--help")
                self.assertEqual(status, 0)
                for token in (b"base64", b"--input", b"--output", b"--force"):
                    self.assertIn(token, stdout)
                self.assertEqual(stderr, "")

    def test_invalid_syntax(self) -> None:
        for args in (
            (),
            ("encode",),
            ("decode", "unknown"),
            ("encode", "ascii", "ZETA", "-i", "sample"),
            ("encode", "ascii", "", "-i", "sample"),
            ("--list", "decode", "uu"),
            ("--ver",),
        ):
            with self.subTest(args=args):
                status, stdout, stderr = self.invoke(*args)
                self.assertEqual(status, 2)
                self.assertEqual(stdout, b"")
                self.assertTrue(stderr)

    def test_literal_conversions(self) -> None:
        for args, expected in (
            (("encode", "ascii", "ZETA"), b"90 69 84 65"),
            (("decode", "ascii", "90 69 84 65"), b"ZETA"),
            (("encode", "ascii", ""), b""),
            (("encode", "ascii", "--", "-"), b"45"),
            (("encode", "base64", "Hello World"), b"SGVsbG8gV29ybGQ="),
            (("decode", "base64", "SGVsbG8gV29ybGQ="), b"Hello World"),
            (("encode", "base64", "café"), b"Y2Fmw6k="),
            (("decode", "base64", "AP8NCg=="), b"\x00\xff\r\n"),
            (("encode", "base85", "abcd", "-o", "-"), b"VPa!s"),
            (("decode", "ascii85", "<~@:E_W~>"), b"abcd"),
        ):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args), (0, expected, ""))

    def test_invalid_data_sends_no_output(self) -> None:
        for args in (
            ("encode", "ascii", "é"),
            ("decode", "ascii", "65 128"),
            ("decode", "base64", "SGVsbG8=!?"),
            ("decode", "base64", "é"),
            ("decode", "base85", "VPa!s0"),
            ("decode", "ascii85", "<~z!~>"),
        ):
            with self.subTest(args=args):
                status, stdout, stderr = self.invoke(*args)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, b"")
                self.assertIn(f"{args[0]} {args[1]}", stderr)

    def test_unavailable_formats_and_streams(self) -> None:
        for args in (
            ("decode", "ascii"),
            ("decode", "base64", "-i", "-", "-o", "-"),
            ("decode", "xx", "data"),
        ):
            with self.subTest(args=args):
                status, stdout, stderr = self.invoke(*args)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, b"")
                self.assertIn(f"{args[0]} {args[1]}", stderr)

    def test_operations_leave_files_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory, "input")
            output_path = Path(directory, "output")
            output_path.write_bytes(b"\x00\xff")

            for operation, format_name in (
                ("encode", "uu"),
                ("decode", "binhex"),
                ("decode", "base64"),
            ):
                with self.subTest(operation=operation):
                    status, stdout, stderr = self.invoke(
                        operation,
                        format_name,
                        "-i",
                        str(input_path),
                        "-o",
                        str(output_path),
                        "--force",
                    )
                    self.assertEqual(status, 1)
                    self.assertEqual(stdout, b"")
                    self.assertIn(f"{operation} {format_name}", stderr)
                    self.assertEqual(output_path.read_bytes(), b"\x00\xff")
                    self.assertFalse(input_path.exists())

    def test_unavailable_operation_does_not_create_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory, "output")
            status, _, _ = self.invoke(
                "encode", "base85", "data", "-o", str(output_path)
            )
            self.assertEqual(status, 1)
            self.assertFalse(output_path.exists())
