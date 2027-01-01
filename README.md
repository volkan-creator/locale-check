# Locale Check

[![Tests](https://github.com/volkan-creator/locale-check/actions/workflows/tests.yml/badge.svg)](https://github.com/volkan-creator/locale-check/actions/workflows/tests.yml)

Check translated messages before they reach users. Run the same checks on
human or machine translations. Locale Check reports structural mistakes.
A speaker of the language still needs to review meaning and tone.

**[Play Locale Lab](lab/README.md)** · Can you spot a missing amount on a
Turkish payment button? Try two puzzles on GitHub or add a case in your
language. Each puzzle becomes a regression test.

| Catalog or check | Requirements |
| --- | --- |
| JSON, simple placeholders, HTML and links | Python 3.10+, standard library |
| TOML | Python 3.11+, standard library |
| YAML | Python 3.10+ with the `yaml` extra |
| ICU MessageFormat | Python 3.12+ with the `icu` extra on supported platforms |

All comparisons run offline. No translation text is uploaded and URLs are
never fetched. Install optional parsers once before disconnecting.

## Quick start

**On main since v0.3.1** — To try standard input, `--image-alt`, type details
or full duplicate-key paths, use `python locale_check.py` from a checkout of
`main`. These changes are pending release.

Download the [Locale Check wheel](https://github.com/volkan-creator/locale-check/releases/download/v0.3.1/locale_check-0.3.1-py3-none-any.whl).
In a fresh virtual environment, run these commands from the download directory.
Replace the example paths with your reference and translated files.

    python -m pip install ./locale_check-0.3.1-py3-none-any.whl
    locale-check locales/en.json locales/fr.json --html --links

For YAML and ICU together on Python 3.12+, use
`python -m pip install "./locale_check-0.3.1-py3-none-any.whl[all]"`.
The [previous PyPI release](https://pypi.org/project/volkan-locale-check/0.3.0/)
uses the same command and module. Install only one distribution per environment.

For pull requests, find the action on
[GitHub Marketplace](https://github.com/marketplace/actions/locale-check-for-translations)
or [copy the workflow below](#check-translations-in-pull-requests).

## Try it

[Explore a broken checkout menu](https://github.com/volkan-creator/locale-check/blob/main/examples/first-check.ipynb) with saved
results on GitHub, or [run the example in Colab](https://colab.research.google.com/github/volkan-creator/locale-check/blob/main/examples/first-check.ipynb).
Use the local command below for private catalogs.

Download and extract the [source archive](https://github.com/volkan-creator/locale-check/releases/latest).
From that directory, run the intentionally broken sample.

    python locale_check.py examples/en.json examples/broken.json

The cart label lost the item count, and the payment button is blank.

    placeholders "/cart/label" missing=['{0}'] unexpected=[]
    blank "/cart/pay"
    2 finding(s)
    blank=1 placeholders=1

When there are findings, the line after the total lists counts in alphabetical
order by issue name. Only findings that pass the filters count. A clean report
still prints just `0 finding(s)`. The `--json` output contains only the findings.

For a spreadsheet review, use `--csv` instead of `--json`:

    python locale_check.py examples/review/source.json examples/review/target.json --csv > review.csv

The sheet has one row per finding and four columns: `path`, `issue`, `missing`
and `unexpected`. The last two contain space-separated placeholders, including
repeats, or empty cells for other findings. Paths retain Unicode and newlines.
Formula-like cells get a leading apostrophe for spreadsheet import. A clean
comparison writes just the header and exits 0; findings still exit 1, and
input or option errors exit 2.

Text reports show readable paths such as "/checkout/pay💳" when the output
encoding supports them. Control characters stay escaped so each finding fits
on one line. If a path cannot be encoded, the report uses ASCII escapes for
that path. The JSON report preserves the original key in either case.

Compare the corrected catalog. The result is an empty JSON array.

    python locale_check.py examples/en.json examples/corrected.json --json

To check a translation without saving it first, use `-` as the target.
Standard input accepts UTF-8 JSON with or without a byte-order mark.
The reference is always a file. Use `./-` for a target file named `-`.

    cat examples/corrected.json | python locale_check.py examples/en.json - --json

## Install from source

In a virtual environment, run the following command from the source directory.

    python -m pip install .
    locale-check examples/en.json examples/corrected.json

Alternatively, install the wheel from the [release page](https://github.com/volkan-creator/locale-check/releases/latest)
with pip. The standalone Python file works without installation.

## Review a translated checkout

Install both optional parsers from the extracted source with Python 3.12+
on a platform supported by [the ICU parser](https://pypi.org/project/icu-messageformat-parser/).
For just one parser, use `.[yaml]` or `.[icu]`.

    python -m pip install ".[all]"
    locale-check examples/rich/source.yaml examples/rich/broken.json --icu --html --links

Expected output (exit 1)

    icu-syntax "/checkout/cart" (target)
    html-tags "/checkout/help"
    links "/checkout/help"
    3 finding(s)
    html-tags=1 icu-syntax=1 links=1

The translation lost its fallback plural, changed emphasis and redirected
the help link. Check the corrected TOML version to see a clean report.

    locale-check examples/rich/source.yaml examples/rich/corrected.toml --icu --html --links --json

### Choosing checks

- `--html` checks explicit tag balance and counts tags by ancestor path.
  Siblings can move. Use well-formed fragments with explicit closing tags.
  Optional end tags may produce warnings. This is a comparison, not an HTML sanitizer.
- `--links` compares the inventory of decoded `href` and `src` values by tag
  and simple HTTP(S) URLs in visible text. It ignores order and trims common
  trailing punctuation and unmatched closing parentheses on bare URLs.
  For example, `(https://example.org/wiki/Example_(book))` keeps the `(book)`
  in the path. Review intentionally localized URLs.
  It does not test reachability or associate URLs with their link labels.
- `--image-alt` flags missing or blank alt text when a reference image has a
  description. Images can move and descriptions can be translated. For repeated
  images, the check counts nonblank descriptions per `src` within each message
  and allows for removed copies. Decorative images may keep empty alt text.
  Reports show only the message key and `image-alt`. Use `--links` for changed sources.
- `--icu` replaces the simple placeholder matcher with the FormatJS parser.
  Checks include syntax, required `other`, variable names, argument types,
  select labels, offsets, explicit numeric cases and occurrences of `#`.
  Plural categories may vary. A new category is compared against the reference
  fallback. Language-specific plural rules and formatting styles are not checked.
  Use separate runs for ICU and double-brace template catalogs.
- `--python-format` replaces the simple placeholder matcher with Python's
  `string.Formatter.parse` without evaluating input (standard library only).
  It treats `{{` and `}}` as literal braces, parses format specifications such
  as `{cost:.2f}`, tracks nested references such as `{cost:{width}.2f}`, and
  allows reordering fields (including explicit indices for auto-numbered `{}`).
  Malformed format strings are reported as `python-format-syntax` with `side`,
  and mismatched fields are reported as `placeholders`. Mutually exclusive with
  `--icu`.
- These checks apply to matched, nonblank translations. An empty translation
  of nonempty text produces one `blank` finding. A syntax or tag balance finding
  includes a `side` field in JSON. Reports omit link destinations.

## Check translations in pull requests

Save this workflow in .github/workflows/translations.yml in your project.
Replace the two file paths with your own. The action reads the catalogs
on the runner. It requires Bash and Python 3.10 or newer.

```yaml
name: Translations
on: [pull_request]
permissions:
  contents: read
jobs:
  translations:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - uses: volkan-creator/locale-check@v0.3.0
        with:
          source: locales/en.json
          target: locales/target.json
```

The action accepts `html`, `links`, `icu` and `allow-extra` as optional
`'true'` or `'false'` inputs (all default to false). For YAML or ICU,
install the needed parsers on the runner after setup-python and before the
action. The action uses isolated Python, so use the setup-python interpreter
rather than a user-site install.

    - run: python -m pip install "PyYAML>=6.0.2,<7" "icu-messageformat-parser==0.2.0"

To check a single section, add `under: /cart` below `target` with the same
indentation. The command line also accepts multiple sections.

    locale-check source.json target.json --under /cart --under /checkout --json

Use JSON Pointer paths. Write `~1` for a literal slash and `~0` for a tilde.
A pointer that is invalid or absent from the source exits 2. A missing
or mistyped parent in the translation is reported once, even when two
selected keys share that parent.

Use `--allow-extra` when a regional translation adds its own keys. It skips
target-only keys at any depth in both terminal and JSON output. Missing source
keys and other translation problems still fail the check.

    locale-check source.json target.json --allow-extra --json

## Interpret results

| Exit code | Meaning |
| --- | --- |
| 0 | No differences detected by these checks |
| 1 | Review the reported keys |
| 2 | Invalid input, file error or invalid command |

Use UTF-8 mappings with string keys and string leaves. Nested mappings are supported.
The file extension selects YAML (`.yaml` or `.yml`) or TOML (`.toml`).
Other paths are read as JSON. YAML accepts one document without aliases,
merge keys or custom tags. Quote strings such as `"yes"`, dates and numbers
in YAML to prevent implicit typing.
Duplicate keys, arrays and non-string leaves are rejected. Missing or extra
subtrees are reported once at their root. For duplicate JSON keys, the error
includes the full JSON Pointer. For example, `{"menu":{"title":"a","title":"b"}}`
reports `duplicate key '/menu/title'` and exits 2.

A `type` finding says which shape was expected and which was found, in both
text and JSON output. For example, `type "/checkout/menu" expected=object
actual=string` means the source has a nested object there and the translation
has a plain string; the reverse reads `expected=string actual=object`.

The checker compares occurrences of `{0}`, `{name}` and `{{user.name}}`
regardless of order. It treats simple brace tokens as variables even when
used literally. The default matcher does not parse ICU plurals, escaping rules, printf or HTML.
Locale-specific keys and repeated variables can be intentional. Review
findings with a speaker of the language.

## Contribute

[Try five translation errors in one example](https://github.com/volkan-creator/locale-check/blob/main/CONTRIBUTING.md) · [Ask a question](https://github.com/volkan-creator/locale-check/discussions/12)

[Report a false positive](https://github.com/volkan-creator/locale-check/issues/new?template=translation-check.yml)
with an invented example, or [choose a starter issue](https://github.com/volkan-creator/locale-check/issues?q=is%3Aopen+label%3A%22good+first+issue%22).
The [contributor guide](https://github.com/volkan-creator/locale-check/blob/main/CONTRIBUTING.md) explains how to reproduce a bug
and run the tests. MIT licensed.
