from __future__ import annotations
import math
import queue
import random
import time
from tkinter import filedialog
import customtkinter as ctk

from ..config import PLUGINS_DIR, load_settings, save_settings
from ..models import Player
from ..search import SearchEngine
from ..sources import LOAD_ERRORS, build_sources, discover
from ..storage import History, export_txt
from .theme import *

F = lambda size=13, bold=False: ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("HolyWorld Nick Finder")
        self.geometry("1120x740")
        self.minsize(760, 580)
        self.configure(fg_color=BG)

        self.source_classes = discover()
        self.settings = load_settings(self.source_classes)
        self.history = History()
        self.events: queue.Queue = queue.Queue()
        self.engine = SearchEngine(self.events)

        self.mode = 1
        self.searching = False
        self.pool: list[Player] = []
        self.cards: list[ctk.CTkFrame] = []
        self.shown: list[Player] = []
        self.catalog: list[str] = []
        self.session_count = 0
        self.compact = False
        self.stacked = False
        self.pulse_t = 0.0
        self.setting_widgets: dict = {}

        self._build()
        self._show_view("search")
        self._select_mode(1)
        self._check_sources_hint()
        self.bind("<Configure>", self._on_resize)
        self.after(100, self._poll)
        self.after(50, self._pulse)

    # ------------------------------------------------------------ каркас
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=0, width=210)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)
        self.logo = ctk.CTkLabel(self.sidebar, text="HOLYWORLD", font=F(20, True), text_color=CYAN)
        self.logo.pack(pady=(26, 0), padx=16, anchor="w")
        self.logo2 = ctk.CTkLabel(self.sidebar, text="Nick Finder", font=F(14, True), text_color=PURPLE)
        self.logo2.pack(pady=(0, 24), padx=16, anchor="w")

        self.nav = {}
        for key, icon, text in (("search", "🔎", "Поиск"), ("history", "🕘", "История"),
                                ("settings", "⚙", "Настройки")):
            b = ctk.CTkButton(self.sidebar, text=f"{icon}  {text}", anchor="w", height=42, corner_radius=12,
                              fg_color="transparent", hover_color=CARD_HOVER, text_color=TEXT, font=F(14, True),
                              command=lambda k=key: self._show_view(k))
            b.pack(fill="x", padx=12, pady=3)
            self.nav[key] = (b, icon, text)

        self.dot = ctk.CTkLabel(self.sidebar, text="●", font=F(16), text_color=MUTED)
        self.dot.pack(side="bottom", pady=16)
        self.side_counter = ctk.CTkLabel(self.sidebar, text="", font=F(12), text_color=MUTED, justify="left")
        self.side_counter.pack(side="bottom", padx=16, anchor="w")

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=16)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.views = {k: ctk.CTkFrame(self.content, fg_color="transparent") for k in ("search", "history", "settings")}
        for v in self.views.values():
            v.grid(row=0, column=0, sticky="nsew")
        self._build_search(self.views["search"])
        self._build_history(self.views["history"])
        self._build_settings(self.views["settings"])
        self._update_counters()

    def _show_view(self, name):
        self.views[name].tkraise()
        for k, (b, *_rest) in self.nav.items():
            b.configure(fg_color=PURPLE_DARK if k == name else "transparent",
                        border_width=1 if k == name else 0, border_color=PURPLE)
        if name == "history":
            self._refresh_history()

    # ------------------------------------------------------------ поиск
    def _card(self, parent, **kw):
        return ctk.CTkFrame(parent, fg_color=CARD, corner_radius=16, border_width=1, border_color=PURPLE_DIM, **kw)

    def _build_search(self, root):
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(root, text="Поиск ников HolyWorld", font=F(26, True), text_color=TEXT).grid(
            row=0, column=0, sticky="w", pady=(0, 10))

        self.modes_row = ctk.CTkFrame(root, fg_color="transparent")
        self.modes_row.grid(row=1, column=0, sticky="ew")
        self.mode_cards = {}
        for i, (num, title, desc) in enumerate((
                (1, "РЕЖИМ №1 · Рандомный донат", "Случайная привилегия из доступных источников → случайный ник."),
                (2, "РЕЖИМ №2 · Выбрать донат", "Выберите привилегию из списка и получите найденные ники."))):
            c = ctk.CTkFrame(self.modes_row, fg_color=CARD, corner_radius=16, border_width=2, border_color=PURPLE_DIM)
            ctk.CTkLabel(c, text=title, font=F(16, True), text_color=CYAN, anchor="w").pack(fill="x", padx=16, pady=(14, 2))
            ctk.CTkLabel(c, text=desc, font=F(12), text_color=MUTED, anchor="w", justify="left",
                         wraplength=360).pack(fill="x", padx=16, pady=(0, 14))
            for w in [c, *c.winfo_children()]:
                w.bind("<Button-1>", lambda e, n=num: self._select_mode(n))
                w.configure(cursor="hand2")
            self.mode_cards[num] = c
        self._layout_modes()

        panel = self._card(root)
        panel.grid(row=2, column=0, sticky="ew", pady=12)
        panel.grid_columnconfigure(0, weight=1)
        self.controls = ctk.CTkFrame(panel, fg_color="transparent")
        self.controls.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))

        self.combo = ctk.CTkComboBox(self.controls, values=["—"], width=240, height=38, state="readonly",
                                     fg_color=BG, border_color=PURPLE, button_color=PURPLE, button_hover_color=CYAN,
                                     dropdown_fg_color=CARD, dropdown_hover_color=PURPLE_DARK, text_color=TEXT)
        self.btn_refresh = self._btn(self.controls, "⟳ Обновить список", self._refresh_catalog, secondary=True, width=160)
        self.btn_start = self._btn(self.controls, "Начать поиск", self._on_start, width=170)
        self.btn_more = self._btn(self.controls, "Найти ещё", self._on_more, secondary=True, width=130)
        self.btn_stop = self._btn(self.controls, "■ Стоп", self._on_stop, danger=True, width=100)
        self.btn_save = self._btn(self.controls, "Сохранить в TXT", self._save_results, secondary=True, width=150)

        self.progress = ctk.CTkProgressBar(panel, mode="indeterminate", height=6, fg_color=BG,
                                           progress_color=CYAN, indeterminate_speed=1.2)
        self.progress.grid(row=1, column=0, sticky="ew", padx=14, pady=(6, 2))
        self.progress.set(0)
        self.status = ctk.CTkLabel(panel, text="Готов к поиску", font=F(12), text_color=MUTED, anchor="w",
                                   justify="left", wraplength=760)
        self.status.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 10))

        self.results = ctk.CTkScrollableFrame(root, fg_color="transparent", corner_radius=0,
                                              scrollbar_button_color=PURPLE_DARK, scrollbar_button_hover_color=PURPLE)
        self.results.grid(row=3, column=0, sticky="nsew")
        self.empty_lbl = ctk.CTkLabel(self.results, text="Результатов пока нет", font=F(14), text_color=MUTED)
        self.empty_lbl.pack(pady=40)

    def _btn(self, parent, text, cmd, secondary=False, danger=False, **kw):
        fg = "transparent" if secondary else (FAIL if danger else PURPLE)
        return ctk.CTkButton(parent, text=text, command=cmd, height=38, corner_radius=12, font=F(13, True),
                             fg_color=fg, hover_color=(CARD_HOVER if secondary else (CYAN if not danger else "#ef4444")),
                             text_color=(TEXT if secondary else "#0b0616"), border_width=1 if secondary else 0,
                             border_color=PURPLE, **kw)

    def _layout_modes(self):
        for c in self.mode_cards.values():
            c.grid_forget()
        self.modes_row.grid_columnconfigure((0, 1), weight=1)
        for i, c in self.mode_cards.items():
            if self.stacked:
                c.grid(row=i - 1, column=0, columnspan=2, sticky="ew", pady=4)
            else:
                c.grid(row=0, column=i - 1, sticky="nsew", padx=(0, 8) if i == 1 else (8, 0))

    def _select_mode(self, n):
        self.mode = n
        for k, c in self.mode_cards.items():
            self._animate_border(c, CYAN if k == n else PURPLE_DIM)
        for w in (self.combo, self.btn_refresh, self.btn_start, self.btn_more, self.btn_stop, self.btn_save):
            w.pack_forget()
        if n == 1:
            self.btn_start.configure(text="🎲 Найти случайный донат")
            self.btn_start.pack(side="left", padx=(0, 8), pady=3)
            self.btn_more.pack(side="left", padx=4, pady=3)
        else:
            self.btn_start.configure(text="Начать поиск")
            self.combo.pack(side="left", padx=(0, 8), pady=3)
            self.btn_refresh.pack(side="left", padx=4, pady=3)
            self.btn_start.pack(side="left", padx=4, pady=3)
            if not self.catalog:
                self._refresh_catalog()
        self.btn_stop.pack(side="left", padx=4, pady=3)
        self.btn_save.pack(side="right", pady=3)
        self._set_searching(self.searching)

    def _animate_border(self, widget, target, steps=8, i=0, start=None):
        try:
            start = start or widget.cget("border_color")
            if isinstance(start, (list, tuple)):
                start = start[-1]
            widget.configure(border_color=lerp(start, target, (i + 1) / steps))
            if i + 1 < steps:
                self.after(20, lambda: self._animate_border(widget, target, steps, i + 1, start))
        except Exception:
            pass

    def _set_searching(self, on: bool):
        self.searching = on
        self.btn_stop.configure(state="normal" if on else "disabled")
        self.btn_start.configure(state="disabled" if on else "normal")
        self.btn_more.configure(state="disabled" if on or not (self.pool or self.shown) else "normal")
        self.btn_refresh.configure(state="disabled" if on else "normal")
        if on:
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.set(0)

    def _notice(self, text, kind="warn"):
        self.status.configure(text=text, text_color={"ok": OK, "warn": WARN, "fail": FAIL, "info": MUTED}[kind])

    def _check_sources_hint(self):
        srcs = [s for s in build_sources(self.settings, None) if s.enabled and s.provides_donate]
        msg = []
        if not srcs:
            msg.append("Нет подключённого источника с данными о донатах — подключите его в «Настройки». "
                       "Без него программа не сможет подтвердить привилегии.")
        if LOAD_ERRORS:
            msg.append("Ошибки плагинов: " + "; ".join(LOAD_ERRORS))
        if msg:
            self._notice(" ".join(msg), "warn")

    # ---- запуск
    def _refresh_catalog(self):
        if self.engine.running:
            return
        self._notice("Загружаю список донатов…", "info")
        self.engine.load_catalog(self.settings)

    def _on_start(self):
        if self.searching or self.engine.running:
            return
        if self.mode == 2:
            donate = self.combo.get()
            if donate not in self.catalog:
                self._notice("Сначала выберите донат (при пустом списке — подключите источник в «Настройки»).", "warn")
                return
            self._clear_results()
            self._set_searching(True)
            self._notice(f"Ищу игроков с привилегией «{donate}»…", "info")
            self.engine.start(self.settings, donate=donate, limit=int(self.settings["max_results"]))
        else:
            self.pool = []
            self._set_searching(True)
            self._notice("Выбираю случайный донат…", "info")
            self.engine.start(self.settings, random_donate=True, limit=int(self.settings["random_pool"]))

    def _on_more(self):
        if self.mode == 1 and self.pool:
            self._show_player(self.pool.pop(random.randrange(len(self.pool))))
            self._notice(f"Осталось в запасе: {len(self.pool)}", "info")
            self._set_searching(False)
        elif self.mode == 1:
            self._on_start()

    def _on_stop(self):
        self.engine.stop()
        self._notice("Останавливаю поиск…", "info")

    # ---- события из потока
    def _poll(self):
        try:
            while True:
                ev = self.events.get_nowait()
                getattr(self, "_ev_" + ev[0])(*ev[1:])
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _ev_status(self, text):
        self._notice(text, "info")

    def _ev_donate(self, name):
        self._notice(f"Случайный донат: «{name}». Ищу игроков…", "info")

    def _ev_catalog(self, donates, errors):
        self.catalog = donates
        self.combo.configure(values=donates or ["—"])
        self.combo.set(donates[0] if donates else "—")
        if donates:
            self._notice(f"Доступно донатов: {len(donates)}", "ok")
        else:
            self._notice("Источники не вернули список донатов. " + "; ".join(errors[:3]) if errors else
                         "Нет данных о донатах: подключите источник в «Настройки».", "warn")

    def _ev_player(self, p: Player):
        if self.mode == 1 and self.searching:
            self.pool.append(p)
            self._notice(f"Собрано кандидатов: {len(self.pool)}", "info")
        else:
            self._show_player(p)

    def _ev_done(self, info):
        found, errs = info["found"], info["errors"]
        if self.mode == 1 and self.pool:
            self._show_player(self.pool.pop(random.randrange(len(self.pool))))
        self._set_searching(False)
        if info["reason"] == "no_sources":
            self._notice("Не включён ни один источник — включите его в «Настройки».", "warn")
        elif info["reason"] == "no_catalog":
            self._notice("Нет списка донатов: ни один источник его не предоставил. " + "; ".join(errs[:3]), "warn")
        elif found == 0:
            self._notice("Игроки с такой привилегией не найдены. " + "; ".join(errs[:3]), "warn")
        else:
            tail = f" Замечания: {'; '.join(errs[:3])}" if errs else ""
            self._notice(("Остановлено. " if info["stopped"] else "Готово. ") + f"Найдено: {found}." + tail,
                         "ok" if not errs else "warn")

    # ---- карточки результатов
    def _clear_results(self):
        for c in self.cards:
            c.destroy()
        self.cards.clear()
        self.shown.clear()
        self.empty_lbl.pack(pady=40)

    def _show_player(self, p: Player):
        if any(s.nick.lower() == p.nick.lower() for s in self.shown):
            return
        self.shown.append(p)
        if self.history.add(p):
            self.session_count += 1
        self._update_counters()
        self.empty_lbl.pack_forget()
        card = self._make_card(self.results, p)
        if self.cards:
            card.pack(fill="x", pady=5, padx=2, before=self.cards[0])
        else:
            card.pack(fill="x", pady=5, padx=2)
        self.cards.insert(0, card)
        self._fade_in(card)
        self.btn_more.configure(state="normal")

    def _make_card(self, parent, p: Player):
        card = ctk.CTkFrame(parent, fg_color=BG, corner_radius=14, border_width=1, border_color=PURPLE_DIM)
        card.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(top, text=p.nick, font=F(19, True), text_color=CYAN).pack(side="left")
        badge = p.donate or "донат не определён"
        ctk.CTkLabel(top, text=f"  {badge}  ", font=F(12, True), corner_radius=8,
                     fg_color=PURPLE_DARK if p.donate else CARD, text_color=TEXT).pack(side="left", padx=10)
        ctk.CTkLabel(card, text=f"Режим HolyWorld: {p.mode or 'неизвестен'}", font=F(12),
                     text_color=MUTED, anchor="w").grid(row=1, column=0, sticky="w", padx=14)
        ctk.CTkLabel(card, text=f"Статус: {p.status}", font=F(12), text_color=KIND_COLOR.get(p.status_kind, WARN),
                     anchor="w", justify="left", wraplength=560).grid(row=2, column=0, sticky="w", padx=14, pady=(0, 10))
        b = ctk.CTkButton(card, text="Копировать", width=110, height=34, corner_radius=10, font=F(12, True),
                          fg_color="transparent", border_width=1, border_color=CYAN, hover_color=CYAN_DARK,
                          text_color=CYAN)
        b.configure(command=lambda: self._copy(p.nick, b))
        b.grid(row=0, column=1, rowspan=3, padx=14)
        return card

    def _copy(self, nick, btn):
        self.clipboard_clear()
        self.clipboard_append(nick)
        self.update()
        btn.configure(text="✓ Скопировано")
        self.after(1200, lambda: btn.winfo_exists() and btn.configure(text="Копировать"))

    def _fade_in(self, card, steps=9, i=0):
        try:
            card.configure(fg_color=lerp(BG, CARD, i / steps), border_color=lerp(BG, PURPLE_DIM, i / steps))
            if i < steps:
                self.after(25, lambda: self._fade_in(card, steps, i + 1))
        except Exception:
            pass

    def _save_results(self):
        players = list(reversed(self.shown)) or self.history.items
        if not players:
            self._notice("Нет результатов для сохранения.", "warn")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Текст", "*.txt")],
                                            initialfile="holyworld_nicks.txt")
        if path:
            export_txt(path, players)
            self._notice(f"Сохранено: {path}", "ok")

    def _update_counters(self):
        self.side_counter.configure(text=f"Найдено за сессию: {self.session_count}\nВ истории: {len(self.history.items)}")

    # ------------------------------------------------------------ история
    def _build_history(self, root):
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(root, text="История найденных ников", font=F(26, True), text_color=TEXT).grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        bar = ctk.CTkFrame(root, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.hist_count = ctk.CTkLabel(bar, text="", font=F(14, True), text_color=PURPLE)
        self.hist_count.pack(side="left")
        self._btn(bar, "Очистить историю", self._clear_history, danger=True, width=170).pack(side="right", padx=(8, 0))
        self._btn(bar, "Сохранить в TXT", self._save_history, secondary=True, width=150).pack(side="right")
        self.hist_list = ctk.CTkScrollableFrame(root, fg_color="transparent", corner_radius=0,
                                                scrollbar_button_color=PURPLE_DARK)
        self.hist_list.grid(row=2, column=0, sticky="nsew")
        self.hist_cards: list = []

    def _refresh_history(self):
        for c in self.hist_cards:
            c.destroy()
        self.hist_cards = []
        self.hist_count.configure(text=f"Всего: {len(self.history.items)}")
        for p in self.history.items[:300]:
            c = self._make_card(self.hist_list, p)
            c.configure(fg_color=CARD)
            c.pack(fill="x", pady=4, padx=2)
            self.hist_cards.append(c)

    def _clear_history(self):
        self.history.clear()
        self.session_count = 0
        self._update_counters()
        self._refresh_history()

    def _save_history(self):
        if not self.history.items:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Текст", "*.txt")],
                                            initialfile="holyworld_history.txt")
        if path:
            export_txt(path, self.history.items)

    # ------------------------------------------------------------ настройки
    def _build_settings(self, root):
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(root, text="Настройки", font=F(26, True), text_color=TEXT).grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        sc = ctk.CTkScrollableFrame(root, fg_color="transparent", corner_radius=0, scrollbar_button_color=PURPLE_DARK)
        sc.grid(row=1, column=0, sticky="nsew")
        sc.grid_columnconfigure(0, weight=1)

        g = self._card(sc)
        g.pack(fill="x", pady=6)
        ctk.CTkLabel(g, text="Общие", font=F(16, True), text_color=CYAN).pack(anchor="w", padx=16, pady=(12, 4))
        for key, label, typ, hint in (
                ("delay", "Пауза между запросами, сек", float, "не меньше 0.5"),
                ("timeout", "Таймаут запроса, сек", int, ""),
                ("max_results", "Лимит результатов (режим №2)", int, ""),
                ("random_pool", "Размер выборки (режим №1)", int, ""),
                ("verify_mojang", "Проверять аккаунт через API Mojang", bool, ""),
                ("show_unverified", "Показывать ники без данных о донате", bool, "в поиске по донату они будут «не проверены»")):
            self._field(g, None, key, label, typ, self.settings[key], hint)

        for cls in self.source_classes:
            cfg = self.settings["sources"][cls.id]
            f = self._card(sc)
            f.pack(fill="x", pady=6)
            ctk.CTkLabel(f, text=cls.name, font=F(16, True), text_color=CYAN).pack(anchor="w", padx=16, pady=(12, 0))
            ctk.CTkLabel(f, text=cls.description, font=F(12), text_color=MUTED, wraplength=700, justify="left",
                         anchor="w").pack(anchor="w", padx=16, pady=(0, 6))
            self._field(f, cls.id, "enabled", "Включить источник", bool, cfg.get("enabled", False), "")
            for fld in cls.fields:
                self._field(f, cls.id, fld["key"], fld["label"], fld["type"], cfg.get(fld["key"], ""), fld.get("hint", ""))

        ctk.CTkLabel(sc, text=f"Свои источники: положите .py-модуль с классом Source в\n{PLUGINS_DIR}",
                     font=F(12), text_color=MUTED, justify="left").pack(anchor="w", padx=6, pady=8)
        row = ctk.CTkFrame(sc, fg_color="transparent")
        row.pack(fill="x", pady=(4, 20))
        self._btn(row, "Сохранить настройки", self._save_settings, width=200).pack(side="left", padx=4)
        self.settings_msg = ctk.CTkLabel(row, text="", font=F(12), text_color=OK)
        self.settings_msg.pack(side="left", padx=12)

    def _field(self, parent, scope, key, label, typ, value, hint):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=3)
        ctk.CTkLabel(row, text=label, font=F(13), text_color=TEXT, width=260, anchor="w").pack(side="left")
        if typ is bool:
            w = ctk.CTkSwitch(row, text="", progress_color=CYAN, button_color=PURPLE, fg_color=PURPLE_DARK)
            w.select() if value else w.deselect()
            w.pack(side="left")
        else:
            w = ctk.CTkEntry(row, fg_color=BG, border_color=PURPLE_DIM, text_color=TEXT, height=32,
                             placeholder_text=hint or None)
            w.insert(0, str(value if value is not None else ""))
            w.pack(side="left", fill="x", expand=True)
        self.setting_widgets[(scope, key)] = (typ, w)

    def _save_settings(self):
        try:
            for (scope, key), (typ, w) in self.setting_widgets.items():
                if typ is bool:
                    v = bool(w.get())
                elif typ is int:
                    v = int(w.get().strip() or 0)
                elif typ is float:
                    v = float(w.get().strip().replace(",", ".") or 0)
                else:
                    v = w.get().strip()
                (self.settings if scope is None else self.settings["sources"][scope])[key] = v
        except ValueError:
            self.settings_msg.configure(text="Ошибка: в числовое поле введено не число", text_color=FAIL)
            return
        self.settings["delay"] = max(0.5, self.settings["delay"])
        save_settings(self.settings)
        self.catalog = []
        self.settings_msg.configure(text="Сохранено ✓", text_color=OK)
        self._check_sources_hint()

    # ------------------------------------------------------------ анимации / адаптивность
    def _pulse(self):
        self.pulse_t += 0.12
        if self.searching:
            self.dot.configure(text_color=lerp(PURPLE, CYAN, (math.sin(self.pulse_t) + 1) / 2))
        else:
            self.dot.configure(text_color=MUTED)
        self.after(50, self._pulse)

    def _on_resize(self, e):
        if e.widget is not self:
            return
        compact = e.width < 900
        if compact != self.compact:
            self.compact = compact
            self.sidebar.configure(width=64 if compact else 210)
            for b, icon, text in self.nav.values():
                b.configure(text=icon if compact else f"{icon}  {text}")
            for w in (self.logo, self.logo2, self.side_counter):
                (w.pack_forget() if compact else None)
            if not compact:
                self.side_counter.pack_forget()
                self.logo.pack(pady=(26, 0), padx=16, anchor="w", before=self.nav["search"][0])
                self.logo2.pack(pady=(0, 24), padx=16, anchor="w", before=self.nav["search"][0])
                self.side_counter.pack(side="bottom", padx=16, anchor="w")
        stacked = e.width < 820
        if stacked != self.stacked:
            self.stacked = stacked
            self._layout_modes()
        self.status.configure(wraplength=max(300, e.width - (110 if compact else 330)))
