from __future__ import annotations
import re
from ..errors import SourceError
from ..models import Player
from .base import Source

NICK_RE = re.compile(r"^[A-Za-z0-9_]{3,16}$")


class ServerPingSource(Source):
    id = "server_ping"
    name = "Онлайн сервера (Server List Ping)"
    description = ("Публичный пинг сервера: берёт ники из sample-списка онлайна. "
                   "Привилегии НЕ сообщает; многие крупные серверы прячут или урезают список.")
    provides_donate = False
    default_config = {"enabled": True, "host": "mc.holyworld.ru", "port": 25565}
    fields = [
        {"key": "host", "label": "Адрес сервера", "type": str, "hint": "например mc.holyworld.ru"},
        {"key": "port", "label": "Порт", "type": int, "hint": "обычно 25565"},
    ]

    def iter_players(self, donate, stop):
        try:
            from mcstatus import JavaServer
        except ImportError:
            raise SourceError("не установлен пакет mcstatus (pip install mcstatus)")
        host = str(self.cfg.get("host", "")).strip()
        if not host:
            raise SourceError("не указан адрес сервера")
        try:
            status = JavaServer(host, int(self.cfg.get("port", 25565)),
                                timeout=self.http.timeout).status()
        except Exception as e:
            raise SourceError(f"сервер не ответил ({e.__class__.__name__})")
        sample = status.players.sample or []
        if not sample:
            raise SourceError("сервер не отдаёт список игроков (sample пуст)")
        for p in sample:
            if stop.is_set():
                return
            if NICK_RE.match(p.name or ""):
                yield Player(nick=p.name, source=self.name)
