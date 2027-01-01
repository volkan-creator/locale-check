import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from locale_check import compare, icu_parser, main, read

RICH = Path(__file__).parent / "examples" / "rich"
YAML = importlib.util.find_spec("yaml") is not None
ICU = importlib.util.find_spec("icu_messageformat_parser") is not None
TOML = sys.version_info >= (3, 11)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = main(list(map(str, args)))
    return status, out.getvalue(), err.getvalue()


def issues(left, right, **options):
    return [i["issue"] for i in compare({"k": left}, {"k": right}, **options)]


class Markup(unittest.TestCase):
    def test_opt_in(self):
        self.assertFalse(issues("<a href='/a'>A</a>", "<b>B</b>"))

    def test_order_and_void_tags(self):
        self.assertFalse(issues("<B>X</B><br><i>Y</i>", "<i>Z</i><br/><b>A</b>", html=True))

    def test_nesting_and_repetition(self):
        for other in ("<i><b>hi</b></i>", "<b><i>hi</i><i>x</i></b>"):
            self.assertEqual(issues("<b><i>hi</i></b>", other, html=True), ["html-tags"])

    def test_unbalanced(self):
        self.assertEqual(issues("<b>Hi</b>", "<b>Hi", html=True), ["html-unbalanced"])
        self.assertEqual(issues("<b>Hi</i>", "<b>Hi</b>", html=True), ["html-unbalanced"])

    def test_link_changes_without_printing_destinations(self):
        item, = compare({"x": '<a href="/a">A</a>'}, {"x": '<a href="/b">B</a>'}, links=True)
        self.assertEqual(item, {"path": "/x", "issue": "links"})
        self.assertEqual(issues("<img src='a'>", "<img src='b'>", links=True), ["links"])

    def test_link_order_and_entities(self):
        self.assertFalse(issues('See https://example.org. <a href="?x&amp;y">More</a>',
                                '<a href="?x&y">More</a> https://example.org!', links=True))
        self.assertEqual(issues("https://a https://a", "https://a", links=True), ["links"])

    def test_parentheses_around_bare_links(self):
        for url in ("https://example.org/help", "https://example.org/wiki/Example_(book)"):
            plain = f"{url} {url}"
            wrapped = f"({url}). (({url}!))"
            with self.subTest(url=url):
                self.assertFalse(issues(plain, wrapped, links=True))
                self.assertFalse(issues(wrapped, plain, links=True))
                self.assertEqual(issues(wrapped, url, links=True), ["links"])

    def test_parentheses_in_destinations(self):
        url = "https://example.org/wiki/Example_(book)"
        self.assertEqual(issues(url, url[:-1], links=True), ["links"])
        for tag in ('<a href="{}">Help</a>', '<img src="{}">'):
            self.assertEqual(issues(tag.format(url), tag.format(url + ")"), links=True), ["links"])

    def test_image_alt_missing_or_blank(self):
        image = '<img src="chart.png" alt="Sales chart">'
        for attr in ('', 'alt', 'alt=""', 'alt=" &nbsp; "'):
            other = f'<img src="chart.png" {attr}>'
            self.assertFalse(issues(image, other, html=True, links=True))
            self.assertEqual(issues(image, other, image_alt=True), ["image-alt"])
        self.assertFalse(issues(image, '<img src="other.png">', image_alt=True))

    def test_image_alt_counts_by_source(self):
        chart = '<img src="a" alt="Sales">'
        translated = '<img alt="Ventes" src="a"/>'
        line = '<img src="b" alt="">'
        original = chart + line + chart
        self.assertFalse(issues(original, line + translated * 2, image_alt=True))
        moved = '<img src="b" alt="Ligne">' + translated + '<img src="a">'
        self.assertEqual(issues(original, moved, image_alt=True), ["image-alt"])
        self.assertFalse(issues(original, translated, image_alt=True))
        self.assertEqual(issues(original, '<img src="a">', image_alt=True), ["image-alt"])

    def test_image_alt_reports_only_the_key(self):
        with tempfile.TemporaryDirectory() as d:
            left, right = Path(d)/"a.json", Path(d)/"b.json"
            image = "<img src='chart.png' alt='Sales'>"
            for path, text in ((left, image), (right, "<img src='chart.png'>")):
                path.write_text(json.dumps({"cart": {"summary": text}}), encoding="utf8")
            code, raw, err = run(left, right, "--image-alt", "--json")
            self.assertEqual((code, err), (1, ""))
            self.assertEqual(json.loads(raw), [{"path": "/cart/summary", "issue": "image-alt"}])
            self.assertEqual(run(left, right, "--image-alt"),
                             (1, 'image-alt "/cart/summary"\n1 finding(s)\nimage-alt=1\n', ""))

    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            left, right = Path(d)/"a.json", Path(d)/"b.json"
            left.write_text('{"a":"<b>A</b>","b":"https://a"}', encoding="utf8")
            right.write_text('{"a":"A","b":"https://b","c":"C"}', encoding="utf8")
            code, raw, _ = run(left, right, "--html", "--links", "--under", "/a", "--json")
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(raw), [{"path": "/a", "issue": "html-tags"}])
            self.assertEqual(run(left, right, "--allow-extra")[0], 0)


