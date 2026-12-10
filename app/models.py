from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime


@dataclass
class Player:
    nick: str
    donate: str | None = None
    mode: str | None = None
    status: str = "Не удалось проверить"
    status_kind: str = "warn"  # ok | warn | fail
    source: str = ""
    found_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Player":
        keys = Player.__dataclass_fields__.keys()
        return Player(**{k: v for k, v in d.items() if k in keys})

    def line(self) -> str:
        return " | ".join([
            self.nick,
            self.donate or "донат не определён",
            self.mode or "режим неизвестен",
            self.status,
        ])
