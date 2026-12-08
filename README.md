# EnDec

EnDec est un projet pédagogique de CLI Python pour l'encodage et le décodage
de données. La version `0.2.0` prend en charge les arguments littéraux pour
ASCII décimal, Base64, Base85 et Ascii85. Elle requiert Python 3.11 ou
supérieur et utilise la bibliothèque standard à l'exécution.

## Installation locale

Depuis la racine du projet, dans un environnement virtuel Python actif ou
avec `pipx` déjà installé, exécutez l'une des deux commandes suivantes.

```console
python -m pip install .
pipx install .
```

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

`--list` affiche les sept identifiants du projet, un par ligne. Voici des
conversions disponibles avec un argument littéral.

```console
endec encode base64 "Hello World"
endec decode base64 "SGVsbG8gV29ybGQ="
endec encode ascii "ZETA"
endec encode base85 "abcd"
endec decode ascii85 "<~@:E_W~>"
```

Les trois premières commandes produisent respectivement
`SGVsbG8gV29ybGQ=`, `Hello World` et `90 69 84 65`. L'encodage convertit le
texte en UTF-8. Le décodage attend une notation ASCII et rend les octets
d'origine. Le résultat est écrit sur stdout, sans ajout de saut de ligne.
`-o -` sélectionne explicitement stdout.

UUencoding, XXencoding et BinHex sont prévus à la phase 3. Les commandes
avec un chemin d'entrée ou de sortie et celles qui lisent stdin sont prévues
à la phase 4. Le texte positionnel et `-i` désignent deux sources exclusives.
`-i -` désignera stdin. `-f` ou `--force` exprimera l'autorisation de
remplacer un fichier de sortie.

| Code | Signification |
| --- | --- |
| `0` | Conversion réussie ou information affichée sur stdout. |
| `1` | Données invalides ou conversion indisponible, diagnostic sur stderr. |
| `2` | Commande invalide, diagnostic `argparse` sur stderr. |

## Fonctionnement des codecs

- **ASCII décimal** représente chaque octet par sa valeur de `0` à `127`.
  Par exemple, `Z` vaut `90`. Le décodeur accepte les blancs ASCII comme
  séparateurs et exige des chiffres `0` à `9` pour chaque valeur.
- **Base64** transforme des blocs de trois octets en quatre caractères de
  six bits. Un bloc final incomplet utilise `=` en fin de groupe. EnDec
  exige l'alphabet standard et vérifie que le padding et les bits inutilisés
  correspondent à l'encodage canonique. [RFC 4648, section 4](https://www.rfc-editor.org/rfc/rfc4648#section-4)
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

## Organisation du code

- `src/endec/cli.py` utilise `argparse` pour déclarer les sous-commandes et
  vérifier les arguments. Les deux opérations partagent la même syntaxe.
- `src/endec/formats.py` associe les noms connus à leurs fonctions
  d'encodage et de décodage. `--list` et le parseur utilisent ce catalogue.
- `src/endec/codecs.py` implémente l'ASCII décimal et les contrôles de
  décodage. Les codecs prennent et renvoient des `bytes`, ce qui permet de
  les tester indépendamment du terminal et des arguments.
- `src/endec/__init__.py` fournit la version commune au paquet et à la CLI.
  `src/endec/__main__.py` délègue à `main()` et transmet son code de retour
  au système.

## Tests

Après l'installation avec `pip` dans l'environnement de développement, lancez
la suite `unittest` depuis la racine du projet.

```console
python -m unittest discover -s tests -v
```

Les tests vérifient les vecteurs Base64 de la RFC 4648, les valeurs de
référence des autres formats, les allers-retours binaires et le rejet des
entrées invalides. Ils vérifient aussi les codes de retour et les octets de
sortie de la CLI, ainsi que l'absence de création ou de modification d'un
fichier pendant cette phase.
