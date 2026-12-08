"""Catalogue des formats et codecs à base d'octets."""

import base64
from collections.abc import Callable
from dataclasses import dataclass

from . import codecs
from .binhex import decode_binhex, encode_binhex, encode_binhex_with_name
from .uu_xx import decode_uu, decode_xx, encode_uu, encode_xx


@dataclass(frozen=True)
class Codec:
    """Paire de conversions entre données binaires et octets encodés."""

    encode: Callable[[bytes], bytes]
    decode: Callable[[bytes], bytes]
    encode_with_name: Callable[[bytes, str], bytes] | None = None


FORMATS: dict[str, Codec] = {
    "ascii": Codec(codecs.encode_ascii, codecs.decode_ascii),
    "uu": Codec(encode_uu, decode_uu, encode_uu),
    "xx": Codec(encode_xx, decode_xx, encode_xx),
    "base64": Codec(base64.b64encode, codecs.decode_base64),
    "base85": Codec(base64.b85encode, codecs.decode_base85),
    "ascii85": Codec(base64.a85encode, codecs.decode_ascii85),
    "binhex": Codec(encode_binhex, decode_binhex, encode_binhex_with_name),
}
