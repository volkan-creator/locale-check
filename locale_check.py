"""Check JSON, YAML and TOML translations offline."""
import _string
import argparse
from collections import Counter
import csv
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import string
import sys

TOKEN = re.compile(r"(?<!\{)(?:\{\{\s*([\w.-]+)\s*\}\}|\{([\w.-]+)\})(?!\})")


def tokens(value):
    return Counter("{{" + double + "}}" if double else "{" + single + "}"
                   for double, single in TOKEN.findall(value))


def python_format_tokens(value):
    """Extract Python str.format fields without evaluating input."""
    formatter = string.Formatter()
    found = Counter()

    def walk(text, depth, auto_index):
        if depth < 0:
            raise ValueError("max format recursion exceeded")
        for _, field_name, format_spec, conversion in formatter.parse(text):
            if field_name is None:
                continue
            if conversion not in (None, "s", "r", "a"):
                raise ValueError("unknown conversion specifier")
            first, rest = _string.formatter_field_name_split(field_name)
            for _ in rest:
                pass
            if first == "":
                if auto_index is False:
                    raise ValueError("cannot mix manual and automatic field numbering")
                field_name = f"{auto_index}{field_name}"
                auto_index += 1
            elif isinstance(first, int):
                if auto_index:
                    raise ValueError("cannot mix automatic and manual field numbering")
                auto_index = False
            found["{" + field_name + "}"] += 1
            auto_index = walk(format_spec, depth - 1, auto_index)
        return auto_index

    walk(value, 2, 0)
    return found


def unique(pairs, pointer=None):
    result = {}
    for key, value in pairs:
        if key in result:
            location = key if pointer is None else child(pointer, key)
            raise ValueError(f"duplicate key {location!r}")
        result[key] = value
    return result


def yaml_catalog(text):
    try:
        import yaml
    except ImportError:
        raise ValueError("YAML requires the yaml extra (pip install '.[yaml]')") from None

    class CatalogLoader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise ValueError("YAML aliases are not supported")
            return super().compose_node(parent, index)

    def unpack(node):
        if isinstance(node, yaml.ScalarNode) and node.tag == "tag:yaml.org,2002:str":
            return node.value
        if isinstance(node, yaml.MappingNode) and node.tag == "tag:yaml.org,2002:map":
            fields = []
            for key, value in node.value:
                name = unpack(key)
                if not isinstance(name, str):
                    raise ValueError("expected a string key in YAML")
                fields.append((name, unpack(value)))
            return unique(fields)
        raise ValueError("expected YAML mappings and strings (quote numbers and booleans)")

    try:
        return unpack(yaml.compose(text, Loader=CatalogLoader))
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        location = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ValueError("invalid YAML" + location) from None


def read(path):
    if path is None:
        text = sys.stdin.buffer.read().decode("utf-8-sig")
        suffix = ".json"
    else:
        text = path.read_text(encoding="utf-8-sig")
        suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        data = yaml_catalog(text)
    elif suffix == ".toml":
        try:
            import tomllib
        except ImportError:
            raise ValueError("TOML requires Python 3.11 or newer") from None
        data = tomllib.loads(text)
    else:
        # Keep object pairs distinct from arrays until we know the parent path.
        data = json.loads(text, object_pairs_hook=tuple)

    def validate(obj, pointer):
        if isinstance(obj, tuple):
            obj = unique(obj, pointer)
        if not isinstance(obj, dict):
            raise ValueError(f"expected object at {pointer or 'root'}")
        for key, value in obj.items():
            if not isinstance(value, str):
                obj[key] = validate(value, child(pointer, key))
        return obj
    return validate(data, "")


def child(pointer, key):
    return pointer + "/" + key.replace("~", "~0").replace("/", "~1")


class Fragment(HTMLParser):
    """Compare explicit markup structure, without rendering or requesting URLs."""

    VOID = set("area base br col embed hr img input link meta param source track wbr".split())
    URL = re.compile(r"""https?://[^\s<>"']+""", re.I)

    def __init__(self):
        super().__init__()
        self.stack = []
        self.tags = Counter()
        self.links = Counter()
        self.described_images = Counter()
        self.malformed = False

    def handle_starttag(self, tag, attrs):
        self.tags[tuple(self.stack) + (tag,)] += 1
        for key, value in attrs:
            if key in ("href", "src"):
                self.links[tag, key, value] += 1
        if tag == "img":
            image = dict(attrs)
            src = image.get("src")
            if src and src.strip() and (image.get("alt") or "").strip():
                self.described_images[src] += 1
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            self.malformed = True

    def handle_data(self, data):
        for link in self.URL.findall(data):
            # Only trim a suffix. A balanced ')' belongs to the URL.
            depth = end = 0
            for index, char in enumerate(link, 1):
                if char == "(":
                    depth += 1
                elif char == ")":
                    if not depth:
                        continue
                    depth -= 1
                if char not in ".,!?;:":
                    end = index
            self.links["text", link[:end]] += 1

    @classmethod
    def parse(cls, text):
        fragment = cls()
        fragment.feed(text)
        fragment.close()
        fragment.malformed |= bool(fragment.stack)
        return fragment


