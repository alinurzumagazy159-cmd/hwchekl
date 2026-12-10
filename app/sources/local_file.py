from __future__ import annotations
import csv
import json
from pathlib import Path
from ..errors import SourceError
from ..models import Player
from .base import Source


def _read(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    rows: list[dict] = []
    if suffix == ".json":
        data = json.loads(text)
        if not isinstance(data, list):
            raise SourceError("JSON должен быть списком")
        for it in data:
            if isinstance(it, str):
                rows.append({"nick": it})
            elif isinstance(it, dict):
                rows.append(it)
    elif suffix == ".csv":
        dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
        rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
    else:  # txt: "ник;донат;режим"
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [x.strip() for x in line.replace("|", ";").split(";")]
            rows.append({"nick": parts[0],
                         "donate": parts[1] if len(parts) > 1 else None,
                         "mode": parts[2] if len(parts) > 2 else None})
    return rows


class LocalFileSource(Source):
    id = "local_file"
    name = "Локальный файл (.txt / .csv / .json)"
    description = ("Ваш собственный список (экспорт, выгрузка, собранные вручную данные). "
                   "Колонки: nick, donate, mode. Донат берётся из файла как есть.")
    provides_donate = True
    default_config = {"enabled": False, "path": ""}
    fields = [{"key": "path", "label": "Путь к файлу", "type": str, "hint": "C:\\data\\players.csv"}]

    def is_configured(self):
        p = str(self.cfg.get("path", "")).strip()
        if not p:
            return False, "не указан путь к файлу"
        if not Path(p).is_file():
            return False, "файл не найден"
        return True, ""

    def _rows(self):
        try:
            return _read(Path(self.cfg["path"]))
        except SourceError:
            raise
        except Exception as e:
            raise SourceError(f"не удалось прочитать файл ({e.__class__.__name__}: {e})")

    def list_donates(self):
        return sorted({str(r.get("donate")).strip() for r in self._rows() if r.get("donate")})

    def iter_players(self, donate, stop):
        for r in self._rows():
            if stop.is_set():
                return
            nick = str(r.get("nick") or "").strip()
            d = str(r.get("donate") or "").strip() or None
            if not nick or (donate and (d or "").lower() != donate.lower()):
                continue
            yield Player(nick=nick, donate=d, mode=(str(r.get("mode")).strip() or None) if r.get("mode") else None,
                         source=self.name)
