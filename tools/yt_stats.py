"""Channel report: headline stats plus per-video views, engagement and views/day.

    python -m tools.yt_stats @handle --count 20 --format md -o reports/latest.md

Env: YOUTUBE_API_KEY.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from datetime import date

from . import youtube as yt
from .common import write_output


def collect(channel_ref: str, count: int) -> dict:
    ch = yt.resolve_channel(channel_ref)
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    videos = []
    for v in yt.video_details(yt.recent_video_ids(uploads, count)):
        st, sn = v.get("statistics", {}), v["snippet"]
        views = int(st.get("viewCount", 0))
        likes = int(st.get("likeCount", 0))
        comments = int(st.get("commentCount", 0))
        secs = yt.iso_duration_seconds(v["contentDetails"].get("duration", ""))
        videos.append({
            "id": v["id"], "title": sn["title"], "published": sn["publishedAt"][:10],
            "duration": yt.fmt_duration(secs), "short": secs <= 180,
            "views": views, "likes": likes, "comments": comments,
            "engagement_pct": round((likes + comments) / views * 100, 2) if views else 0.0,
            "views_per_day": round(views / yt.age_days(sn["publishedAt"]), 1),
        })
    s = ch["statistics"]
    return {
        "channel": ch["snippet"]["title"], "id": ch["id"],
        "subscribers": int(s.get("subscriberCount", 0)), "views": int(s.get("viewCount", 0)),
        "video_count": int(s.get("videoCount", 0)), "videos": videos,
    }


def to_markdown(r: dict) -> str:
    vids = r["videos"]
    out = [f"# {r['channel']} - report {date.today().isoformat()}", "",
           f"**Subscribers** {r['subscribers']:,} · **Total views** {r['views']:,} · **Videos** {r['video_count']:,}", ""]
    if vids:
        avg = sum(v["views"] for v in vids) / len(vids)
        best = max(vids, key=lambda v: v["views_per_day"])
        out += [f"Last {len(vids)} uploads average **{avg:,.0f} views**. "
                f"Fastest: **{best['title']}** at {best['views_per_day']:,} views/day.", "",
                "| Published | Title | Len | Views | Views/day | Eng % | vs avg |",
                "|---|---|---|---:|---:|---:|---:|"]
        for v in vids:
            ratio = v["views"] / avg if avg else 0
            flag = " 🔥" if ratio >= 2 else ""
            title = v["title"].replace("|", "\\|")
            out.append(f"| {v['published']} | [{title}](https://youtu.be/{v['id']}){' (Short)' if v['short'] else ''} "
                       f"| {v['duration']} | {v['views']:,} | {v['views_per_day']:,} | {v['engagement_pct']} | {ratio:.1f}x{flag} |")
    return "\n".join(out) + "\n"


def to_csv(r: dict) -> str:
    buf = io.StringIO()
    if r["videos"]:
        w = csv.DictWriter(buf, fieldnames=list(r["videos"][0]))
        w.writeheader()
        w.writerows(r["videos"])
    return buf.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("channel", help="@handle, channel id (UC...), or channel URL")
    ap.add_argument("--count", type=int, default=15)
    ap.add_argument("--format", choices=["md", "csv", "json"], default="md")
    ap.add_argument("-o", "--out")
    args = ap.parse_args(argv)

    r = collect(args.channel, args.count)
    text = {"md": to_markdown, "csv": to_csv, "json": lambda x: json.dumps(x, indent=2)}[args.format](r)
    write_output(text, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
