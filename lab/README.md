# Locale Lab

A collection of translation puzzles that also test Locale Check.
Every example has a working translation, a plausible mistake and a short
explanation. A pull request runs both versions against the real checker.

## Play a round on GitHub

A customer wants to send money. Which button still shows everything
in `Send {amount} to {name}`?

- A · `{name} adlı kişiye gönder`
- B · `{name} adlı kişiye {amount} gönder`

<details>
<summary>Check your answer</summary>

**B.** Turkish puts the recipient first here. A dropped the amount.
[See the test data](cases/tr-transfer.json).

</details>

The original link is `<a href="/receipt">receipt</a>`. Which translation
still takes customers to the receipt?

- A · `<a href="/receipt">領収書</a>を見る`
- B · `<a href="/refund">領収書</a>を見る`

<details>
<summary>Check your answer</summary>

**A.** Both labels say receipt. B goes to the refund page.
[See the test data](cases/ja-receipt.json).

</details>

## Add one case from a language you know

1. [Browse the cases](cases) and [open PRs](https://github.com/volkan-creator/locale-check/pulls).
   Pick a real failure mode you have seen or can explain. Use invented
   strings that are safe to share. A translation of an existing puzzle
   needs a new lesson to be useful.
2. [Create a JSON file in your browser](https://github.com/volkan-creator/locale-check/new/main/lab/cases).
   GitHub may ask you to fork first. Use a name like `pt-br-invoice.json`.
   Copy the example below and replace the text. Keep all six fields.
3. Propose the file in a pull request. Tell us which language you reviewed,
   how the mistake affects someone and what you verified. The Tests workflow
   checks the file. A speaker still needs to review the language.

```json
{
  "locale": "tr",
  "source": "Send {amount} to {name}",
  "correct": "{name} adlı kişiye {amount} gönder",
  "broken": "{name} adlı kişiye gönder",
  "issue": "placeholders",
  "why": "Turkish puts the recipient first here. Reordering is fine, but the amount must still appear."
}
```

The working version must have zero findings. The broken one must have
exactly one finding matching the issue. For HTML inside JSON, escape double
quotes as in [the image description example](cases/es-map.json).

| Issue | A problem worth reproducing |
| --- | --- |
| `placeholders` | A repeated value disappears, a variable is renamed or the brace syntax changes |
| `links` | A translated help link drops an important query parameter |
| `html-tags` | The tag names survive but a link and its emphasis swap nesting |
| `html-unbalanced` | A closing tag vanishes when text moves around it |
| `image-alt` | One of two images using the same file loses its description |
| `blank` | An action label contains only whitespace after translation |

### What would make a good next puzzle?

Try a delivery date that moves around a time zone, a right-to-left order
summary with two similar variables, or a plural message that repeats a count.
Use simple placeholders here. ICU parsing is outside this quiz.
If a good translation triggers a false alarm, [report it](https://github.com/volkan-creator/locale-check/issues/new?template=translation-check.yml)
instead of changing a good translation to satisfy the checker.

## Play every case offline

From the repository root, use Python 3.10 or newer. No packages required.

```sh
python3 locale_lab.py
xdg-open locale-quiz.html
```

The single HTML file works offline with JavaScript enabled. Each build
shuffles the choices. Use `--output another-quiz.html` to build a new copy.
The score lives only in the open tab. Examples are displayed as plain text.

Run `python3 locale_lab.py --check` to check every file, or
`python3 -m unittest -v test_locale_lab` to run the lab tests.
See [the contribution guide](../CONTRIBUTING.md) for project conventions.
