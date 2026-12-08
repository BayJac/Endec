"""Analyse de la ligne de commande et codes de retour."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .fileio import write_file
from .formats import FORMATS


def build_parser() -> argparse.ArgumentParser:
    """Déclare les commandes, les formats et les options de la CLI."""
    parser = argparse.ArgumentParser(
        prog="endec",
        usage=(
            "%(prog)s {--help,--version,--list}\n"
            "       %(prog)s {encode,decode} ..."
        ),
        description="Encode et décode des données.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="afficher les noms des formats, un par ligne",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    commands = parser.add_subparsers(
        dest="operation", metavar="{encode,decode}"
    )
    for operation, description in (
        ("encode", "encoder des données"),
        ("decode", "décoder des données"),
    ):
        command = commands.add_parser(
            operation,
            description=f"{description.capitalize()}.",
            help=description,
            allow_abbrev=False,
        )
        command.add_argument(
            "format", choices=FORMATS, help="format à utiliser"
        )
        source = command.add_mutually_exclusive_group()
        source.add_argument(
            "text",
            nargs="?",
            metavar="TEXTE",
            help="données littérales (stdin par défaut)",
        )
        source.add_argument(
            "-i",
            "--input",
            metavar="FICHIER",
            help="fichier source (- pour stdin)",
        )
        command.add_argument(
            "-o",
            "--output",
            metavar="FICHIER",
            help="fichier de sortie (- pour stdout, par défaut)",
        )
        command.add_argument(
            "-f",
            "--force",
            action="store_true",
            help="autoriser le remplacement du fichier de sortie",
        )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Affiche les informations ou convertit des octets."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        if args.operation is not None:
            parser.error("--list doit être utilisé sans sous-commande")
        print("\n".join(FORMATS))
        return 0

    if args.operation is None:
        parser.error("choisissez encode, decode ou --list")

    operation = f"{args.operation} {args.format}"
    codec = FORMATS[args.format]
    source = None if args.input in (None, "-") else Path(args.input)

    try:
        if args.text is not None:
            encoding = "utf-8" if args.operation == "encode" else "ascii"
            data = args.text.encode(encoding)
        elif source is None:
            data = sys.stdin.buffer.read()
        else:
            data = source.read_bytes()

        if args.operation == "decode":
            result = codec.decode(data)
        elif source is not None and codec.encode_with_name is not None:
            result = codec.encode_with_name(data, source.name)
        else:
            result = codec.encode(data)

        if args.output in (None, "-"):
            sys.stdout.buffer.write(result)
            sys.stdout.flush()
        else:
            write_file(Path(args.output), result, force=args.force)
    except BrokenPipeError:
        # Évite un nouvel essai de vidage du tampon à la sortie de Python.
        try:
            sys.stdout.close()
        except BrokenPipeError:
            pass
        print(
            f"endec : '{operation}' : flux fermé par le destinataire.",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError) as error:
        print(f"endec : '{operation}' : {error}", file=sys.stderr)
        return 1

    return 0
