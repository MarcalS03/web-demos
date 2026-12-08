"""The polite fetcher: robots.txt, delays, retries, backoff and the cache, all without a network."""

from __future__ import annotations

import pytest
import requests

from helpers import FakeResponse, make_fetcher
from shelfwatch import config
from shelfwatch.fetch import Fetcher, RobotsUnavailable

BASE = "https://books.toscrape.com/"
PAGE = "https://books.toscrape.com/catalogue/page-1.html"


def ready(routes: dict, robots=None, **kwargs):
    fetcher, session, clock = make_fetcher(routes, robots=robots, **kwargs)
    fetcher.load_robots(BASE)
    clock.sleeps.clear()
    return fetcher, session, clock


# ---------- robots.txt ----------


def test_missing_robots_txt_allows_everything():
    fetcher, _, _ = ready({PAGE: "<html>ok</html>"})
    assert fetcher.allowed(PAGE)
    assert fetcher.stats.robots == "no robots.txt (HTTP 404): nothing disallowed"
    assert fetcher.get(PAGE) == "<html>ok</html>"


def test_disallowed_pages_are_skipped_and_never_requested():
    robots = "User-agent: *\nDisallow: /catalogue/\n"
    fetcher, session, _ = ready({PAGE: "<html>ok</html>"}, robots=robots)
    assert fetcher.get(PAGE) is None
    assert fetcher.stats.blocked_by_robots == [PAGE]
    assert PAGE not in session.calls


def test_crawl_delay_slows_the_fetcher_down():
    fetcher, _, _ = ready({}, robots="User-agent: *\nCrawl-delay: 3\n")
    assert fetcher.delay == 3.0
    assert "robots.txt found and followed" in fetcher.stats.robots


@pytest.mark.parametrize("status", [500, 503])
def test_unreadable_robots_txt_stops_the_crawl(status):
    fetcher, _, _ = make_fetcher({}, robots=FakeResponse(status), max_retries=0)
    with pytest.raises(RobotsUnavailable):
        fetcher.load_robots(BASE)


def test_fetching_before_reading_robots_is_an_error():
    fetcher, _, _ = make_fetcher({PAGE: "x"})
    with pytest.raises(RuntimeError):
        fetcher.get(PAGE)


# ---------- politeness ----------


def test_user_agent_is_generic():
    fetcher, session, _ = make_fetcher({})
    assert session.headers["User-Agent"] == config.USER_AGENT
    assert "@" not in config.USER_AGENT
    assert fetcher.user_agent == config.USER_AGENT


def test_requests_are_spaced_by_the_delay():
    pages = {f"{BASE}p{i}.html": "x" for i in range(3)}
    fetcher, _, clock = ready(pages, delay=1.5)
    for url in pages:
        fetcher.get(url)
    # The first page waits for the gap after robots.txt, then each page waits its turn.
    assert clock.sleeps == [1.5, 1.5, 1.5]


def test_delay_has_a_floor():
    assert Fetcher(delay=0.0).delay == config.MIN_DELAY


# ---------- retries ----------


def test_server_errors_are_retried_with_exponential_backoff():
    fetcher, session, clock = ready({PAGE: [FakeResponse(503), FakeResponse(502), "<html>ok</html>"]}, delay=0.5)
    assert fetcher.get(PAGE) == "<html>ok</html>"
    assert session.calls.count(PAGE) == 3
    assert fetcher.stats.retries == 2
    # 0.5 s polite gap, then backoff of 1 s and 2 s (the gap is already covered by then).
    assert clock.sleeps == [0.5, 1.0, 2.0]


def test_retry_after_header_is_honoured():
    fetcher, _, clock = ready({PAGE: [FakeResponse(429, headers={"Retry-After": "7"}), "ok"]})
    assert fetcher.get(PAGE) == "ok"
    assert 7.0 in clock.sleeps


def test_a_very_long_retry_after_gives_up_instead_of_waiting():
    fetcher, session, clock = ready({PAGE: FakeResponse(429, headers={"Retry-After": "3600"})})
    assert fetcher.get(PAGE) is None
    assert session.calls.count(PAGE) == 1
    assert max(clock.sleeps) < 3600
    assert fetcher.stats.failures == [{"url": PAGE, "status": 429}]


def test_not_found_is_not_retried():
    fetcher, session, _ = ready({})
    assert fetcher.get(PAGE) is None
    assert session.calls.count(PAGE) == 1
    assert fetcher.stats.failures == [{"url": PAGE, "status": 404}]


def test_connection_errors_give_up_after_max_retries():
    fetcher, session, _ = ready({PAGE: requests.ConnectionError("down")}, max_retries=2)
    assert fetcher.get(PAGE) is None
    assert session.calls.count(PAGE) == 3
    assert fetcher.stats.retries == 2
    assert fetcher.stats.failures == [{"url": PAGE, "status": None}]


def test_timeouts_are_retried():
    fetcher, _, _ = ready({PAGE: [requests.Timeout("slow"), "ok"]})
    assert fetcher.get(PAGE) == "ok"


# ---------- cache ----------


def test_cache_means_a_rerun_sends_no_requests(tmp_path):
    first, session, _ = ready({PAGE: "<html>£1</html>"}, cache_dir=tmp_path)
    assert first.get(PAGE) == "<html>£1</html>"
    assert session.calls.count(PAGE) == 1

    second, session2, _ = ready({}, cache_dir=tmp_path)
    assert second.get(PAGE) == "<html>£1</html>"
    assert PAGE not in session2.calls
    assert second.stats.cache_hits == 1


def test_failed_pages_are_not_cached(tmp_path):
    fetcher, _, _ = ready({}, cache_dir=tmp_path)
    assert fetcher.get(PAGE) is None
    assert list(tmp_path.iterdir()) == []
