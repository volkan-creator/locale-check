"""Build an offline translation quiz from Locale Check regression cases."""
import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path
import random
import re
import sys

from locale_check import compare, unique

LAB = Path(__file__).resolve().parent / "lab"
FIELDS = {"locale", "source", "correct", "broken", "issue", "why"}
ISSUES = {"placeholders", "links", "blank", "html-tags", "html-unbalanced", "image-alt"}


def findings(source, target):
    return [item["issue"] for item in compare(
        {"message": source}, {"message": target}, html=True, links=True, image_alt=True
    )]


def parse_case(text):
    case = json.loads(text, object_pairs_hook=unique)
    if not isinstance(case, dict) or set(case) != FIELDS:
        raise ValueError("use exactly these fields: " + ", ".join(sorted(FIELDS)))
    for key, value in case.items():
        if not isinstance(value, str) or (key != "broken" and not value.strip()):
            raise ValueError(f"expected text for {key}")
    if not re.fullmatch(r"[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*", case["locale"]):
        raise ValueError("use a language tag such as tr, pt-BR or zh-Hant")
    if case["issue"] not in ISSUES:
        raise ValueError("unknown issue, choose from " + ", ".join(sorted(ISSUES)))
    for key, expected in (("correct", []), ("broken", [case["issue"]])):
        actual = findings(case["source"], case[key])
        if actual != expected:
            raise ValueError(f"{key}: expected {expected}, got {actual}")
    return case


def load_cases(folder):
    cases = {}
    seen = {}
    for path in sorted(folder.glob("*.json")):
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.stem):
            raise ValueError(f"{path.name}: use lowercase words separated by hyphens")
        try:
            case = parse_case(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
        pair = case["correct"], case["broken"]
        if pair in seen:
            raise ValueError(f"{path.name}: same pair as {seen[pair]}")
        seen[pair] = path.name
        cases[path.stem] = case
    if not cases:
        raise ValueError("no JSON cases found")
    return cases


def render(cases, rng):
    cards = []
    for name, case in cases.items():
        fields = ["correct", "broken"]
        rng.shuffle(fields)
        lang = case["locale"]
        buttons = "".join(
            f'<button type="button" data-answer="{field}"><span>{letter}</span>'
            f'<bdi lang="{lang}">{escape(case[field]) if case[field].strip() else "(blank)"}</bdi></button>'
            for letter, field in zip("AB", fields)
        )
        cards.append(
            f'<article><small>{lang} &nbsp; / &nbsp; {escape(name)}</small>'
            f'<h2 dir="auto">{escape(case["source"])}</h2>{buttons}'
            f'<p hidden><strong></strong> {escape(case["why"])} '
            f'<code>{case["issue"]}</code></p></article>'
        )
    template = (LAB / "quiz.html").read_text(encoding="utf-8")
    return template.replace("<!-- cards -->", "\n".join(cards))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate the examples without writing HTML")
    parser.add_argument("--output", type=Path, default=Path("locale-quiz.html"))
    args = parser.parse_args(argv)
    try:
        cases = load_cases(LAB / "cases")
        counts = Counter(case["locale"] for case in cases.values())
        print(f"{len(cases)} cases across {len(counts)} locales passed")
        if not args.check:
            if args.output.suffix.lower() != ".html":
                raise ValueError("choose an .html output file")
            with args.output.open("x", encoding="utf-8") as out:
                out.write(render(cases, random.Random()))
            print(f"Open {args.output} in your browser")
    except FileExistsError:
        print("Output exists. Choose a new filename with --output.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
