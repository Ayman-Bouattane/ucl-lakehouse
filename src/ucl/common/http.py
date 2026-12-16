"""Shared HTTP session: identifies the project, retries transient failures."""

from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "ucl-lakehouse/0.1 (portfolio data project)"


def make_session(retries: int = 5) -> requests.Session:
    """Session with exponential-backoff retries on connection errors, 429 and 5xx."""
    retry = Retry(
        total=retries,
        connect=retries,
        read=3,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD"),
    )
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=16)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    return s


SESSION = make_session()


def get(url: str, *, params: dict | None = None, timeout: int = 60, stream: bool = False) -> requests.Response:
    r = SESSION.get(url, params=params, timeout=timeout, stream=stream)
    r.raise_for_status()
    return r
