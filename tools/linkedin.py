"""LinkedIn Posts API helpers. Needs LINKEDIN_ACCESS_TOKEN with the w_member_social scope."""
from __future__ import annotations

import re
from datetime import date

from .common import env, http_json, http_request

REST = "https://api.linkedin.com/rest"

# Characters reserved by LinkedIn's "little text" format used in post commentary.
_RESERVED = re.compile(r"([\\|{}@\[\]()<>#*_~])")


def api_version() -> str:
    """LINKEDIN_VERSION (YYYYMM) or, by default, two months back (versions live ~1 year)."""
    v = env("LINKEDIN_VERSION", required=False)
    if v:
        return v
    d = date.today()
    y, m = d.year, d.month - 2
    if m <= 0:
        y, m = y - 1, m + 12
    return f"{y}{m:02d}"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}",
        "LinkedIn-Version": api_version(),
        "X-Restli-Protocol-Version": "2.0.0",
    }


def to_little_text(text: str) -> str:
    """Escape reserved chars, but keep #hashtags clickable."""
    out, pos = [], 0
    for m in re.finditer(r"(?<!\w)#(\w+)", text):
        out.append(_RESERVED.sub(r"\\\1", text[pos:m.start()]))
        out.append("{hashtag|\\#|" + _RESERVED.sub(r"\\\1", m.group(1)) + "}")
        pos = m.end()
    out.append(_RESERVED.sub(r"\\\1", text[pos:]))
    return "".join(out)


def author_urn() -> str:
    urn = env("LINKEDIN_AUTHOR_URN", required=False)
    if urn:
        return urn
    # Needs the openid + profile scopes.
    info = http_json("https://api.linkedin.com/v2/userinfo",
                     headers={"Authorization": f"Bearer {env('LINKEDIN_ACCESS_TOKEN')}"})
    return f"urn:li:person:{info['sub']}"


def build_post(text: str, author: str, link: str | None = None, link_title: str | None = None,
               visibility: str = "PUBLIC") -> dict:
    body = {
        "author": author,
        "commentary": to_little_text(text),
        "visibility": visibility,
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                         "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if link:
        body["content"] = {"article": {"source": link, "title": link_title or link}}
    return body


def publish(body: dict) -> str:
    """Create the post. Returns its URN (e.g. urn:li:share:123)."""
    _, headers, _ = http_request(f"{REST}/posts", method="POST", headers=_headers(), body=body)
    return headers.get("x-restli-id", "(no id returned)")


def post_url(urn: str) -> str:
    return f"https://www.linkedin.com/feed/update/{urn}/"
