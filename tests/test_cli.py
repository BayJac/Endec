"""Tests unitaires de l'interface EnDec."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import endec
from endec import __version__
from endec.binhex import BinHexMetadata, encode_binhex, read_binhex
from endec.cli import main
from endec.formats import FORMATS
from endec.uu_xx import encode_uu, encode_xx


class CliTests(unittest.TestCase):
    def invoke(
        self, *args: str, stdin_data: bytes = b""
    ) -> tuple[int, bytes, str]:
        input_buffer = io.BytesIO(stdin_data)
        output, stderr = io.BytesIO(), io.StringIO()
        with (
            io.TextIOWrapper(input_buffer, encoding="utf-8") as stdin,
            io.TextIOWrapper(output, encoding="utf-8", newline="\n") as stdout,
            patch("sys.stdin", stdin),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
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
        help_text = stdout.decode("utf-8")
        for token in (
            "--list",
            "--version",
            "endec encode --help",
            "endec decode --help",
            " | endec decode xx ",
            "Codes de retour",
        ):
            self.assertIn(token, help_text)
        for name in FORMATS:
            self.assertRegex(help_text, rf"(?m)^  {name} +\S")
        self.assertEqual(self.invoke("-h"), (0, stdout, ""))
        self.assertEqual(stderr, "")

    def test_help_for_each_operation(self) -> None:
        for operation in ("encode", "decode"):
            with self.subTest(operation=operation):
                result = self.invoke(operation, "--help")
                status, stdout, stderr = result
                self.assertEqual(status, 0)
                help_text = stdout.decode("utf-8")
                usage = help_text.splitlines()[0]
                self.assertIn(f"endec {operation} FORMAT", usage)
                self.assertIn("[TEXTE | -i FICHIER]", usage)
                self.assertNotIn("{encode,decode}", usage)
                for token in (
                    *FORMATS,
                    "--input",
                    "--output",
                    "--force",
                    "stdin",
                    "stdout",
                    "Placez -- avant un TEXTE",
                    "Exemples",
                ):
                    self.assertIn(token, help_text)
                if operation == "decode":
                    self.assertIn("data fork", help_text)
                self.assertEqual(self.invoke(operation, "-h"), result)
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
            (("encode", "uu", "abc"), b"begin 644 data\n#86)C\n`\nend\n"),
            (("decode", "xx", "begin 644 data\n-EE++\n+\nend"), b"A"),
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

    def test_stdin_and_stdout(self) -> None:
        for args, data, expected in (
            (("decode", "ascii"), b"0 127", b"\x00\x7f"),
            (("decode", "base64", "-i", "-", "-o", "-"), b"AP8=", b"\x00\xff"),
            (("encode", "base64"), b"\x00\xff", b"AP8="),
        ):
            with self.subTest(args=args):
                self.assertEqual(
                    self.invoke(*args, stdin_data=data), (0, expected, "")
                )

    def test_missing_input_leaves_existing_output_untouched(self) -> None:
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

    def test_invalid_input_never_opens_destination(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory, "output")
            args = (
                "decode", "base64", "bad!", "-o", str(output_path), "--force"
            )
            for existing in (False, True):
                with self.subTest(existing=existing):
                    if existing:
                        output_path.write_bytes(b"old")
                    status, stdout, stderr = self.invoke(*args)
                    self.assertEqual(status, 1)
                    self.assertEqual(stdout, b"")
                    self.assertTrue(stderr)
                    if existing:
                        self.assertEqual(output_path.read_bytes(), b"old")
                    else:
                        self.assertFalse(output_path.exists())

    def test_round_trip_binary_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            raw = b"\0\xff\r\n\x90" + bytes(range(256))
            source = Path(directory, "fichier binaire.dat")
            source.write_bytes(raw)
            formats = ("uu", "xx", "binhex", "base64", "base85", "ascii85")
            for format_name in formats:
                with self.subTest(format_name=format_name):
                    encoded = Path(directory, format_name)
                    decoded = Path(directory, f"roundtrip-{format_name}")
                    self.assertEqual(
                        self.invoke(
                            "encode", format_name, "-i", str(source),
                            "-o", str(encoded),
                        ),
                        (0, b"", ""),
                    )
                    if format_name in ("uu", "xx"):
                        self.assertIn(
                            b"begin 644 fichier binaire.dat\n",
                            encoded.read_bytes(),
                        )
                    if format_name == "binhex":
                        metadata = read_binhex(encoded.read_bytes()).metadata
                        self.assertEqual(metadata.filename, source.name)
                    self.assertEqual(
                        self.invoke(
                            "decode", format_name, "-i", str(encoded),
                            "-o", str(decoded),
                        ),
                        (0, b"", ""),
                    )
                    self.assertEqual(decoded.read_bytes(), raw)

    def test_path_overwrite_requires_force(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "output")
            path.write_bytes(b"original")
            args = ("encode", "base64", "-i", str(path), "-o", str(path))
            status, stdout, stderr = self.invoke(*args)
            self.assertEqual(status, 1)
            self.assertEqual(stdout, b"")
            self.assertIn("--force", stderr)
            self.assertEqual(path.read_bytes(), b"original")
            self.assertEqual(self.invoke(*args, "-f"), (0, b"", ""))
            self.assertEqual(path.read_bytes(), b"b3JpZ2luYWw=")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_failed_replace_removes_only_temporary_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "output")
            path.write_bytes(b"original")
            with patch("endec.fileio.os.replace", side_effect=PermissionError):
                status, stdout, stderr = self.invoke(
                    "encode", "base64", "new", "-o", str(path), "--force"
                )
            self.assertEqual(status, 1)
            self.assertEqual(stdout, b"")
            self.assertTrue(stderr)
            self.assertEqual(path.read_bytes(), b"original")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_binary_pipe_between_processes(self) -> None:
        raw = bytes(range(256))
        command = [sys.executable, "-m", "endec"]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "data.bin")
            source.write_bytes(raw)
            with subprocess.Popen(
                [*command, "encode", "binhex", "-i", str(source)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            ) as producer:
                assert producer.stdout is not None
                assert producer.stderr is not None
                decoded = subprocess.run(
                    [*command, "decode", "binhex"],
                    stdin=producer.stdout,
                    capture_output=True,
                    timeout=15,
                )
                producer.stdout.close()
                self.assertEqual(producer.wait(timeout=15), 0)
                self.assertEqual(producer.stderr.read(), b"")
        self.assertEqual(decoded.returncode, 0, decoded.stderr)
        self.assertEqual(decoded.stdout, raw)

    def test_never_extracts_using_encoded_filename(self) -> None:
        raw = b"\x00\xff"
        filename = "../extraction.bin"
        assert endec.__file__ is not None
        package_root = Path(endec.__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=str(package_root))
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            cwd = base / "inner"
            cwd.mkdir()
            for format_name, data in (
                ("uu", encode_uu(raw, filename)),
                ("xx", encode_xx(raw, filename)),
                ("binhex", encode_binhex(raw, BinHexMetadata(filename))),
            ):
                with self.subTest(format_name=format_name):
                    args = [
                        sys.executable, "-m", "endec", "decode", format_name
                    ]
                    result = subprocess.run(
                        args, input=data, capture_output=True, cwd=cwd,
                        env=env, timeout=15,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, raw)
                    self.assertEqual(list(base.iterdir()), [cwd])
                    self.assertEqual(list(cwd.iterdir()), [])
