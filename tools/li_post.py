"""Post text (optionally with a link card) to LinkedIn. Dry-run unless --publish.

    python -m tools.li_post drafts/launch.md --link https://youtu.be/abc --publish

Env: LINKEDIN_ACCESS_TOKEN (w_member_social), optional LINKEDIN_AUTHOR_URN, LINKEDIN_VERSION.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import linkedin
from .li_lint import lint


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="post text file, or - for stdin")
    ap.add_argument("--link", help="URL to attach as a link card")
    ap.add_argument("--link-title")
    ap.add_argument("--visibility", choices=["PUBLIC", "CONNECTIONS"], default="PUBLIC")
    ap.add_argument("--publish", action="store_true", help="actually post (default: dry run)")
    ap.add_argument("--force", action="store_true", help="publish even if the linter reports errors")
    args = ap.parse_args(argv)

    text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    text = text.strip()

    errors = [m for lvl, m in lint(text) if lvl == "error"]
    for m in errors:
        print(f"lint error: {m}", file=sys.stderr)
    if errors and not args.force:
        return 1

    if not args.publish:
        author = linkedin.env("LINKEDIN_AUTHOR_URN", required=False) or "urn:li:person:<you>"
        print(json.dumps(linkedin.build_post(text, author, args.link, args.link_title, args.visibility), indent=2))
        print("\ndry run: nothing posted. Add --publish to post.", file=sys.stderr)
        return 0

    body = linkedin.build_post(text, linkedin.author_urn(), args.link, args.link_title, args.visibility)
    urn = linkedin.publish(body)
    print(linkedin.post_url(urn))
    return 0


if __name__ == "__main__":
    sys.exit(main())
