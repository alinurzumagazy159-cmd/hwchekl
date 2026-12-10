from __future__ import annotations
import threading
from typing import Iterator
from ..models import Player


class Source:
    """Базовый класс источника данных. Наследуйтесь и положите модуль в app/sources/
    или в ~/.holyworld_nick_finder/plugins/ — источник подхватится автоматически."""

    id: str = ""
    name: str = ""
    description: str = ""
    provides_donate: bool = False        # умеет ли источник сообщать привилегию игрока
    default_config: dict = {}
    # поля для окна настроек: {"key","label","type": str|int|float|bool,"hint"}
    fields: list[dict] = []

    def __init__(self, cfg: dict, http):
        self.cfg = cfg or {}
        self.http = http

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("enabled", False))

    def is_configured(self) -> tuple[bool, str]:
        return True, ""

    def list_donates(self) -> list[str]:
        """Список привилегий, известных источнику (только реальные данные)."""
        return []

    def iter_players(self, donate: str | None, stop: threading.Event) -> Iterator[Player]:
        raise NotImplementedError
