from __future__ import annotations
import json
from pathlib import Path
from .config import APP_DIR, HISTORY_FILE
from .models import Player


class History:
    def __init__(self):
        self.items: list[Player] = []
        self._keys: set[str] = set()
        self.load()

    def load(self):
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            self.items = [Player.from_dict(d) for d in data]
        except (OSError, ValueError, TypeError):
            self.items = []
        self._keys = {p.nick.lower() for p in self.items}

    def save(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY_FILE.write_text(
            json.dumps([p.to_dict() for p in self.items], ensure_ascii=False, indent=2),
            encoding="utf-8")

    def add(self, p: Player) -> bool:
        """False, если такой ник уже есть в истории (защита от дублей)."""
        k = p.nick.lower()
        if k in self._keys:
            return False
        self._keys.add(k)
        self.items.insert(0, p)
        self.save()
        return True

    def has(self, nick: str) -> bool:
        return nick.lower() in self._keys

    def clear(self):
        self.items.clear()
        self._keys.clear()
        self.save()


def export_txt(path: str | Path, players: list[Player]) -> None:
    lines = ["# HolyWorld Nick Finder", "# ник | донат | режим | статус", ""]
    lines += [p.line() for p in players]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
