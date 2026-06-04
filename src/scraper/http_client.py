from __future__ import annotations

import time
from typing import Any

import requests

from src.config import ScraperConfig
from src.models import FetchedPage
from src.utils.run_logger import RunLogger


class HttpClient:
    def __init__(self, config: ScraperConfig, logger: RunLogger | None = None) -> None:
        self._config = config
        self._logger = logger
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": config.user_agent})

    def fetch(self, url: str) -> FetchedPage:
        last_error: requests.RequestException | None = None
        for attempt in range(1, self._config.max_retries + 1):
            try:
                response = self._session.get(url, timeout=self._config.request_timeout_seconds)
                response.raise_for_status()
                time.sleep(self._config.request_delay_seconds)
                return FetchedPage(
                    url=url,
                    final_url=response.url,
                    status_code=response.status_code,
                    html=response.text,
                )
            except requests.RequestException as error:
                last_error = error
                if self._logger:
                    self._logger.warning(
                        "fetch_failed",
                        url=url,
                        attempt=attempt,
                        max_retries=self._config.max_retries,
                        error=str(error),
                    )
                if attempt < self._config.max_retries:
                    time.sleep(self._backoff_seconds(attempt))
        assert last_error is not None
        raise last_error

    def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
        log_fields: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, self._config.max_retries + 1):
            try:
                response = self._session.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self._config.request_timeout_seconds,
                )
                response.raise_for_status()
                body = response.json()
                time.sleep(self._config.request_delay_seconds)
                return body if isinstance(body, dict) else {}
            except (requests.RequestException, ValueError) as error:
                last_error = error
                if self._logger:
                    self._logger.warning(
                        "post_json_failed",
                        url=url,
                        attempt=attempt,
                        max_retries=self._config.max_retries,
                        error=str(error),
                        **(log_fields or {}),
                    )
                if attempt < self._config.max_retries:
                    time.sleep(self._backoff_seconds(attempt))
        assert last_error is not None
        raise last_error

    def _backoff_seconds(self, attempt: int) -> float:
        return min(30.0, self._config.request_delay_seconds * (2 ** (attempt - 1)))
