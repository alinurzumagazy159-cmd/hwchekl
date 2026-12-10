from __future__ import annotations
import copy
import json
from pathlib import Path

APP_DIR = Path.home() / ".holyworld_nick_finder"
PLUGINS_DIR = APP_DIR / "plugins"
SETTINGS_FILE = APP_DIR / "settings.json"
HISTORY_FILE = APP_DIR / "history.json"

DEFAULTS = {
    "delay": 1.0,            # пауза между запросами, сек
    "timeout": 10,           # таймаут запроса, сек
    "max_results": 50,       # лимит игроков в режиме №2
    "random_pool": 25,       # сколько игроков собрать в режиме №1
    "verify_mojang": True,   # проверять существование аккаунта через API Mojang
    "show_unverified": False,  # показывать ники из источников без данных о донате
    "sources": {},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings(source_classes) -> dict:
    saved = {}
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    defaults = copy.deepcopy(DEFAULTS)
    for cls in source_classes:
        defaults["sources"][cls.id] = {"enabled": False, **cls.default_config}
    return _merge(defaults, saved)


def save_settings(settings: dict) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
