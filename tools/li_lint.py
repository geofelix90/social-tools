"""Lint LinkedIn post drafts before they go out.

    python -m tools.li_lint drafts/*.md
    cat post.txt | python -m tools.li_lint -

Exit code 1 if any draft has an error (so it can gate CI).
"""
from __future__ import annotations

import argparse
import re
import sys

MAX_CHARS = 3000          # LinkedIn hard limit for post text
SWEET_SPOT = (900, 1300)  # common engagement sweet spot
FOLD = 210                # roughly where "...see more" cuts on desktop
AI_TELLS = [
    "delve", "tapestry", "testament to", "in today's fast-paced", "game-changer",
    "unlock the power", "navigating the", "ever-evolving", "it's not just",
    "let that sink in", "buckle up", "elevate your", "harness the power",
]


def lint(text: str) -> list[tuple[str, str]]:
    issues: list[tuple[str, str]] = []
    body = text.strip()
    n = len(body)
    lines = [l for l in body.splitlines()]
    first = next((l for l in lines if l.strip()), "")

    if not body:
        return [("error", "post is empty")]
    if n > MAX_CHARS:
        issues.append(("error", f"{n} chars, over LinkedIn's {MAX_CHARS} limit"))
    elif not SWEET_SPOT[0] <= n <= SWEET_SPOT[1]:
        issues.append(("warn", f"{n} chars; {SWEET_SPOT[0]}-{SWEET_SPOT[1]} tends to perform best"))

    if len(first) > 140:
        issues.append(("warn", f"hook line is {len(first)} chars; keep it under ~140"))
    if "\n" not in body[:FOLD] and n > FOLD:
        issues.append(("warn", f"no line break in the first {FOLD} chars; the hook gets buried under 'see more'"))

    for i, para in enumerate(re.split(r"\n\s*\n", body), 1):
        if len(para) > 350:
            issues.append(("warn", f"paragraph {i} is {len(para)} chars; break it up"))

    tags = re.findall(r"(?<!\w)#\w+", body)
    if len(tags) > 5:
        issues.append(("error", f"{len(tags)} hashtags; use 3 or fewer"))
    elif len(tags) > 3:
        issues.append(("warn", f"{len(tags)} hashtags; 3 or fewer is cleaner"))

    links = re.findall(r"https?://\S+", body)
    if len(links) > 1:
        issues.append(("warn", f"{len(links)} links in the body; one at most"))

    if body.count("\u2014") >= 3:
        issues.append(("warn", f"{body.count(chr(0x2014))} em dashes; reads as AI-written"))
    low = body.lower()
    for phrase in AI_TELLS:
        if phrase in low:
            issues.append(("warn", f"cliche/AI tell: '{phrase}'"))
    if re.search(r"[\u200b-\u200f\u2060\ufeff]", body):
        issues.append(("error", "contains invisible zero-width characters"))

    last = lines[-1] if lines else ""
    tail = "\n".join(lines[-4:])
    if "?" not in tail and not re.search(r"\b(comment|follow|share|dm|link|watch|read)\b", tail, re.I):
        issues.append(("warn", "no question or call to action near the end"))
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="draft files, or - for stdin")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = ap.parse_args(argv)

    failed = False
    for path in args.files:
        text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
        issues = lint(text)
        errs = [m for lvl, m in issues if lvl == "error" or args.strict]
        status = "FAIL" if errs else "ok"
        print(f"{status:4}  {path}  ({len(text.strip())} chars)")
        for lvl, msg in issues:
            print(f"      {lvl}: {msg}")
        failed |= bool(errs)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
