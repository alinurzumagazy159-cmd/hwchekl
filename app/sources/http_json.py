from __future__ import annotations
from urllib.parse import quote
from ..errors import SourceError
from ..models import Player
from .base import Source


def dig(data, path: str):
    """Достаёт значение по пути вида 'data.players.0.nick'. Пустой путь — сам объект."""
    cur = data
    for part in [p for p in (path or "").split(".") if p]:
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
    return cur


class HttpJsonSource(Source):
    id = "http_json"
    name = "Публичный JSON-эндпоинт (настраиваемый)"
    description = ("Подключите любой ОТКРЫТЫЙ JSON-адрес (официальный API или публичную страницу-эндпоинт), "
                   "указав пути к полям. Адреса HolyWorld в программе не зашиты: "
                   "официального публичного API с привилегиями игроков найти не удалось.")
    provides_donate = True
    default_config = {
        "enabled": False, "url": "", "donate_param": "", "items_path": "",
        "nick_field": "nick", "donate_field": "donate", "mode_field": "",
        "catalog_url": "", "catalog_path": "", "static_donates": "",
        "page_param": "", "max_pages": 1,
    }
    fields = [
        {"key": "url", "label": "URL списка игроков", "type": str, "hint": "можно использовать {donate}"},
        {"key": "donate_param", "label": "Параметр фильтра по донату", "type": str, "hint": "например group (необязательно)"},
        {"key": "items_path", "label": "Путь к списку в JSON", "type": str, "hint": "например data.players (пусто = корень)"},
        {"key": "nick_field", "label": "Поле с ником", "type": str, "hint": "nick"},
        {"key": "donate_field", "label": "Поле с донатом", "type": str, "hint": "пусто, если фильтрует сам сервер"},
        {"key": "mode_field", "label": "Поле с режимом", "type": str, "hint": "необязательно"},
        {"key": "catalog_url", "label": "URL списка донатов", "type": str, "hint": "необязательно"},
        {"key": "catalog_path", "label": "Путь к списку донатов", "type": str, "hint": "необязательно"},
        {"key": "static_donates", "label": "Донаты вручную", "type": str, "hint": "через запятую, если API списка нет"},
        {"key": "page_param", "label": "Параметр страницы", "type": str, "hint": "например page (необязательно)"},
        {"key": "max_pages", "label": "Макс. страниц", "type": int, "hint": "1"},
    ]

    def is_configured(self):
        if not str(self.cfg.get("url", "")).strip():
            return False, "не указан URL (см. Настройки)"
        return True, ""

    def list_donates(self):
        out = [x.strip() for x in str(self.cfg.get("static_donates", "")).split(",") if x.strip()]
        url = str(self.cfg.get("catalog_url", "")).strip()
        if url:
            data = dig(self.http.get_json(url), self.cfg.get("catalog_path", ""))
            if not isinstance(data, list):
                raise SourceError("по catalog_path нет списка")
            for it in data:
                v = it if isinstance(it, str) else (it.get("name") if isinstance(it, dict) else None)
                if v and v not in out:
                    out.append(str(v))
        return out

    def iter_players(self, donate, stop):
        url_t = str(self.cfg["url"]).strip()
        pages = max(1, int(self.cfg.get("max_pages") or 1))
        page_param = str(self.cfg.get("page_param", "")).strip()
        dparam = str(self.cfg.get("donate_param", "")).strip()
        nick_f, donate_f = self.cfg.get("nick_field", "nick"), str(self.cfg.get("donate_field", "")).strip()
        mode_f = str(self.cfg.get("mode_field", "")).strip()
        for page in range(1, pages + 1):
            if stop.is_set():
                return
            params = {}
            if donate and dparam:
                params[dparam] = donate
            if page_param:
                params[page_param] = page
            url = url_t.replace("{donate}", quote(donate or ""))
            items = dig(self.http.get_json(url, params or None), self.cfg.get("items_path", ""))
            if not isinstance(items, list):
                raise SourceError("по items_path нет списка — проверьте настройки")
            if not items:
                return
            for it in items:
                nick = it if isinstance(it, str) else dig(it, nick_f)
                if not nick:
                    continue
                d = dig(it, donate_f) if (donate_f and isinstance(it, dict)) else None
                if donate:
                    if donate_f:
                        if str(d or "").lower() != donate.lower():
                            continue
                    elif dparam:
                        d = donate          # фильтрует сам сервер
                    else:
                        continue            # нечем подтвердить привилегию
                mode = dig(it, mode_f) if (mode_f and isinstance(it, dict)) else None
                yield Player(nick=str(nick), donate=str(d) if d else None,
                             mode=str(mode) if mode else None, source=self.name)
            if not page_param:
                return
