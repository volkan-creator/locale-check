import contextlib
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from locale_check import compare, main, read


class Tests(unittest.TestCase):
    def test_order_and_spaces(self):
        self.assertEqual(list(compare({"a": "{0} {{ user }}"}, {"a": "{{user}} {0}"})), [])

    def test_repeated_and_renamed(self):
        result, = compare({"a": "{0}{0}"}, {"a": "{0}{1}"})
        self.assertEqual(result["missing"], ["{0}"])
        self.assertEqual(result["unexpected"], ["{1}"])

    def test_brace_style(self):
        self.assertTrue(list(compare({"key": "{{name}}"}, {"key": "{name}"})))

    def test_structure(self):
        issues = compare({"a": {"~/": "hi"}, "b": {}, "c": "x"},
                         {"a": {"~/": " "}, "b": "x", "d": "y"})
        self.assertEqual([(i["path"], i["issue"]) for i in issues],
                         [("/a/~0~1", "blank"), ("/b", "type"),
                          ("/c", "missing"), ("/d", "extra")])

    def test_type_direction_both_ways(self):
        # Object expected, string given: one finding for the whole subtree.
        self.assertEqual(
            list(compare({"menu": {"save": "Save", "open": "Open"}},
                         {"menu": "Menu"})),
            [{"path": "/menu", "issue": "type",
              "expected": "object", "actual": "string"}])
        # String expected, object given.
        self.assertEqual(
            list(compare({"account": "My account"},
                         {"account": {"profile": "Profile"}})),
            [{"path": "/account", "issue": "type",
              "expected": "string", "actual": "object"}])

    def test_type_direction_in_text_and_json(self):
        folder = Path(__file__).parent / "examples" / "review"
        args = [str(folder / "source.json"), str(folder / "target.json")]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(args), 1)
        self.assertIn('type "/account" expected=string actual=object',
                      output.getvalue())
        self.assertIn('type "/checkout/menu" expected=object actual=string',
                      output.getvalue())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([*args, "--json"]), 1)
        types = {item["path"]: (item["expected"], item["actual"])
                 for item in json.loads(output.getvalue())
                 if item["issue"] == "type"}
        self.assertEqual(types, {"/account": ("string", "object"),
                                 "/checkout/menu": ("object", "string")})

    def test_summary_counts_after_filtering(self):
        folder = Path(__file__).parent / "examples" / "review"
        args = [str(folder / "source.json"), str(folder / "target.json")]
        for flags, total, types in [([], 5, 2), (["--under", "/checkout"], 4, 1)]:
            with self.subTest(flags=flags):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(main([*args, *flags]), 1)
                self.assertEqual(output.getvalue().splitlines()[total:], [
                    f"{total} finding(s)",
                    f"blank=1 extra=1 placeholders=1 type={types}",
                ])

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([args[0], args[0]]), 0)
        self.assertEqual(output.getvalue(), "0 finding(s)\n")

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json"
            for raw in ('{"a":"x","a":"y"}', '[]', '{"a":null}', '{'):
                path.write_text(raw, encoding="utf8")
                with self.assertRaises(ValueError):
                    read(path)

    def test_duplicate_json_pointer(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.json"
            for raw, pointer in [
                ('{"menu":{"title":"a","title":"b"}}', "/menu/title"),
                ('{"a/b":{"~key":"a","~key":"b"}}', "/a~1b/~0key"),
                ('{"x":"a","x":"b"}', "/x"),
            ]:
                path.write_text(raw, encoding="utf8")
                err = io.StringIO()
                with self.subTest(raw=raw), contextlib.redirect_stderr(err):
                    self.assertEqual(main([str(path), str(path)]), 2)
                    self.assertIn(f"duplicate key {pointer!r}", err.getvalue())

            siblings = {"menu": {"title": "a"}, "footer": {"title": "b"}}
            path.write_text(json.dumps(siblings), encoding="utf8")
            self.assertEqual(read(path), siblings)

    def test_allow_extra(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "en.json"
            target = Path(folder) / "target.json"
            source.write_text('{"cart":{"title":"Cart"}}', encoding="utf8")

            def run(*args):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = main([str(source), str(target), "--json", *args])
                return code, json.loads(output.getvalue())

            target.write_text('{"cart":{"title":"Cart","new":"New"},"sale":"Sale"}',
                              encoding="utf8")
            code, findings = run()
            self.assertEqual(code, 1)
            self.assertEqual({item["path"] for item in findings}, {"/cart/new", "/sale"})
            self.assertEqual(run("--allow-extra"), (0, []))

            target.write_text('{"cart":{"new":"New"},"sale":"Sale"}', encoding="utf8")
            code, findings = run("--allow-extra", "--under", "/cart")
            self.assertEqual(code, 1)
            self.assertEqual(findings, [{"path": "/cart/title", "issue": "missing"}])

    def test_under(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "en.json"
            target = Path(folder) / "target.json"
            source.write_text(json.dumps({
                "cart": {"title": "Cart", "empty": "Empty"},
                "cartoon": "Toon", "a/b": {"~key": "Hi"}, "leaf": "Leaf"}),
                encoding="utf8")
            target.write_text(json.dumps({
                "cart": {"title": " ", "empty": " "}, "cartoon": " ",
                "a/b": {"~key": " "}, "leaf": " "}), encoding="utf8")

            def run(*args):
                output, error = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                    code = main([str(source), str(target), "--json", *args])
                return code, output.getvalue(), error.getvalue()

            code, output, _ = run("--under", "/cart")
            self.assertEqual(code, 1)
            self.assertEqual({item["path"] for item in json.loads(output)},
                             {"/cart/title", "/cart/empty"})
            code, output, _ = run("--under", "/leaf", "--under", "/a~1b/~0key")
            self.assertEqual({item["path"] for item in json.loads(output)},
                             {"/leaf", "/a~1b/~0key"})
            code, output, _ = run("--under", "")
            self.assertEqual(len(json.loads(output)), 5)
            for pointer in ("cart", "/cart~2", "/nope", "/cart/title/x"):
                code, _, error = run("--under", pointer)
                self.assertEqual(code, 2, pointer)
                self.assertIn(pointer, error)

    def test_under_blocked_by_parent(self):
        source = Path(__file__).parent / "examples" / "en.json"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "target.json"
            cases = [({}, {"path": "/cart", "issue": "missing"}),
                     ({"cart": "Cart"},
                      {"path": "/cart", "issue": "type",
                       "expected": "object", "actual": "string"})]
            for data, finding in cases:
                with self.subTest(issue=finding["issue"]):
                    target.write_text(json.dumps(data), encoding="utf8")
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = main([str(source), str(target), "--json",
                                     "--under", "/cart/label", "--under", "/cart/pay"])
                    self.assertEqual(code, 1)
                    self.assertEqual(json.loads(output.getvalue()),
                                     [finding])

    def test_review_example(self):
        folder = Path(__file__).parent / "examples" / "review"
        findings = list(compare(read(folder / "source.json"), read(folder / "target.json")))
        self.assertEqual([(item["path"], item["issue"]) for item in findings], [
            ("/account", "type"),
            ("/checkout/bank", "extra"),
            ("/checkout/menu", "type"),
            ("/checkout/pay💳", "blank"),
            ("/checkout/summary", "placeholders"),
        ])

    def test_terminal_paths_and_json(self):
        key = "pay💳\ncafé\x1b\u0085"
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.json"
            target = Path(folder) / "target.json"
            source.write_text(json.dumps({key: "Pay"}), encoding="utf8")
            target.write_text("{}", encoding="utf8")

            def run(encoding, *args):
                buffer = io.BytesIO()
                with io.TextIOWrapper(buffer, encoding=encoding, newline="\n") as output:
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(main([str(source), str(target), *args]), 1)
                    output.flush()
                    return buffer.getvalue().decode(encoding)

            self.assertEqual(run("utf8"),
                             'missing "/pay💳\\ncafé\\u001b\\u0085"\n1 finding(s)\nmissing=1\n')
            self.assertEqual(run("ascii"), f"missing {json.dumps('/' + key)}\n1 finding(s)\nmissing=1\n")
            self.assertEqual(json.loads(run("ascii", "--json")),
                             [{"path": "/" + key, "issue": "missing"}])

    def test_target_stdin(self):
        script = Path(__file__).resolve().with_name("locale_check.py")
        with tempfile.TemporaryDirectory() as folder:
            def run(target, data=b""):
                return subprocess.run([sys.executable, str(script), "-", target, "--json"],
                                      cwd=folder, input=data, capture_output=True, timeout=10)

            # A source named "-" and an explicit target "./-" are still files.
            source = Path(folder) / "-"
            source.write_text('{"title":"Menu"}', encoding="utf-8")
            self.assertEqual(run("./-", b"{").returncode, 0)
            for encoding in ("utf-8", "utf-8-sig"):
                result = run("-", '{"title":"Menü"}'.encode(encoding))
                self.assertEqual((result.returncode, json.loads(result.stdout)), (0, []))

            (Path(folder) / "empty.json").write_bytes(b"{}")
            piped, saved = run("-", b"{}"), run("empty.json")
            self.assertEqual((piped.returncode, saved.returncode), (1, 1))
            self.assertEqual(piped.stdout, saved.stdout)
            for data, error in [(b"{", b"Expecting"), (b'{"a":"x","a":"y"}', b"duplicate key"),
                                (b'{"a":null}', b"expected object"), (b"\xff", b"decode")]:
                with self.subTest(data=data):
                    result = run("-", data)
                    self.assertEqual((result.returncode, result.stdout), (2, b""))
                    self.assertIn(error, result.stderr)

    def test_cli(self):
        examples = Path(__file__).parent / "examples"
        for name, code in [("corrected", 0), ("broken", 1), ("absent", 2)]:
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(examples/"en.json"),
                                       str(examples/(name+".json")), "--json"]), code)
            if code != 2:
                self.assertEqual(len(json.loads(output.getvalue())), code * 2)

    def test_csv_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "source.json"), Path(folder, "target.json")
            key = 'Café, "pay"\n支払'
            source.write_text(json.dumps({key: "{count} {count}"}), encoding="utf-8")
            target.write_text(json.dumps({key: "{total}"}), encoding="utf-8")
            args = [str(source), str(target), "--csv"]
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(args), 1)
            self.assertEqual(list(csv.reader(io.StringIO(output.getvalue()))), [
                ["path", "issue", "missing", "unexpected"],
                ["/" + key, "placeholders", "{count} {count}", "{total}"],
            ])
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(args + ["--json"])
            self.assertEqual(exc.exception.code, 2)

    def test_csv_clean_and_unreadable_targets(self):
        examples = Path(__file__).parent / "examples"
        for name, code in [("corrected", 0), ("absent", 2)]:
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(examples/"en.json"),
                                       str(examples/(name+".json")), "--csv"]), code)
            rows = list(csv.reader(io.StringIO(output.getvalue())))
            self.assertEqual(rows, [] if code else [["path", "issue", "missing", "unexpected"]])

    def test_csv_neutralizes_formula_cells(self):
        from locale_check import write_csv
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            write_csv([dict(path=" =1+2", issue="@name", missing=["+1"], unexpected=["-2"])])
        self.assertEqual(list(csv.reader(io.StringIO(output.getvalue())))[1],
                         ["' =1+2", "'@name", "'+1", "'-2"])
