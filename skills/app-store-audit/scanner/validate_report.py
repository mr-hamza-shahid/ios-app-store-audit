#!/usr/bin/env python3
"""Check that an app-store-report.md written by an AI agent (or the scanner) has the
required shape, so a hurried agent can't hand back a half report.

  python3 <skill-folder>/scanner/validate_report.py app-store-report.md

Exit 0 when it passes, 1 with a list of problems otherwise. Standard library only.
"""
import re
import sys

BUCKETS = ["Fix now", "Verify now", "Fix soon", "Plan for later", "Advisory"]


def check(text):
    problems = []
    low_text = text.lower()
    if not re.search(r"(?im)^\*\*Verdict:\s*(Not ready|Fixable before submission|Ready after checks|Ready)\b", text):
        problems.append("No verdict line ('**Verdict: Not ready / Fixable before submission / Ready after checks / Ready**').")
    if "not an apple review decision" not in low_text and "not apple's decision" not in low_text:
        problems.append("Missing the one-line note that this is a pre-check, not Apple's decision.")
    if not any(b.lower() in low_text for b in BUCKETS):
        problems.append("No bucket headings (Fix now / Verify now / Fix soon / Plan for later / Advisory).")
    if "app store connect" not in low_text:
        problems.append("No App Store Connect checklist.")
    for block in re.split(r"(?m)^### ", text)[1:]:
        title = block.splitlines()[0].strip()
        if not re.search(r"`[A-Z0-9][A-Z0-9-]+`", title):
            continue  # a sub-heading, not a finding
        low = block.lower()
        if "**why:**" not in low:
            problems.append("Finding '%s' has no Why." % title)
        if "**fix:**" not in low:
            problems.append("Finding '%s' has no Fix." % title)
        if not re.search(r"\*\*(source|policy|guideline):\*\*", low) or "http" not in low:
            problems.append("Finding '%s' has no source link." % title)
        if "**evidence:**" not in low and "app store connect" not in low and "metadata" not in low:
            problems.append("Finding '%s' has no evidence and doesn't say it's an App Store Connect or metadata check." % title)
    for m in re.finditer(r"\b(20\d\d-\d\d-\d\d)\b", text):
        y, mo, d = map(int, m.group(1).split("-"))
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            problems.append("Impossible date %s." % m.group(1))
    return problems


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        problems = check(f.read())
    if problems:
        print("Report needs work:")
        for p in problems:
            print("  - " + p)
        return 1
    print("Report looks complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
