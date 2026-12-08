# EnDec

EnDec est un outil en ligne de commande et un projet pédagogique pour
l'encodage et le décodage de données. Il accepte du texte, des fichiers
et des flux binaires. Il requiert Python 3.11 ou supérieur et utilise la
bibliothèque standard à l'exécution. EnDec est distribué sous licence MIT.

## Installation

Depuis la racine du projet, dans un environnement virtuel Python actif ou
avec `pipx` déjà installé, exécutez l'une des deux commandes suivantes.

```console
python -m pip install .
pipx install .
```

Avec Git installé, `pipx install "git+https://github.com/BayJac/Endec.git"`
installe EnDec depuis le dépôt.

`pyproject.toml` déclare le point d'entrée de la commande `endec`. Setuptools
intervient lors de la construction du paquet. Une fois le paquet installé,
`python -m endec` appelle la même fonction que `endec`.

## Utilisation

```console
endec --help
endec --version
endec --list
endec encode --help
endec decode --help
```

`--help` décrit les sept formats et présente des exemples. L'aide de chaque
sous-commande détaille les sources et destinations acceptées. `--list`
affiche uniquement les identifiants des formats, un par ligne.

Les exemples suivants encodent un argument texte, décodent un argument
Base64 et affichent les codes décimaux d'un mot.

```console
endec encode base64 "Hello World"
endec decode base64 "SGVsbG8gV29ybGQ="
endec encode ascii "ZETA"
```

Les trois premières commandes produisent respectivement
`SGVsbG8gV29ybGQ=`, `Hello World` et `90 69 84 65`. L'encodage convertit le
texte en UTF-8. Le décodage attend une notation ASCII et rend les octets
d'origine. EnDec écrit les octets du résultat sur stdout. Les formats
structurés comme UUencoding ajoutent les sauts de ligne de leur enveloppe.

Les options `-i` et `-o` ouvrent les fichiers en mode binaire. Le texte
positionnel et `-i` sont exclusifs. `-i -` sélectionne stdin et `-o -`
sélectionne stdout. Ces flux servent aussi de valeurs par défaut lorsque la
source ou la destination sont omises.

```console
endec encode uu -i input.txt -o output.uu
endec decode binhex -i input.hqx -o output.txt
endec encode xx -i input.bin | endec decode xx -o copy.bin
```

Sous Windows, `-i` et `-o` donnent un accès binaire direct aux fichiers,
indépendamment des conversions de texte que peut effectuer le shell.

La destination est choisie par `-o`. Les noms et les modes stockés dans les
en-têtes sont des métadonnées. Le décodage écrit sur stdout si la destination
est omise, même si l'en-tête contient un nom de fichier ou un chemin.

Par défaut, EnDec refuse une destination existante. `--force` ou `-f`
autorise le remplacement. La conversion est validée avant l'écriture. EnDec
prépare le résultat dans le dossier de destination avant de le publier. Sur
les systèmes POSIX sans liens durs, une création exclusive assure le refus
d'écrasement. Les entrées et les résultats sont traités en mémoire.

| Code | Signification |
| --- | --- |
| `0` | Conversion réussie ou information affichée sur stdout. |
| `1` | Données invalides ou erreur d'entrée/sortie, diagnostic sur stderr. |
| `2` | Commande invalide, diagnostic `argparse` sur stderr. |

## Fonctionnement des codecs

- **ASCII décimal** représente chaque octet par sa valeur de `0` à `127`.
  Par exemple, `Z` vaut `90`. Le décodeur accepte les blancs ASCII comme
  séparateurs et exige des chiffres `0` à `9` pour chaque valeur.