def icu_parser():
    try:
        from icu_messageformat_parser import parse
    except ImportError:
        raise ValueError("ICU requires Python 3.12+ and the icu extra (pip install '.[icu]')") from None
    return parse


def icu_signature(nodes):
    """Track arguments per branch, allowing language-specific plural categories."""
    parts = []
    for node in nodes:
        kind = node["type"]
        if kind == 0:
            continue
        if kind == 7:
            parts.append((kind,))
            continue
        if kind not in (5, 6):
            parts.append((kind, node["value"]))
            continue
        choices = {}
        for label, branch in node["options"].items():
            if kind == 6 and not label.startswith("=") and label not in (
                    "zero", "one", "two", "few", "many", "other"):
                raise ValueError("unknown plural category")
            choices[label] = icu_signature(branch["value"])
        if "other" not in choices:
            raise ValueError("missing other clause")
        parts.append((kind, node["value"], node.get("pluralType"), node.get("offset"), choices))
    return parts


def icu_match(left, right):
    def equivalent(a, b):
        if a[0] not in (5, 6):
            return a == b
        if a[:-1] != b[:-1]:
            return False
        before, after = a[-1], b[-1]
        for key in before.keys() ^ after.keys():
            if a[0] == 5 or key.startswith("="):
                return False
        return all(icu_match(before.get(key, before["other"]), branch)
                   for key, branch in after.items())

    remaining = list(right)
    for item in left:
        for index, other in enumerate(remaining):
            if equivalent(item, other):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def review(before, after, path, *, html, links, icu, image_alt=False, python_format=False):
    if icu and python_format:
        raise ValueError("cannot combine --icu and --python-format")
    if icu:
        signatures = []
        for side, message in (("source", before), ("target", after)):
            try:
                tree = icu(message, ignore_tag=True, requires_other_clause=True)
                signatures.append(icu_signature(tree))
            except ValueError:
                yield dict(path=path, issue="icu-syntax", side=side)
        if len(signatures) == 2 and not icu_match(*signatures):
            yield dict(path=path, issue="icu-arguments")
    elif python_format:
        parsed = []
        for side, message in (("source", before), ("target", after)):
            try:
                parsed.append(python_format_tokens(message))
            except ValueError:
                yield dict(path=path, issue="python-format-syntax", side=side)
        if len(parsed) == 2 and parsed[0] != parsed[1]:
            old, new = parsed
            yield dict(path=path, issue="placeholders",
                       missing=sorted((old - new).elements()),
                       unexpected=sorted((new - old).elements()))
    else:
        old, new = tokens(before), tokens(after)
        if old != new:
            yield dict(path=path, issue="placeholders",
                       missing=sorted((old-new).elements()),
                       unexpected=sorted((new-old).elements()))
    if html or links or image_alt:
        left, right = Fragment.parse(before), Fragment.parse(after)
        if html:
            for side, fragment in (("source", left), ("target", right)):
                if fragment.malformed:
                    yield dict(path=path, issue="html-unbalanced", side=side)
            if left.tags != right.tags:
                yield dict(path=path, issue="html-tags")
        if links and left.links != right.links:
            yield dict(path=path, issue="links")
        if image_alt:
            for src, count in left.described_images.items():
                # A removed copy might have been one of the described images.
                key = ("img", "src", src)
                removed = max(0, left.links[key] - right.links[key])
                if count - removed > right.described_images[src]:
                    yield dict(path=path, issue="image-alt")
                    break


def compare(source, target, pointer="", *, html=False, links=False, icu=None, image_alt=False,
            python_format=False):
    if icu and python_format:
        raise ValueError("cannot combine --icu and --python-format")
    for key in sorted(source.keys() | target.keys()):
        path = child(pointer, key)
        if key not in source:
            yield dict(path=path, issue="extra")
        elif key not in target:
            yield dict(path=path, issue="missing")
        elif type(source[key]) is not type(target[key]):
            yield dict(path=path, issue="type",
                       expected="object" if isinstance(source[key], dict) else "string",
                       actual="object" if isinstance(target[key], dict) else "string")
        elif isinstance(source[key], dict):
            yield from compare(source[key], target[key], path, html=html, links=links,
                               icu=icu, image_alt=image_alt, python_format=python_format)
        elif source[key].strip() and not target[key].strip():
            yield dict(path=path, issue="blank")
        else:
            yield from review(source[key], target[key], path, html=html, links=links,
                              icu=icu, image_alt=image_alt, python_format=python_format)


