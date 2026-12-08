"""Test helpers: saved pages, a fake HTTP session and a fake clock, so no test touches the network."""

from __future__ import annotations

from pathlib import Path

from shelfwatch.fetch import Fetcher

PROJECT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class FakeResponse:
    def __init__(self, status_code: int = 200, body: str | bytes = "", headers: dict | None = None):
        self.status_code = status_code
        self.content = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = {"Content-Type": "text/html"} | (headers or {})


class FakeSession:
    """Answers GETs from a dict of url -> response (or list of responses, used in turn).

    A value can also be an exception instance, which is raised. Unknown URLs get a 404.
    """

    def __init__(self, routes: dict):
        self.routes = {url: list(value) if isinstance(value, list) else [value] for url, value in routes.items()}
        self.headers: dict[str, str] = {}
        self.calls: list[str] = []

    def get(self, url: str, timeout: float | None = None):
        self.calls.append(url)
        queue = self.routes.get(url)
        if not queue:
            return FakeResponse(404, "not found")
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, FakeResponse):
            return answer
        return FakeResponse(200, answer)


class FakeClock:
    """A clock that only moves when the code sleeps, so delays can be checked exactly."""

    def __init__(self):
        self.now = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(round(seconds, 3))
        self.now += seconds


def make_fetcher(
    routes: dict, robots: str | FakeResponse | None = None, **kwargs
) -> tuple[Fetcher, FakeSession, FakeClock]:
    """A Fetcher over a FakeSession; robots.txt is a 404 (allow all) unless given."""
    routes = dict(routes)
    robots_url = "https://books.toscrape.com/robots.txt"
    if robots is not None:
        routes[robots_url] = robots
    session = FakeSession(routes)
    clock = FakeClock()
    fetcher = Fetcher(session=session, sleep=clock.sleep, clock=clock, **kwargs)
    return fetcher, session, clock


def read_fixture(name: str) -> str:
    return (FIXTURES / name).read_bytes().decode("utf-8")
