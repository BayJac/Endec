"""Analyse de la ligne de commande et codes de retour."""

import argparse
import sys
from collections.abc import Sequence

from . import __version__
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
            help="données littérales (stdin prévu si la source est omise)",
        )
        source.add_argument(
            "-i",
            "--input",
            metavar="FICHIER",
            help="fichier source ou stdin (-), prévu en phase 4",
        )
        command.add_argument(
            "-o",
            "--output",
            metavar="FICHIER",
            help="destination (- pour stdout, fichiers prévus en phase 4)",
        )
        command.add_argument(
            "-f",
            "--force",
            action="store_true",
            help="autoriser le remplacement du fichier de sortie (phase 4)",
        )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Affiche les informations ou convertit les données littérales."""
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
    if codec is None:
        print(f"endec : '{operation}' est indisponible.", file=sys.stderr)
        return 1

    if args.text is None or args.output not in (None, "-"):
        print(
            f"endec : '{operation}' : les fichiers et la lecture sur stdin "
            "sont prévus en phase 4.",
            file=sys.stderr,
        )
        return 1

    try:
        if args.operation == "encode":
            result = codec.encode(args.text.encode("utf-8"))
        else:
            result = codec.decode(args.text.encode("ascii"))
    except ValueError as error:
        print(f"endec : '{operation}' : {error}", file=sys.stderr)
        return 1

    sys.stdout.buffer.write(result)
    return 0