def validate_pointers(source, pointers):
    for pointer in pointers:
        if pointer and not pointer.startswith("/"):
            raise ValueError(f"invalid JSON Pointer {pointer!r}")
        node = source
        for raw in pointer.split("/")[1:] if pointer else []:
            if re.search(r"~(?![01])", raw):
                raise ValueError(f"invalid JSON Pointer {pointer!r}")
            key = raw.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or key not in node:
                raise ValueError(f"JSON Pointer {pointer!r} not found in source")
            node = node[key]


def under(path, pointers):
    # A validated source path can be blocked by a missing or mistyped parent.
    return not pointers or any(
        not pointer or path == pointer or path.startswith(pointer + "/")
        or pointer.startswith(path + "/")
        for pointer in pointers)


def terminal_path(path):
    """Quote a pointer without hiding printable characters the stream supports."""
    quoted = json.dumps(path, ensure_ascii=False)
    # JSON already escapes C0 controls, but leaves e.g. U+0085 and U+2028 raw.
    if not quoted.isprintable():
        quoted = "".join(c if c.isprintable() else json.dumps(c)[1:-1] for c in quoted)
    encoding = getattr(sys.stdout, "encoding", None)
    if encoding:
        try:
            quoted.encode(encoding)
        except UnicodeEncodeError:
            return json.dumps(path)
    return quoted


def write_csv(findings):
    def cell(value):
        # CSV quoting protects delimiters but doesn't stop spreadsheet formulas.
        if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
            return "'" + value
        return value

    writer = csv.writer(sys.stdout, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow(("path", "issue", "missing", "unexpected"))
    for item in findings:
        row = (item["path"], item["issue"],
               " ".join(item.get("missing", [])), " ".join(item.get("unexpected", [])))
        writer.writerow(map(cell, row))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", help="translation file or - for UTF-8 JSON on standard input")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--csv", action="store_true", help="write a CSV review sheet to stdout")
    parser.add_argument("--allow-extra", action="store_true",
                        help="ignore keys found only in the target at any depth")
    parser.add_argument("--under", action="append", default=[], metavar="POINTER",
                        help="check this source JSON Pointer and report missing "
                             "or mistyped parents too (repeatable)")
    parser.add_argument("--html", action="store_true", help="compare tag nesting and balance")
    parser.add_argument("--links", action="store_true", help="compare href, src and HTTP(S) links")
    parser.add_argument("--image-alt", action="store_true",
                        help="flag missing or blank alt text on images with the same src")
    placeholders = parser.add_mutually_exclusive_group()
    placeholders.add_argument("--icu", action="store_true",
                              help="parse ICU instead of simple brace tokens")
    placeholders.add_argument("--python-format", action="store_true",
                              help="parse Python str.format fields instead of simple brace tokens")
    args = parser.parse_args(argv)
    # Check the raw argument before Path normalizes "./-" to "-".
    target = None if args.target == "-" else Path(args.target)
    catalogs = []
    for path in (args.source, target):
        try:
            catalogs.append(read(path))
        except (OSError, ValueError, RecursionError) as error:
            print(f"{path or '-'}: {error}", file=sys.stderr)
            return 2
    try:
        validate_pointers(catalogs[0], args.under)
    except ValueError as error:
        print(f"{args.source}: {error}", file=sys.stderr)
        return 2
    try:
        results = compare(*catalogs, html=args.html, links=args.links, image_alt=args.image_alt,
                          icu=icu_parser() if args.icu else None,
                          python_format=args.python_format)
        findings = [item for item in results if under(item["path"], args.under)
                    and not (args.allow_extra and item["issue"] == "extra")]
    except (ValueError, RecursionError) as error:
        print(str(error), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(findings, indent=2))
    elif args.csv:
        write_csv(findings)
    else:
        for item in findings:
            detail = f" ({item['side']})" if "side" in item else ""
            if item["issue"] == "placeholders":
                detail = f" missing={item['missing']} unexpected={item['unexpected']}"
            elif item["issue"] == "type":
                detail = f" expected={item['expected']} actual={item['actual']}"
            encoding = getattr(sys.stdout, "encoding", None)
            if encoding:
                detail = detail.encode(encoding, "backslashreplace").decode(encoding)
            print(item["issue"], terminal_path(item["path"]) + detail)
        print(f"{len(findings)} finding(s)")
        if findings:
            counts = Counter(item["issue"] for item in findings)
            print(" ".join(f"{name}={counts[name]}" for name in sorted(counts)))
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
