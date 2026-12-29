"""Small client for the Trawl service used to get past Cloudflare on APKMirror."""

from __future__ import annotations

from dataclasses import dataclass, field
import time

import requests

TRAWL_BASE_URL = "http://localhost:8191"
DEFAULT_TIMEOUT_MS = 120_000
CONNECT_TIMEOUT_SECONDS = 10
READY_TIMEOUT_SECONDS = 180
BLOCKED_MARKERS = (
    "attention required",
    "just a moment",
    "verify you are human",
    "enable javascript and cookies to continue",
)


@dataclass
class TrawlResponse:
    status_code: int
    content: bytes
    cookies: list[dict] = field(default_factory=list)
    user_agent: str = ""


def _wait_until_ready(base_url: str) -> bool:
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    printed = False
    while time.monotonic() < deadline:
        try:
            response = requests.get(
                f"{base_url}/health",
                timeout=5,
            )
            if response.status_code == 200:
                try:
                    if response.json().get("status", "ok") == "ok":
                        return True
                except ValueError:
                    return True
        except requests.RequestException:
            pass

        if not printed:
            print("Waiting for Trawl to become ready...")
            printed = True
        time.sleep(2)

    print("Trawl did not become ready in time")
    return False


def _is_blocked(html: str) -> bool:
    lowered = html[:4000].lower()
    return any(marker in lowered for marker in BLOCKED_MARKERS)


def fetch(
    url: str,
    referer: str | None = None,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    attempts: int = 3,
) -> TrawlResponse | None:
    """Render a URL through Trawl (browser tier) and return the page."""
    base_url = TRAWL_BASE_URL

    # Deployments warm the browser pool before serving requests; the first
    # scrape may answer 503 while that is still in progress.
    if not _wait_until_ready(base_url):
        return None

    payload: dict = {
        "url": url,
        "maxTimeout": timeout_ms,
        "skipHttp": True,
    }
    if referer:
        payload["headers"] = {"Referer": referer}

    last_error = None
    for attempt in range(attempts):
        try:
            response = requests.post(
                f"{base_url}/scrape",
                json=payload,
                timeout=(CONNECT_TIMEOUT_SECONDS, timeout_ms / 1000 + 30),
            )
            if response.status_code in (429, 503):
                last_error = f"HTTP {response.status_code}"
                time.sleep(5 * (attempt + 1))
                continue
            if response.status_code != 200:
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                if response.status_code >= 500 and attempt < attempts - 1:
                    time.sleep(5 * (attempt + 1))
                    continue
                break

            data = response.json()
            html = data.get("html") or ""
            status_code = int(data.get("statusCode") or 0)

            if status_code != 200 or not html:
                last_error = f"status {status_code}, tier {data.get('tier')}"
                time.sleep(3 * (attempt + 1))
                continue
            if _is_blocked(html):
                last_error = "Cloudflare challenge was not solved"
                time.sleep(3 * (attempt + 1))
                continue

            return TrawlResponse(
                status_code=status_code,
                content=html.encode("utf-8"),
                cookies=data.get("cookies") or [],
                user_agent=data.get("userAgent") or "",
            )
        except requests.RequestException as exc:
            last_error = str(exc)
            time.sleep(3 * (attempt + 1))
        except ValueError as exc:
            last_error = f"invalid response: {exc}"
            time.sleep(3 * (attempt + 1))

    print(f"Trawl failed to fetch {url}: {last_error}")
    return None
