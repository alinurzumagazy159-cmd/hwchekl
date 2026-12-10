from __future__ import annotations
import copy
import queue
import random
import threading
from .errors import SourceError, Stopped
from .http_client import HttpClient
from .models import Player
from .sources import build_sources

MOJANG_URL = "https://api.mojang.com/users/profiles/minecraft/{nick}"


def mojang_exists(http: HttpClient, nick: str):
    """True/False — аккаунт есть/нет; None — Mojang не ответил."""
    try:
        r = http.get(MOJANG_URL.format(nick=nick))
    except SourceError:
        return None
    if r.status_code == 200:
        return True
    if r.status_code in (204, 404):
        return False
    return None


class SearchEngine:
    """Фоновый поиск. Результаты уходят в очередь событий:
    ("status", text) ("donate", name) ("player", Player) ("catalog", list, errors) ("done", info)"""

    def __init__(self, events: queue.Queue):
        self.events = events
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def stop(self):
        self.stop_event.set()

    def _emit(self, *msg):
        self.events.put(msg)

    def _http(self, settings):
        return HttpClient(float(settings["timeout"]), float(settings["delay"]), self.stop_event)

    def start(self, settings, donate=None, random_donate=False, limit=50):
        if self.running:
            return
        self.stop_event.clear()
        self.thread = threading.Thread(
            target=self._run, args=(copy.deepcopy(settings), donate, random_donate, limit), daemon=True)
        self.thread.start()

    def load_catalog(self, settings):
        if self.running:
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._catalog_job, args=(copy.deepcopy(settings),), daemon=True)
        self.thread.start()

    # ---- внутреннее ----
    def _active(self, settings):
        return [s for s in build_sources(settings, self._http(settings)) if s.enabled]

    def _collect_catalog(self, sources):
        donates, errors = set(), []
        for s in sources:
            if not s.provides_donate:
                continue
            ok, msg = s.is_configured()
            if not ok:
                errors.append(f"{s.name}: {msg}")
                continue
            try:
                donates.update(s.list_donates())
            except SourceError as e:
                errors.append(f"{s.name}: {e}")
            except Stopped:
                break
            except Exception as e:
                errors.append(f"{s.name}: {e.__class__.__name__}: {e}")
        return sorted(donates), errors

    def _catalog_job(self, settings):
        sources = self._active(settings)
        donates, errors = self._collect_catalog(sources)
        self._emit("catalog", donates, errors)

    def _finalize(self, p: Player, src, http, verify: bool):
        if p.donate and src.provides_donate:
            p.status, p.status_kind = "Донат подтверждён источником", "ok"
        else:
            p.donate = None
            p.status, p.status_kind = "Не удалось проверить", "warn"
        if verify:
            res = mojang_exists(http, p.nick)
            tail = {True: "аккаунт Mojang найден", False: "аккаунт Mojang не найден",
                    None: "Mojang не ответил"}[res]
            p.status += f" · {tail}"
            if res is False:
                p.status_kind = "fail"

    def _run(self, settings, donate, random_donate, limit):
        http = self._http(settings)
        errors: list[str] = []
        found, reason = 0, "finished"
        try:
            sources = [s for s in build_sources(settings, http) if s.enabled]
            if not sources:
                reason = "no_sources"
                return
            if random_donate:
                self._emit("status", "Загружаю список донатов…")
                catalog, errs = self._collect_catalog(sources)
                errors += errs
                if not catalog:
                    reason = "no_catalog"
                    return
                donate = random.choice(catalog)
                self._emit("donate", donate)
            seen: set[str] = set()
            for s in sources:
                if self.stop_event.is_set():
                    break
                ok, msg = s.is_configured()
                if not ok:
                    errors.append(f"{s.name}: {msg}")
                    continue
                if donate and not s.provides_donate and not settings["show_unverified"]:
                    errors.append(f"{s.name}: не сообщает донат — пропущен")
                    continue
                self._emit("status", f"Источник: {s.name}")
                try:
                    for p in s.iter_players(donate if s.provides_donate else None, self.stop_event):
                        key = p.nick.lower()
                        if key in seen:
                            continue
                        seen.add(key)
                        self._finalize(p, s, http, bool(settings["verify_mojang"]))
                        found += 1
                        self._emit("player", p)
                        if found >= limit:
                            break
                except SourceError as e:
                    errors.append(f"{s.name}: {e}")
                except Stopped:
                    raise
                except Exception as e:
                    errors.append(f"{s.name}: {e.__class__.__name__}: {e}")
                if found >= limit:
                    break
        except Stopped:
            pass
        finally:
            self._emit("done", {"found": found, "donate": donate, "errors": errors,
                                "reason": reason, "stopped": self.stop_event.is_set()})
