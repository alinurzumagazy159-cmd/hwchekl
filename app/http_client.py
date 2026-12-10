from __future__ import annotations
import threading
import time
import requests
from .errors import SourceError, Stopped


class HttpClient:
    """GET-клиент с паузами между запросами. Авторизацию, CAPTCHA и лимиты НЕ обходит."""

    def __init__(self, timeout: float, delay: float, stop: threading.Event):
        self.timeout, self.delay, self.stop = timeout, delay, stop
        self._last = 0.0
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "HolyWorldNickFinder/1.0 (public data client)"

    def _throttle(self):
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0 and self.stop.wait(wait):
            raise Stopped()
        if self.stop.is_set():
            raise Stopped()
        self._last = time.monotonic()

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        for attempt in (0, 1):
            self._throttle()
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as e:
                raise SourceError(f"сетевая ошибка ({e.__class__.__name__})")
            if r.status_code == 429 and attempt == 0:
                try:
                    pause = min(float(r.headers.get("Retry-After", "5")), 30)
                except ValueError:
                    pause = 5
                if self.stop.wait(pause):
                    raise Stopped()
                continue
            if r.status_code == 429:
                raise SourceError("превышен лимит запросов (429)")
            if r.status_code in (401, 403):
                raise SourceError(f"доступ закрыт ({r.status_code}): нужна авторизация — источник пропущен")
            return r
        raise SourceError("не удалось получить ответ")

    def get_json(self, url: str, params: dict | None = None):
        r = self.get(url, params)
        if r.status_code != 200:
            raise SourceError(f"HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError:
            raise SourceError("ответ не JSON (возможно, страница-заглушка, JS-приложение или CAPTCHA)")
