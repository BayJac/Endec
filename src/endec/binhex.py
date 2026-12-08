"""BinHex 4.0 (RFC 1741), avec restitution du data fork."""

import base64
import binascii
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import groupby, islice, repeat
from struct import Struct

_PREAMBLE = b"(This file must be converted with BinHex 4.0)"
_MACUTILS_PREAMBLE = b"(This file must be converted; you knew that already.)"
_HQX = b"!\"#$%&'()*+,-012345689@ABCDEFGHIJKLMNPQRSTUVXYZ[`abcdefhijklmpqr"
_BASE64 = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
_TO_HQX = bytes.maketrans(_BASE64, _HQX)
_FROM_HQX = bytes.maketrans(_HQX, _BASE64)
_FIELDS = Struct(">B4s4sHII")
_CRC = Struct(">H")
_MARKER = 0x90
_ESCAPED_MARKER = b"\x90\x00"
_LINE_LENGTH = 64


@dataclass(frozen=True)
class BinHexMetadata:
    """Nom MacRoman, codes Finder de quatre octets et drapeaux Finder."""

    filename: str = "data"
    file_type: bytes = b"????"
    creator: bytes = b"????"
    flags: int = 0


@dataclass(frozen=True)
class BinHexFile:
    """Data fork validé et longueur du resource fork."""

    metadata: BinHexMetadata
    data: bytes
    resource_length: int


def _encode_rle(data: bytes) -> bytes:
    output = bytearray()
    for value, group in groupby(data):
        count = sum(1 for _ in group)
        if value == _MARKER:
            output.extend(_ESCAPED_MARKER * count)
            continue

        blocks, remainder = divmod(count, 255)
        if blocks:
            output.extend(bytes((value, _MARKER, 255)) * blocks)
        if remainder >= 3:
            output.extend((value, _MARKER, remainder))
        else:
            output.extend(bytes((value,)) * remainder)
    return bytes(output)


def _decode_rle(data: bytes) -> Iterator[int]:
    source = iter(data)
    previous = None
    for value in source:
        if value == _MARKER:
            count = next(source, None)
            if count is None:
                raise ValueError("séquence RLE BinHex tronquée")
            if count:
                if previous is None or count < 3:
                    raise ValueError("répétition RLE BinHex invalide")
                yield from repeat(previous, count - 1)
                continue
        previous = value
        yield value


def _read_hqx(data: bytes) -> bytes:
    lines = iter(data.splitlines())
    for line in lines:
        if line in (_PREAMBLE, _MACUTILS_PREAMBLE):
            break
    else:
        raise ValueError("préambule BinHex 4.0 manquant")
    body = [line for line in lines if line]
    if (
        not body
        or not body[0].startswith(b":")
        or not body[-1].endswith(b":")
        or any(len(line) > _LINE_LENGTH for line in body)
    ):
        raise ValueError("délimiteurs ou longueur de ligne HQX invalides")

    payload = b"".join(body)[1:-1]
    if not payload or payload.translate(None, _HQX) or len(payload) % 4 == 1:
        raise ValueError("alphabet ou longueur HQX invalide")
    encoded = payload.translate(_FROM_HQX)
    decoded = base64.b64decode(encoded + b"=" * (-len(encoded) % 4))
    if base64.b64encode(decoded).rstrip(b"=") != encoded:
        raise ValueError("bits de bourrage HQX invalides")
    return decoded


def _read_exact(data: Iterator[int], count: int) -> bytes:
    if count > sys.maxsize:
        raise ValueError("fork BinHex trop grand pour cette plateforme")
    chunk = bytes(islice(data, count))
    if len(chunk) != count:
        raise ValueError("conteneur BinHex tronqué")
    return chunk


def _check_crc(data: Iterator[int], crc: int, field: str) -> None:
    if _read_exact(data, _CRC.size) != _CRC.pack(crc):
        raise ValueError(f"CRC BinHex invalide pour {field}")


def encode_binhex(
    data: bytes, metadata: BinHexMetadata = BinHexMetadata()
) -> bytes:
    """Écrit un conteneur BinHex 4.0 avec un resource fork vide."""
    filename = metadata.filename.encode("mac_roman")
    if not 1 <= len(filename) <= 63:
        raise ValueError("le nom BinHex doit avoir de 1 à 63 octets MacRoman")
    if len(metadata.file_type) != 4 or len(metadata.creator) != 4:
        raise ValueError("type et créateur BinHex exigent quatre octets")
    if not 0 <= metadata.flags <= 0xFFFF or len(data) > 0xFFFFFFFF:
        raise ValueError("drapeaux ou taille hors des limites BinHex")

    fields = _FIELDS.pack(
        0,
        metadata.file_type,
        metadata.creator,
        metadata.flags & 0xF800,
        len(data),
        0,
    )
    header = bytes((len(filename),)) + filename + fields
    raw = b"".join(
        (
            header,
            _CRC.pack(binascii.crc_hqx(header, 0)),
            data,
            _CRC.pack(binascii.crc_hqx(data, 0)),
            _CRC.pack(0),
        )
    )
    payload = base64.b64encode(_encode_rle(raw)).rstrip(b"=")
    frame = b":" + payload.translate(_TO_HQX) + b":"
    lines = (
        frame[pos : pos + _LINE_LENGTH]
        for pos in range(0, len(frame), _LINE_LENGTH)
    )
    return _PREAMBLE + b"\n\n" + b"\n".join(lines) + b"\n"


def encode_binhex_with_name(data: bytes, filename: str) -> bytes:
    """Transcrit un nom de fichier moderne vers les métadonnées MacRoman."""
    raw_name = filename.replace(":", "_").encode("mac_roman", "replace")[:63]
    return encode_binhex(data, BinHexMetadata(raw_name.decode("mac_roman")))


def read_binhex(data: bytes) -> BinHexFile:
    """Lit les métadonnées et vérifie les trois CRC du conteneur."""
    compressed = _read_hqx(data)
    source = _decode_rle(compressed)
    length = _read_exact(source, 1)[0]
    if not 1 <= length <= 63:
        raise ValueError("longueur du nom BinHex invalide")
    name = _read_exact(source, length)
    fields = _read_exact(source, _FIELDS.size)
    header_crc = binascii.crc_hqx(bytes((length,)) + name + fields, 0)
    _check_crc(source, header_crc, "l'en-tête")
    version, file_type, creator, flags, data_length, resource_length = (
        _FIELDS.unpack(fields)
    )
    if version != 0:
        raise ValueError("version de l'en-tête BinHex invalide")
    # Deux octets RLE peuvent ajouter au plus 254 répétitions.
    if data_length + resource_length > 127 * len(compressed):
        raise ValueError("longueurs des forks incompatibles avec le flux RLE")

    data_fork = _read_exact(source, data_length)
    _check_crc(source, binascii.crc_hqx(data_fork, 0), "le data fork")

    crc, remaining = 0, resource_length
    while remaining:
        block = _read_exact(source, min(remaining, 65536))
        crc = binascii.crc_hqx(block, crc)
        remaining -= len(block)
    _check_crc(source, crc, "le resource fork")
    if next(source, None) is not None:
        raise ValueError("octets inattendus après les forks BinHex")

    metadata = BinHexMetadata(
        name.decode("mac_roman"), file_type, creator, flags
    )
    return BinHexFile(metadata, data_fork, resource_length)


def decode_binhex(data: bytes) -> bytes:
    """Renvoie le data fork, avec validation intégrale du conteneur."""
    return read_binhex(data).data
