"""Shared HTTP and environment helpers (standard library only)."""
from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.error
import urllib.request

USER_AGENT = "social-tools/1.0 (+https://github.com)"


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str):
        super().__init__(f"HTTP {status} from {url}: {body[:600]}")
        self.status = status
        self.body = body


def http_request(url: str, method: str = "GET", headers: dict | None = None,
                 body: dict | None = None, timeout: int = 30):
    """Return (status, headers, raw_bytes). Raises HttpError on 4xx/5xx."""
    data = json.dumps(body).encode() if body is not None else None
    h = {"User-Agent": USER_AGENT}
    if data is not None:
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    safe_url = url.split("?")[0]  # never echo API keys in query strings
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, safe_url, e.read().decode(errors="replace")) from None
    except urllib.error.URLError as e:
        hint = ""
        if "CERTIFICATE_VERIFY_FAILED" in str(e.reason):
            hint = (" (Python has no CA certificates: on macOS run 'Install Certificates.command' "
                    "from your Python folder, or set SSL_CERT_FILE)")
        sys.exit(f"error: could not reach {safe_url}: {e.reason}{hint}")


_CTX = None


def _ssl_context() -> ssl.SSLContext:
    """Default context; on python.org macOS builds with no CA bundle, fall back to the system one."""
    global _CTX
    if _CTX is None:
        _CTX = ssl.create_default_context()
        paths = ssl.get_default_verify_paths()
        if (not os.environ.get("SSL_CERT_FILE") and not (paths.cafile and os.path.exists(paths.cafile))
                and os.path.exists("/etc/ssl/cert.pem")):
            _CTX.load_verify_locations("/etc/ssl/cert.pem")
    return _CTX


def http_json(url: str, **kw):
    status, headers, raw = http_request(url, **kw)
    return json.loads(raw) if raw else None


def env(name: str, required: bool = True, default: str | None = None) -> str | None:
    val = os.environ.get(name, default)
    if required and not val:
        sys.exit(f"error: environment variable {name} is not set")
    return val


def write_output(text: str, path: str | None) -> None:
    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {path}", file=sys.stderr)
    else:
        print(text)
