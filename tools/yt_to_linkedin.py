"""Turn a YouTube video into a LinkedIn post draft.

    python -m tools.yt_to_linkedin https://youtu.be/VIDEO_ID -o drafts/video.md

Uses the Data API when YOUTUBE_API_KEY is set (title, description, chapters, tags);
falls back to key-free oEmbed (title only). The draft is a starting point: edit it.
"""
from __future__ import annotations

import argparse
import re
import sys

from . import youtube as yt
from .common import write_output
from .li_lint import lint

TS = r"(?:\d{1,2}:)?\d{1,2}:\d{2}"
# A timestamp followed by a label, up to the next timestamp or end of line (handles one-line chapter lists).
CHAPTER = re.compile(rf"(?<![\d:]){TS}\s*[-\u2013\u2014:)]?\s*([^\n]+?)(?=\s+{TS}(?![\d:])|\n|$)")
SKIP = re.compile(r"https?://|subscribe|patreon|sponsor|affiliate|#\w|follow me|instagram|twitter|tiktok", re.I)
FILLER = {"intro", "introduction", "outro", "end", "ending", "credits"}


def key_points(description: str, limit: int = 5) -> list[str]:
    chapters = [m.group(1).strip() for m in CHAPTER.finditer(description)]
    chapters = [c for c in chapters if c.lower().strip(" .!") not in FILLER]
    if len(chapters) >= 2:
        return chapters[:limit]
    # Otherwise: first few real sentences of the description, timestamps removed.
    lines = CHAPTER.sub(" ", description).splitlines()
    text = " ".join(l.strip() for l in lines if l.strip() and not SKIP.search(l))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if 20 <= len(s.strip()) <= 220]
    return sentences[:3]


def hashtags(tags: list[str], limit: int = 3) -> list[str]:
    out = []
    for t in tags:
        word = re.sub(r"[^\w]", "", t.title().replace(" ", ""))
        if 2 < len(word) <= 25 and word.lower() not in {x.lower() for x in out}:
            out.append(word)
        if len(out) == limit:
            break
    return ["#" + w for w in out]


def build_draft(video: dict, include_link: bool = True) -> str:
    title = video["title"].strip()
    points = key_points(video.get("description", ""))
    parts = [title, ""]
    if points:
        parts.append("In this one I cover:" if len(points) > 3 else "The short version:")
        parts.append("")
        parts += [f"\u2192 {p}" for p in points]
        parts.append("")
        parts.append("Which of these would you try first?" if len(points) > 1 else "What's your take?")
    else:
        parts.append("[Add 2-3 lines on why this video matters]")
        parts.append("")
        parts.append("What's your take?")
    if include_link:
        parts += ["", f"Watch the full video: {video['url']}"]
    tags = hashtags(video.get("tags", []))
    if tags:
        parts += ["", " ".join(tags)]
    return "\n".join(parts).strip() + "\n"


def fetch_video(ref: str) -> dict:
    vid = yt.video_id_from(ref)
    url = f"https://www.youtube.com/watch?v={vid}"
    if yt.env("YOUTUBE_API_KEY", required=False):
        items = yt.video_details([vid])
        if not items:
            raise SystemExit(f"error: video {vid} not found")
        s = items[0]["snippet"]
        return {"id": vid, "url": url, "title": s["title"], "description": s.get("description", ""),
                "tags": s.get("tags", []), "channel": s.get("channelTitle", "")}
    info = yt.oembed(url)
    print("note: no YOUTUBE_API_KEY, using title only", file=sys.stderr)
    return {"id": vid, "url": url, "title": info["title"], "description": "",
            "tags": [], "channel": info.get("author_name", "")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", help="video URL or id")
    ap.add_argument("-o", "--out", help="write draft to this file")
    ap.add_argument("--no-link", action="store_true", help="leave the link out (post it as a comment instead)")
    args = ap.parse_args(argv)

    draft = build_draft(fetch_video(args.video), include_link=not args.no_link)
    write_output(draft, args.out)
    for lvl, msg in lint(draft):
        print(f"lint {lvl}: {msg}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
