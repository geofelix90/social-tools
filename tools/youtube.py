"""YouTube helpers: Data API v3 (needs YOUTUBE_API_KEY) plus key-free RSS/oEmbed."""
from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .common import env, http_json, http_request

API = "https://www.googleapis.com/youtube/v3"
RSS = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


# ---------- Data API ----------

def _api(path: str, **params) -> dict:
    params["key"] = env("YOUTUBE_API_KEY")
    return http_json(f"{API}/{path}?{urllib.parse.urlencode(params)}")


def resolve_channel(ref: str) -> dict:
    """Accept a channel id (UC...), @handle, or channel URL. Returns the API channel item."""
    ref = ref.strip()
    m = re.search(r"youtube\.com/(?:channel/(UC[\w-]{22})|(@[\w.-]+))", ref)
    if m:
        ref = m.group(1) or m.group(2)
    if re.fullmatch(r"UC[\w-]{22}", ref):
        params = {"id": ref}
    else:
        params = {"forHandle": ref if ref.startswith("@") else "@" + ref}
    data = _api("channels", part="snippet,statistics,contentDetails", **params)
    items = data.get("items") or []
    if not items:
        raise SystemExit(f"error: channel not found: {ref}")
    return items[0]


def recent_video_ids(uploads_playlist: str, count: int) -> list[str]:
    ids, token = [], None
    while len(ids) < count:
        params = {"part": "contentDetails", "playlistId": uploads_playlist,
                  "maxResults": min(50, count - len(ids))}
        if token:
            params["pageToken"] = token
        data = _api("playlistItems", **params)
        ids += [it["contentDetails"]["videoId"] for it in data.get("items", [])]
        token = data.get("nextPageToken")
        if not token:
            break
    return ids


def video_details(ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 50):
        data = _api("videos", part="snippet,statistics,contentDetails",
                    id=",".join(ids[i:i + 50]))
        out += data.get("items", [])
    return out


# ---------- key-free ----------

def rss_videos(channel_id: str) -> list[dict]:
    """Latest ~15 uploads from the public RSS feed, newest first. No API key."""
    _, _, raw = http_request(RSS.format(channel_id))
    root = ET.fromstring(raw)
    vids = []
    for e in root.findall("a:entry", NS):
        group = e.find("media:group", NS)
        vids.append({
            "id": e.findtext("yt:videoId", namespaces=NS),
            "title": e.findtext("a:title", namespaces=NS),
            "published": e.findtext("a:published", namespaces=NS),
            "url": e.find("a:link", NS).get("href"),
            "description": group.findtext("media:description", default="", namespaces=NS)
            if group is not None else "",
            "channel": root.findtext("a:title", namespaces=NS),
        })
    return vids


def oembed(video_url: str) -> dict:
    q = urllib.parse.urlencode({"url": video_url, "format": "json"})
    return http_json(f"https://www.youtube.com/oembed?{q}")


# ---------- parsing ----------

def video_id_from(ref: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", ref)
    if m:
        return m.group(1)
    if re.fullmatch(r"[\w-]{11}", ref):
        return ref
    raise SystemExit(f"error: can't find a video id in {ref!r}")


def iso_duration_seconds(d: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    days, h, mi, s = (int(x or 0) for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


def fmt_duration(sec: int) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def age_days(iso: str) -> float:
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return max((datetime.now(timezone.utc) - t).total_seconds() / 86400, 1 / 24)
