# Your first Locale Check contribution

[Ask a question](https://github.com/volkan-creator/locale-check/discussions/12)

## Contribute without writing Python

[Locale Lab](lab/README.md) accepts translation puzzles as individual JSON
files. Choose a language you know, show how a message can break, and explain
the impact. You can edit the file in GitHub and let CI run the test.
The code-change steps below apply to changes to the checker itself.

## Start with a failing example

Want to see the error before setting up a fork?
[Read the example and its output](examples/first-check.ipynb) or
[try it in Colab](https://colab.research.google.com/github/volkan-creator/locale-check/blob/main/examples/first-check.ipynb).
The notebook runs version 0.3.1. To test your own changes, use the steps below.

Fork the repository on GitHub, clone your fork and open the project folder.
Use Python 3.10 or newer. Core tests use only the standard library. To run the full suite, use Python
3.12+ and install optional parsers with `python -m pip install ".[all]"`.
On Windows you can substitute `py` for `python`.

    python -m unittest -v
    python locale_check.py examples/review/source.json examples/review/target.json

The tests should pass. The second command intentionally exits 1 with five
findings. Look for a blank value, two type mismatches, a missing placeholder
and an extra key. Add `--json` to inspect the output used by other tools.
Add `--under /checkout` to omit the account mismatch.

## Pick a problem

Check the [open starter tasks](https://github.com/volkan-creator/locale-check/labels/good%20first%20issue)
for existing work before starting. Comment on the issue with the case
you plan to test. These are starting points in the example above.

| Problem | Where to start in locale_check.py | What to check |
| --- | --- | --- |
| [CSV export](https://github.com/volkan-creator/locale-check/issues/10) | The report output in main | Can a spreadsheet show all five findings and preserve the original paths? |
| [Summary counts](https://github.com/volkan-creator/locale-check/issues/4) | The summary in main | Do the two type mismatches count twice and drop to one under /checkout? |

For a translation problem, [report a case](https://github.com/volkan-creator/locale-check/issues/new?template=translation-check.yml)
using invented source and target strings. Include the framework, current
output and expected result. Never paste private catalogs. For a new parser
or a change to default behavior, discuss the design first.

## Send a change

1. Create a branch in your fork. Add a regression test to test_locale_check.py
   and confirm it reproduces the problem before changing the code.
2. Keep comparisons offline and the default JSON workflow dependency-free. Run `python -m unittest -v`
   again. Document new options in README.md and verify both text and JSON.
3. Open a pull request against main. Link the issue, include before and after
   output, and describe any limitations. Keep unrelated formatting changes
   out of the diff. Be ready to explain your design and respond to review.

The [first community PR](https://github.com/volkan-creator/locale-check/pull/11)
shows how a small test, a command example and a focused feature fit together.
If you use AI assistance, describe what you checked yourself. You are responsible for the change.
If you get stuck, share your command and the unexpected result in the
[discussion](https://github.com/volkan-creator/locale-check/discussions/12).
