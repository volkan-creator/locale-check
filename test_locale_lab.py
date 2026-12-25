import contextlib
import io
import json
from pathlib import Path
import random
import tempfile
import unittest

from locale_lab import LAB, load_cases, main, parse_case, render


class LabTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(locale="tr", source="Pay {n}", correct="{n} öde",
                           broken="Öde", issue="placeholders", why="The amount disappeared.")

    def test_all_community_examples(self):
        cases = load_cases(LAB / "cases")
        page = render(cases, random.Random(1))
        self.assertEqual(page.count("<article>"), len(cases))
        self.assertEqual(page.count('data-answer="correct"'), len(cases))
        self.assertEqual(page.count('data-answer="broken"'), len(cases))

    def test_wrong_answer_and_wrong_diagnosis(self):
        for change in (dict(correct="Öde"), dict(broken="{n} öde"), dict(issue="links"),
                       dict(locale='"><svg>'), dict(why=" "), dict(extra=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                parse_case(json.dumps(self.sample | change))

    def test_duplicate_field(self):
        text = json.dumps(self.sample)[:-1] + ', "locale": "tr"}'
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse_case(text)

    def test_blank_can_be_the_bug(self):
        case = self.sample | dict(broken="", issue="blank")
        self.assertEqual(parse_case(json.dumps(case)), case)

    def test_multiple_failures_do_not_hide_behind_one_label(self):
        with self.assertRaisesRegex(ValueError, "broken"):
            parse_case(json.dumps(self.sample | dict(broken="<em>Öde</em>")))

    def test_render_never_interprets_example_markup(self):
        hostile = self.sample | dict(why="</p><script>bad()</script>", broken="<img>")
        page = render({"sample": hostile}, random.Random(1))
        self.assertNotIn("<script>bad()", page)
        self.assertIn("&lt;img&gt;", page)

    def test_duplicate_pair_reports_both_files(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ["one", "two"]:
                (Path(folder) / f"{name}.json").write_text(json.dumps(self.sample), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "two.json.*one.json"):
                load_cases(Path(folder))

    def test_no_clobber(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "quiz.html"
            args = ["--output", str(path)]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 0)
                path.write_text("keep", encoding="utf-8")
                self.assertEqual(main(args), 2)
                self.assertEqual(path.read_text(encoding="utf-8"), "keep")
