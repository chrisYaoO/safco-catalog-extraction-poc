from __future__ import annotations

import time

import requests

from src.config import ScraperConfig
from src.models import FetchedPage


class HttpClient:
    def __init__(self, config: ScraperConfig) -> None:
        self._config = config
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": config.user_agent})

    def fetch(self, url: str) -> FetchedPage:
        response = self._session.get(url, timeout=30)
        response.raise_for_status()
        time.sleep(self._config.request_delay_seconds)
        return FetchedPage(
            url=url,
            final_url=response.url,
            status_code=response.status_code,
            html=response.text,
        )