- **Base64** transforme des blocs de trois octets en quatre caractères de
  six bits. Un bloc final incomplet utilise `=` en fin de groupe. EnDec
  exige l'alphabet standard et vérifie que le padding et les bits inutilisés
  correspondent à l'encodage canonique. Le décodeur attend une chaîne
  compacte. [RFC 4648, section 4](https://www.rfc-editor.org/rfc/rfc4648#section-4)
- **Base85** interprète quatre octets comme un entier et le représente avec
  cinq chiffres en base 85. EnDec utilise l'alphabet de la RFC 1924 avec le
  regroupement de `base64.b85encode` et des groupes finaux raccourcis. Le
  décodeur exige la forme canonique produite par cet encodeur.
  [Documentation Python de `base64`](https://docs.python.org/3/library/base64.html)
- **Ascii85** utilise aussi des blocs de quatre octets, avec un alphabet
  allant de `!` à `u` et le raccourci `z` pour quatre octets nuls. EnDec
  encode en forme brute. Le décodeur accepte les blancs ASCII, l'enveloppe
  Adobe `<~…~>` et la forme terminée par `~>` utilisée dans PDF.
  [Documentation Python de `base64`](https://docs.python.org/3/library/base64.html)
- **UUencoding et XXencoding** découpent les données en lignes de 45 octets
  au maximum. Chaque ligne déclare la longueur d'origine, puis code les
  groupes de trois octets en quatre symboles. XXencoding utilise un
  alphabet différent avec la même mise en ligne. EnDec valide les en-têtes
  `begin`, les tailles, les bits de bourrage et la ligne zéro suivie de
  `end`. UU accepte les espaces et les accents graves comme symbole zéro.
  [Algorithme historique UU dans POSIX](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/uuencode.html)
- **BinHex 4.0** assemble le nom MacRoman, les informations Finder et les
  tailles des forks avec trois CRC-16, un pour l'en-tête et un pour chaque
  fork. La compression RLE marque les répétitions avec `0x90` et échappe
  chaque octet littéral `0x90`. L'alphabet HQX code ensuite les groupes de
  six bits. EnDec écrit l'enveloppe RFC à largeur maximale de 64 caractères
  et accepte aussi le préambule utilisé par `macutils`.
  [RFC 1741, annexe A](https://www.rfc-editor.org/rfc/rfc1741#appendix-A)

### Métadonnées et forks Macintosh

À l'encodage, UU, XX et BinHex utilisent le nom de base du fichier, ou `data`
pour un argument ou stdin. UU et XX émettent un nom ASCII imprimable avec
le mode `644`. Pour BinHex, la CLI transcrit le nom en MacRoman et le limite
à 63 octets. L'API `encode_binhex` peut recevoir un `BinHexMetadata` avec les
codes Finder de type et de créateur et les drapeaux Finder.

EnDec encode un data fork et un resource fork vide. Au décodage, un resource
fork présent est lu pour vérifier son CRC, puis écarté. La sortie contient
le data fork seul. `read_binhex` donne accès aux métadonnées vérifiées et à
la longueur du resource fork. La reconstruction des ressources Macintosh,
des attributs Finder ou d'un fichier AppleDouble n'est pas prise en charge.

## Organisation du code

- `src/endec/cli.py` utilise `argparse` pour déclarer les sous-commandes et
  vérifier les arguments. Les deux opérations partagent la même syntaxe.
- `src/endec/formats.py` associe les noms connus à leurs fonctions
  d'encodage et de décodage. `--list` et le parseur utilisent ce catalogue.
- `src/endec/codecs.py` implémente l'ASCII décimal et les contrôles de
  décodage. Les codecs prennent et renvoient des `bytes`, ce qui permet de
  les tester indépendamment du terminal et des arguments.
- `src/endec/uu_xx.py` partage le découpage des lignes UU et XX. Il réutilise
  `binascii` pour les quanta UU et traduit l'alphabet pour XX.
- `src/endec/binhex.py` sépare l'enveloppe HQX, la compression RLE et la
  lecture du conteneur. `binascii.crc_hqx` calcule les CRC.
- `src/endec/fileio.py` écrit la sortie sans remplacement implicite.
- `src/endec/__init__.py` fournit la version commune au paquet et à la CLI.
  `src/endec/__main__.py` délègue à `main()` et transmet son code de retour
  au système.

## Tests

Après l'installation avec `pip` dans l'environnement de développement, lancez
la suite `unittest` depuis la racine du projet.

```console
python -m unittest discover -s tests -v
```

Les tests vérifient les vecteurs Base64 de la RFC 4648 et des enveloppes
produites indépendamment par `uuenview` et `macutils`. Ils couvrent les CRC
corrompus, les octets binaires dans un pipe, la protection des destinations
et l'ignorance des chemins encodés. Le workflow GitHub Actions définit une
matrice Linux, macOS et Windows avec Python 3.11 et 3.14.
