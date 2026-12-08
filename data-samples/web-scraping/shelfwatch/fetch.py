"""Polite page fetching: robots.txt, a fixed delay, retries with backoff and an optional cache.

Everything the crawl downloads goes through one Fetcher, so the rules are in one place:

- robots.txt is read first and checked for every URL (RFC 9309: a missing robots.txt
  allows everything, an unreachable one allows nothing), and its Crawl-delay is honoured.
- One request at a time, at least `delay` seconds apart (never under config.MIN_DELAY).
- Timeouts, connection errors, 429 and 5xx responses are retried with exponential
  backoff, honouring a Retry-After header. Other errors such as 404 are logged, not retried.
- With a cache folder, each page is saved once, so a re-run sends no requests at all.

The session, sleep and clock can be swapped for fakes, so tests never touch the network.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests

from . import config


class RobotsUnavailable(RuntimeError):
    """robots.txt could not be read, so the crawl must not go ahead."""


@dataclass
class FetchStats:
    requests: int = 0
    cache_hits: int = 0
    retries: int = 0
    bytes: int = 0
    failures: list[dict] = field(default_factory=list)
    blocked_by_robots: list[str] = field(default_factory=list)
    robots: str = "not checked"


def decode_html(content: bytes, content_type: str | None) -> str:
    """Decode a page using the charset in its Content-Type header, else UTF-8.

    Books to Scrape sends `text/html` with no charset, and requests would then guess
    ISO-8859-1 and turn every "£" into "Â£". The pages declare UTF-8 in a meta tag.
    """
    charset = "utf-8"
    for part in (content_type or "").split(";"):
        key, _, value = part.strip().partition("=")
        if key.lower() == "charset" and value:
            charset = value.strip("\"'")
    try:
        return content.decode(charset, errors="replace")
    except LookupError:
        return content.decode("utf-8", errors="replace")


class Fetcher:
    def __init__(
        self,
        session: requests.Session | None = None,
        delay: float = config.DEFAULT_DELAY,
        cache_dir: Path | None = None,
        user_agent: str = config.USER_AGENT,
        max_retries: int = config.MAX_RETRIES,
        timeout: float = config.TIMEOUT,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.user_agent = user_agent
        self.delay = max(delay, config.MIN_DELAY)
        self.cache_dir = cache_dir
        self.max_retries = max_retries
        self.timeout = timeout
        self.sleep = sleep
        self.clock = clock
        self.stats = FetchStats()
        self._robots: RobotFileParser | None = None
        self._last_request: float | None = None

    # ---------- robots.txt ----------

    def load_robots(self, base_url: str) -> None:
        """Read base_url's robots.txt. Raises RobotsUnavailable if it cannot be read."""
        url = urljoin(base_url, "/robots.txt")
        robots = RobotFileParser(url)
        status, text = self._request(url)
        if status == 200 and text is not None:
            robots.parse(text.splitlines())
            crawl_delay = robots.crawl_delay(self.user_agent)
            if crawl_delay:
                self.delay = max(self.delay, float(crawl_delay))
            self.stats.robots = f"robots.txt found and followed (delay {self.delay:g}s)"
        elif status is not None and 400 <= status < 500:
            robots.parse([])  # no robots.txt: nothing is disallowed
            self.stats.robots = f"no robots.txt (HTTP {status}): nothing disallowed"
        else:
            raise RobotsUnavailable(f"could not read {url} (HTTP {status}); not crawling without it")
        self._robots = robots

    def allowed(self, url: str) -> bool:
        if self._robots is None:
            raise RuntimeError("call load_robots() before fetching pages")
        return self._robots.can_fetch(self.user_agent, url)

    # ---------- pages ----------

    def get(self, url: str) -> str | None:
        """Return the page's HTML, or None if robots.txt forbids it or it failed (logged in stats)."""
        if not self.allowed(url):
            self.stats.blocked_by_robots.append(url)
            return None
        cached = self._cache_path(url)
        if cached is not None and cached.exists():
            self.stats.cache_hits += 1
            return cached.read_text(encoding="utf-8")
        status, text = self._request(url)
        if text is None:
            self.stats.failures.append({"url": url, "status": status})
            return None
        if cached is not None:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
        return text

    def _cache_path(self, url: str) -> Path | None:
        if self.cache_dir is None:
            return None
        return self.cache_dir / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".html")

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            remaining = self.delay - (self.clock() - self._last_request)
            if remaining > 0:
                self.sleep(remaining)

    def _request(self, url: str) -> tuple[int | None, str | None]:
        """GET url politely with retries. Returns (last HTTP status or None, text or None)."""
        status: int | None = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                self.stats.retries += 1
            self._wait_turn()
            self._last_request = self.clock()
            self.stats.requests += 1
            try:
                response = self.session.get(url, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout):
                status = None
                self._backoff(attempt, None)
                continue
            status = response.status_code
            if status == 200:
                self.stats.bytes += len(response.content)
                return status, decode_html(response.content, response.headers.get("Content-Type"))
            if status not in config.RETRY_STATUSES:
                return status, None
            if not self._backoff(attempt, response.headers.get("Retry-After")):
                return status, None
        return status, None

    def _backoff(self, attempt: int, retry_after: str | None) -> bool:
        """Sleep before the next attempt. Returns False if the server asked us to wait too long."""
        if attempt >= self.max_retries:
            return True  # no next attempt; the loop ends
        wait = config.BACKOFF_BASE**attempt
        if retry_after is not None:
            try:
                asked = float(retry_after)
            except ValueError:
                asked = None  # an HTTP date: fall back to the backoff
            if asked is not None:
                if asked > config.MAX_RETRY_AFTER:
                    return False
                wait = max(wait, asked)
        self.sleep(wait)
        return True
