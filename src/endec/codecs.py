"""Conversions ASCII décimal et variantes Base64 et Base85."""

import base64

ASCII_WHITESPACE = b" \t\n\r\v\f"


def encode_ascii(data: bytes) -> bytes:
    """Écrit les codes décimaux ASCII séparés par des espaces."""
    if not data.isascii():
        raise ValueError("ASCII exige des octets compris entre 0 et 127")
    return b" ".join(str(value).encode("ascii") for value in data)


def decode_ascii(data: bytes) -> bytes:
    """Lit des entiers ASCII de 0 à 127 séparés par des blancs ASCII."""
    output = bytearray()
    for position, token in enumerate(data.split(), start=1):
        if not token.isdigit():
            raise ValueError(
                f"entier décimal attendu au code ASCII {position}"
            )

        digits = token.lstrip(b"0")
        # Quatre chiffres significatifs suffisent à dépasser 127.
        value = int(digits[:4] or b"0")
        if value > 127:
            raise ValueError(
                f"code ASCII {position} hors de la plage 0 à 127"
            )
        output.append(value)
    return bytes(output)


def decode_base64(data: bytes) -> bytes:
    """Valide l'alphabet, le padding et les bits inutilisés de Base64."""
    decoded = base64.b64decode(data, validate=True)
    if base64.b64encode(decoded) != data:
        raise ValueError("forme Base64 non canonique")
    return decoded


def decode_base85(data: bytes) -> bytes:
    """Valide les groupes Base85, dont le dernier peut être raccourci."""
    if len(data) % 5 == 1:
        raise ValueError("groupe Base85 final incomplet")
    decoded = base64.b85decode(data)
    if base64.b85encode(decoded) != data:
        raise ValueError("forme Base85 non canonique")
    return decoded


def decode_ascii85(data: bytes) -> bytes:
    """Lit l'Ascii85 brut, Adobe ou terminé par le marqueur PDF."""
    payload = data.strip(ASCII_WHITESPACE)
    if payload.startswith(b"<~"):
        payload = payload[2:]
        if not payload.endswith(b"~>"):
            raise ValueError("délimiteur Ascii85 final '~>' manquant")
    payload = payload.removesuffix(b"~>").translate(None, ASCII_WHITESPACE)

    # Un 'z' valide représente un groupe complet de quatre octets nuls.
    tail = payload.rpartition(b"z")[2]
    if len(tail) % 5 == 1:
        raise ValueError("groupe Ascii85 final incomplet")
    return base64.a85decode(payload, ignorechars=b"")
