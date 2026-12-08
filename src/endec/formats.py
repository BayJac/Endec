"""Catalogue des formats et codecs à base d'octets."""

import base64
from collections.abc import Callable
from dataclasses import dataclass

from . import codecs


@dataclass(frozen=True)
class Codec:
    """Paire de conversions entre données binaires et octets encodés."""

    encode: Callable[[bytes], bytes]
    decode: Callable[[bytes], bytes]


FORMATS: dict[str, Codec | None] = {
    "ascii": Codec(codecs.encode_ascii, codecs.decode_ascii),
    "uu": None,
    "xx": None,
    "base64": Codec(base64.b64encode, codecs.decode_base64),
    "base85": Codec(base64.b85encode, codecs.decode_base85),
    "ascii85": Codec(base64.a85encode, codecs.decode_ascii85),
    "binhex": None,
}
