"""Analyse de la ligne de commande et codes de retour."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .fileio import write_file
from .formats import FORMATS

_CONVERSION_USAGE = "FORMAT [TEXTE | -i FICHIER] [-o FICHIER] [-f]"

_FORMAT_DESCRIPTIONS = {
    "ascii": "codes ASCII décimaux de 0 à 127",
    "uu": "UUencoding avec en-tête et lignes de données",
    "xx": "XXencoding avec son alphabet de 64 symboles",
    "base64": "Base64 standard (RFC 4648)",
    "base85": "Base85 avec l'alphabet RFC 1924",
    "ascii85": "Ascii85 brut, avec prise en charge d'Adobe et PDF en lecture",
    "binhex": "BinHex 4.0, data fork Macintosh avec contrôle CRC",
}

_GLOBAL_EXAMPLES = """\
Exemples
  endec encode base64 "Hello World"
  endec decode base64 "SGVsbG8gV29ybGQ="
  endec encode uu -i entree.bin -o sortie.uu
  endec encode xx -i entree.bin | endec decode xx -o copie.bin

Aide détaillée
  endec encode --help
  endec decode --help

Codes de retour
  0  succès
  1  données invalides ou erreur d'entrée/sortie (diagnostic sur stderr)
  2  syntaxe de commande invalide (diagnostic sur stderr)"""

_SOURCE_HELP = """\
Entrée et sortie
  Choisissez TEXTE ou -i. Sans source, EnDec lit stdin.
  Placez -- avant un TEXTE qui commence par un tiret.
  La sortie est binaire. Sans -o, EnDec écrit sur stdout."""

_ENCODE_EXAMPLES = """\
Exemples
  endec encode ascii "ZETA"
  endec encode uu -i entree.bin -o sortie.uu
  endec encode base64 -i - -o -"""

_DECODE_HELP = """\
Pour les formats à en-tête, choisissez la destination avec -o.
BinHex restitue le data fork. Les ressources Macintosh sont vérifiées puis
écartées.

Exemples
  endec decode base64 "SGVsbG8gV29ybGQ="
  endec decode binhex -i entree.hqx -o sortie.bin
  endec decode xx -i - -o copie.bin"""


def _add_help(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-h", "--help", action="help", help="afficher cette aide"
    )


def build_parser() -> argparse.ArgumentParser:
    """Déclare les commandes, les formats et les options de la CLI."""
    formats_help = "\n".join(
        f"  {name:<8} {_FORMAT_DESCRIPTIONS.get(name, '')}" for name in FORMATS
    )
    parser = argparse.ArgumentParser(
        prog="endec",
        usage=(
            "%(prog)s {-h,--help,--version,--list}\n"
            f"       %(prog)s {{encode,decode}} {_CONVERSION_USAGE}"
        ),
        description="Encode et décode du texte, des fichiers et des flux.",
        epilog=f"Formats\n{formats_help}\n\n{_GLOBAL_EXAMPLES}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
        add_help=False,
    )
    _add_help(parser)
    parser.add_argument(
        "--list",
        action="store_true",
        help="afficher uniquement les identifiants de formats, un par ligne",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="afficher la version d'EnDec",
    )

    commands = parser.add_subparsers(
        prog=parser.prog,
        dest="operation",
        title="Commandes",
        metavar="COMMANDE",
    )
    for operation, description, text_help, details in (
        (
            "encode",
            "encoder des données",
            "texte converti en UTF-8 avant encodage",
            _ENCODE_EXAMPLES,
        ),
        (
            "decode",
            "décoder des données",
            "texte ASCII dans le format encodé choisi",
            _DECODE_HELP,
        ),
    ):
        command = commands.add_parser(
            operation,
            usage=f"%(prog)s {_CONVERSION_USAGE}",
            description=f"{description.capitalize()}.",
            help=description,
            epilog=f"{_SOURCE_HELP}\n\n{details}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            allow_abbrev=False,
            add_help=False,
        )
        _add_help(command)
        command.add_argument(
            "format",
            choices=FORMATS,
            metavar="FORMAT",
            help=f"format à utiliser parmi {', '.join(FORMATS)}",
        )
        source = command.add_mutually_exclusive_group()
        source.add_argument(
            "text",
            nargs="?",
            metavar="TEXTE",
            help=text_help,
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
            help="fichier de sortie (- pour stdout)",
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