class Catalogs(unittest.TestCase):
    @unittest.skipUnless(YAML, "install yaml extra")
    def test_yaml_rejects_non_strings_aliases_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"a.yml"
            for text in ("", "a: [", "a: 1", "a: null", "a: yes", "a: [x]", "1: x",
                         "a: x\na: y", "a:\n  b: x\n  b: y", "a: &a [*a]",
                         "a: &a hello\nb: *a", "a: !unknown text", "a: x\n---\nb: y"):
                path.write_text(text, encoding="utf8")
                with self.assertRaises(ValueError, msg=text):
                    read(path)
            path.write_text("a:\n  b: 'yes'", encoding="utf-8-sig")
            self.assertEqual(read(path), {"a": {"b": "yes"}})

    @unittest.skipUnless(YAML, "install yaml extra")
    def test_yaml_error_reports_one_based_line_and_column(self):
        import yaml
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"a.yml"
            path.write_text("greeting: secret-catalog-text\ntitle: {broken: ]\n",
                            encoding="utf8")
            code, out, err = run(path, path)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("invalid YAML at line 2, column 17", err)
            self.assertNotIn("secret-catalog-text", err)
            with patch("yaml.compose", side_effect=yaml.YAMLError("secret-catalog-text")):
                code, out, err = run(path, path)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("invalid YAML", err)
            self.assertNotIn("line", err)
            self.assertNotIn("secret-catalog-text", err)

    @unittest.skipUnless(TOML, "requires Python 3.11")
    def test_toml(self):
        self.assertIn("cart", read(RICH/"corrected.toml")["checkout"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"a.toml"
            for text in ("a = 1", "a = 'x'\na = 'y'", "a = ['x']"):
                path.write_text(text, encoding="utf8")
                self.assertEqual(run(path, path)[0], 2)

    def test_missing_extras(self):
        with patch.dict(sys.modules, {"yaml": None, "icu_messageformat_parser": None, "tomllib": None}):
            for name, option, expected in [("source.yaml", [], "yaml extra"),
                                           ("broken.json", ["--icu"], "icu extra"),
                                           ("corrected.toml", [], "3.11")]:
                code, out, err = run(RICH/name, RICH/name, *option)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(expected, err)

    @unittest.skipUnless(YAML and ICU and TOML, "install all extras")
    def test_rich_example(self):
        flags = ("--icu", "--html", "--links", "--json")
        code, raw, err = run(RICH/"source.yaml", RICH/"broken.json", *flags)
        self.assertEqual((code, err), (1, ""))
        self.assertEqual([i["issue"] for i in json.loads(raw)], ["icu-syntax", "html-tags", "links"])
        self.assertEqual(run(RICH/"source.yaml", RICH/"corrected.toml", *flags), (0, "[]\n", ""))


@unittest.skipUnless(ICU, "install icu extra")
class MessageFormat(unittest.TestCase):
    def test_valid_reordering_and_apostrophe(self):
        self.assertFalse(issues("'{skip}' {x} {n, number}", "{n, number} {x}", icu=icu_parser()))

    def test_new_plural_category(self):
        self.assertFalse(issues("{n, plural, one {Item} other {# items}}",
                                "{n, plural, few {# pieces} other {# products}}", icu=icu_parser()))

    def test_nested_mismatch(self):
        source = "{n, plural, one {{who}} other {# items}}"
        for target in [source.replace("who", "what"), source.replace("#", "x"),
                       source.replace("plural", "selectordinal"), source.replace("one", "=1"),
                       source.replace("one", "offset:1 one")]:
            self.assertEqual(issues(source, target, icu=icu_parser()), ["icu-arguments"], target)

    def test_select_and_types(self):
        for left, right in [("{x, select, a {A} other {B}}", "{x, select, b {A} other {B}}"),
                            ("{n, number}", "{n}"), ("{x}{x}", "{x}"), ("{x}", "{y}")]:
            self.assertEqual(issues(left, right, icu=icu_parser()), ["icu-arguments"])

    def test_bad_syntax(self):
        for message in ("{n,plural,one {one}}", "{n,plural,bad {hi} other {#}}", "{"):
            item, = compare({"k": "ok"}, {"k": message}, icu=icu_parser())
            self.assertEqual(item, {"path": "/k", "issue": "icu-syntax", "side": "target"})
