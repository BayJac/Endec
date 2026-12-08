"""Enveloppes UUencoding et XXencoding, à raison de 45 octets par ligne."""

import binascii

_UU_ALPHABET = b"`" + bytes(range(33, 96))
_XX_ALPHABET = (
    b"+-0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
)
_BYTES_PER_LINE = 45


def _encode(data: bytes, filename: str, alphabet: bytes) -> bytes:
    # Le nom reste imprimable et tient sur une seule ligne d'en-tête.
    name = "".join(c if " " <= c <= "~" else "_" for c in filename).strip()
    translation = bytes.maketrans(_UU_ALPHABET, alphabet)
    lines = [b"begin 644 " + (name or "data").encode("ascii") + b"\n"]
    for offset in range(0, len(data), _BYTES_PER_LINE):
        chunk = data[offset : offset + _BYTES_PER_LINE]
        line = binascii.b2a_uu(chunk, backtick=True)
        lines.append(line.translate(translation))
    lines.append(alphabet[:1] + b"\nend\n")
    return b"".join(lines)


def _decode(data: bytes, alphabet: bytes) -> bytes:
    lines = iter(data.splitlines())
    for line in lines:
        if line.startswith((b"begin ", b"begin\t")):
            fields = line.split(maxsplit=2)
            if len(fields) != 3 or len(fields[1]) not in (3, 4):
                raise ValueError("en-tête 'begin MODE NOM' invalide")
            if fields[1].translate(None, b"01234567"):
                raise ValueError("mode octal invalide dans l'en-tête")
            # Le mode et le nom ne déterminent jamais la sortie.
            break
    else:
        raise ValueError("en-tête 'begin' manquant")

    translation = bytes.maketrans(alphabet, _UU_ALPHABET)
    output = bytearray()
    for line in lines:
        if alphabet == _UU_ALPHABET:
            line = line.replace(b" ", b"`")
        if not line or line.translate(None, alphabet):
            raise ValueError("caractères de ligne invalides")

        count = alphabet.index(line[0])
        if count == 0:
            if len(line) != 1 or next(lines, None) != b"end":
                raise ValueError("terminaison attendue après la ligne zéro")
            return bytes(output)
        if count > _BYTES_PER_LINE or len(line) != 1 + 4 * ((count + 2) // 3):
            raise ValueError("longueur de ligne invalide")

        uu_line = line.translate(translation)
        chunk = binascii.a2b_uu(uu_line)
        if binascii.b2a_uu(chunk, backtick=True) != uu_line + b"\n":
            raise ValueError("bourrage de fin de ligne invalide")
        output.extend(chunk)
    raise ValueError("ligne zéro ou marqueur 'end' manquant")


def encode_uu(data: bytes, filename: str = "data") -> bytes:
    """Encode les données en UUencoding historique avec en-tête."""
    return _encode(data, filename, _UU_ALPHABET)


def decode_uu(data: bytes) -> bytes:
    """Valide et décode la première enveloppe UU après le préambule."""
    return _decode(data, _UU_ALPHABET)


def encode_xx(data: bytes, filename: str = "data") -> bytes:
    """Encode les données avec l'alphabet XX et une enveloppe begin/end."""
    return _encode(data, filename, _XX_ALPHABET)


def decode_xx(data: bytes) -> bytes:
    """Valide et décode la première enveloppe XX après le préambule."""
    return _decode(data, _XX_ALPHABET)
