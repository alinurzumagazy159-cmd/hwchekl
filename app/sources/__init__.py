from __future__ import annotations
import importlib
import importlib.util
import inspect
import pkgutil
from ..config import PLUGINS_DIR
from .base import Source

LOAD_ERRORS: list[str] = []


def _classes_in(mod):
    return [c for _, c in inspect.getmembers(mod, inspect.isclass)
            if issubclass(c, Source) and c is not Source and c.id and c.__module__ == mod.__name__]


def discover() -> list[type]:
    classes: list[type] = []
    for m in pkgutil.iter_modules(__path__):
        if m.name != "base":
            classes += _classes_in(importlib.import_module(f"{__name__}.{m.name}"))
    if PLUGINS_DIR.is_dir():
        for f in sorted(PLUGINS_DIR.glob("*.py")):
            try:
                spec = importlib.util.spec_from_file_location(f"hw_plugin_{f.stem}", f)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                classes += _classes_in(mod)
            except Exception as e:  # плагин не должен ронять приложение
                LOAD_ERRORS.append(f"{f.name}: {e}")
    seen, out = set(), []
    for c in classes:
        if c.id not in seen:
            seen.add(c.id)
            out.append(c)
    return out


def build_sources(settings: dict, http) -> list[Source]:
    return [c(settings["sources"].get(c.id, {}), http) for c in discover()]
