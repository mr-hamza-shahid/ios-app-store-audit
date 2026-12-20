#!/usr/bin/env python3
"""Check skills/app-store-audit/data/deadlines.json for staleness.

Warns (exit 1 with --strict) when:
  - last_verified is more than 90 days old
  - a date marked "expected" has passed (Apple has probably announced the real one)
  - an "expected" date is within 60 days (time to confirm it)
Run weekly in CI. Standard library only.
"""
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "skills", "app-store-audit", "data", "deadlines.json")


def walk(node, path=""):
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            yield from walk(v, "%s.%s" % (path, k) if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, "%s[%d]" % (path, i))


def main(argv):
    strict = "--strict" in argv
    today = dt.date.today()
    for a in argv:
        if a.startswith("--today="):
            today = dt.date.fromisoformat(a.split("=", 1)[1])
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    problems = []
    lv = dt.date.fromisoformat(data["last_verified"])
    if (today - lv).days > 90:
        problems.append("last_verified is %s (%d days ago): re-check https://developer.apple.com/news/upcoming-requirements/"
                        % (lv, (today - lv).days))
    for path, node in walk(data):
        status = str(node.get("status", ""))
        precision = str(node.get("date_precision", node.get("precision", "day")))
        expected = "expected" in status or precision in ("month", "year")
        for key in ("date", "deadline"):
            v = node.get(key)
            if not isinstance(v, str) or len(v) != 10:
                continue
            try:
                d = dt.date.fromisoformat(v)
            except ValueError:
                continue
            if precision == "year":
                d = dt.date(d.year, 12, 31)
            elif precision == "month":
                d = (dt.date(d.year + d.month // 12, d.month % 12 + 1, 1) - dt.timedelta(days=1))
            if expected and d < today:
                problems.append("%s: %s %s has passed but is still marked as expected or approximate; record the real date" % (path, key, v))
            elif expected and (d - today).days <= 60:
                problems.append("%s: %s %s is close; confirm the exact date" % (path, key, v))
    if problems:
        print("deadlines.json needs attention:")
        for p in problems:
            print("  - " + p)
        return 1 if strict else 0
    print("deadlines.json looks current (last verified %s)." % lv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
