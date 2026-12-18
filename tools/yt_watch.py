"""Watch a YouTube channel for new uploads; draft (and optionally post) a LinkedIn post for each.

    python -m tools.yt_watch UCxxxxxxxxxxxxxxxxxxxxxx --state state/yt_seen.json
    python -m tools.yt_watch UC... --publish        # also post to LinkedIn

Uses the key-free RSS feed. The first run only records existing videos, so your
back catalogue is never posted. Drafts go to drafts/ when not publishing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

from . import linkedin
from . import youtube as yt
from .li_lint import lint
from .yt_to_linkedin import build_draft, fetch_video


def load_state(path: str) -> dict | None:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(path: str, state: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "video"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("channel_id", help="channel id (UC...)")
    ap.add_argument("--state", default="state/yt_seen.json")
    ap.add_argument("--drafts", default="drafts")
    ap.add_argument("--max", type=int, default=1, help="max new videos to handle per run")
    ap.add_argument("--skip-shorts", action="store_true", help="ignore /shorts/ uploads")
    ap.add_argument("--publish", action="store_true", help="post to LinkedIn (default: write drafts only)")
    args = ap.parse_args(argv)

    feed = yt.rss_videos(args.channel_id)
    state = load_state(args.state)
    if state is None:
        save_state(args.state, {"channel_id": args.channel_id, "seen": [v["id"] for v in feed]})
        print(f"first run: recorded {len(feed)} existing videos, nothing posted")
        return 0

    seen = set(state["seen"])
    new = [v for v in reversed(feed) if v["id"] not in seen]  # oldest first
    if args.skip_shorts:
        skipped = [v for v in new if "/shorts/" in v["url"]]
        seen.update(v["id"] for v in skipped)
        new = [v for v in new if v not in skipped]
    if not new:
        print("no new videos")
        save_state(args.state, {**state, "seen": sorted(seen)})
        return 0

    for v in new[: args.max]:
        # Richer metadata (chapters, tags) when an API key is available.
        video = fetch_video(v["id"]) if yt.env("YOUTUBE_API_KEY", required=False) else {**v, "tags": []}
        draft = build_draft(video)
        errors = [m for lvl, m in lint(draft) if lvl == "error"]

        if args.publish and not errors:
            urn = linkedin.publish(linkedin.build_post(draft, linkedin.author_urn()))
            print(f"posted '{v['title']}': {linkedin.post_url(urn)}")
        else:
            os.makedirs(args.drafts, exist_ok=True)
            path = os.path.join(args.drafts, f"{v['published'][:10]}-{slug(v['title'])}.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(draft)
            reason = f" (lint errors: {'; '.join(errors)})" if errors else ""
            print(f"drafted '{v['title']}' -> {path}{reason}")
        seen.add(v["id"])

    save_state(args.state, {**state, "seen": sorted(seen)})
    left = len(new) - args.max
    if left > 0:
        print(f"{left} more new video(s) will be handled on the next run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
