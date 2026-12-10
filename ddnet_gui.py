import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

# ==============================================================================
# НАСТРОЙКИ ПО УМОЛЧАНИЮ
# ==============================================================================
DEFAULT_GITHUB_URL = (
    "https://raw.githubusercontent.com/5opka-boss/map_rating_ddnet/main/maps_rating.json"
)
RATING_FILENAME = "maps_rating.json"
CONFIG_FILENAME = "ddnet_planner_config.json"

MANUAL_REFRESH_COOLDOWN = 60     # секунд между ручными обновлениями с GitHub
PLAYER_CACHE_TTL = 300           # 5 минут кэш профилей в памяти сессии
DEFAULT_TTL_HOURS = 24           # автообновление JSON раз в 24 часа

ALL_CATEGORIES = [
    "Novice", "Moderate", "Brutal", "Insane", "Dummy",
    "DDmaX.Easy", "DDmaX.Next", "DDmaX.Pro", "DDmaX.Nut",
    "Oldschool", "Solo", "Race", "Event", "Fun",
]

MECHANICS_INFO = [
    ("rifle", "Laser / Rifle"),
    ("grenade", "Grenade"),
    ("shotgun", "Shotgun"),
    ("jetpack", "Jetpack"),
    ("walljump", "Walljump"),
    ("dragger", "Dragger"),
    ("dfreeze", "Deep Freeze"),
    ("ehook", "Endless Hook"),
    ("tele_laser", "Tele-Laser"),
    ("tele_gun", "Tele-Gun"),
    ("tele_grenade", "Tele-Grenade"),
    ("ninja", "Ninja"),
    ("plasma", "Plasma"),
    ("solo_part", "Solo-части"),
    ("oldlaser", "Oldschool Laser"),
    ("crazy_shotgun", "Crazy Shotgun"),
    ("tune", "Tune-зоны"),
]
MECHANIC_LABELS = dict(MECHANICS_INFO)

# Пресеты сортировки: (название, (w_skill, w_time, alpha_median) или None)
SORT_PRESETS = {
    "Баланс: Профит (очки / скилл+время)": (1.0, 1.0, 0.6),
    "Спид-гринд (быстрее добить очки)": (0.4, 1.8, 0.5),
    "Чилл-гринд (проще, пусть и дольше)": (1.8, 0.3, 0.7),
    "Очки в час (макс. pts/час)": None,
    "Лёгкие и быстрые (минимум усилий)": (1.0, 1.0, 0.6),
    "От самых лёгких (медиана скилла)": (1.0, 0.0, 1.0),
    "От самых лёгких (порог входа)": (1.0, 0.0, 0.0),
    "Сначала жирные (больше очков за карту)": None,
    "Сначала новые карты (по дате релиза)": None,
    "Свой баланс (по слайдерам)": None,
}


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent

    test_file = base / ".write_test_tmp"
    try:
        test_file.touch()
        test_file.unlink()
        return base
    except OSError:
        fallback = Path.home() / ".ddnet_planner"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def format_duration(sec: float) -> str:
    sec = max(0, int(round(sec)))
    h, rem = divmod(sec, 3600)
    m, _ = divmod(rem, 60)
    if h > 0:
        return f"{h}ч {m:02d}м"
    return f"{m}м"


def format_age(seconds: float) -> str:
    if seconds < 60:
        return "только что"
    if seconds < 3600:
        return f"{int(seconds // 60)} мин назад"
    if seconds < 86400:
        return f"{int(seconds // 3600)} ч назад"
    return f"{int(seconds // 86400)} дн назад"


class DDNetPlannerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("DDNet Route & Difficulty Planner")
        self.geometry("1380x850")
        self.minsize(1140, 700)

        self.app_dir = get_app_dir()
        self.rating_path = self.app_dir / RATING_FILENAME
        self.config_path = self.app_dir / CONFIG_FILENAME

        self.all_maps: list[dict] = []
        self.player_cache: dict[str, tuple[float, int, set[str]]] = {}
        self.last_manual_refresh: float = 0.0
        self.last_route_maps: list[dict] = []
        self.displayed_rows: list[dict] = []
        self.col_sort_reverse: dict[str, bool] = {}
        self.is_busy: bool = False
        self._reapply_job = None
        self._updating_sliders = False

        self.config_data = self._load_config()

        self._build_ui()
        self._load_initial_rating()
        self._tick_cooldown()

    # ------------------------------------------------------------------
    # Конфиг
    # ------------------------------------------------------------------
    def _load_config(self) -> dict:
        default = {
            "nick1": "",
            "nick2": "",
            "target1": "10000",
            "target2": "",
            "github_url": DEFAULT_GITHUB_URL,
            "ttl_hours": DEFAULT_TTL_HOURS,
        }
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                default.update(loaded)
            except Exception:
                pass
        return default

    def _save_config(self):
        self.config_data["nick1"] = self.nick1_var.get().strip()
        self.config_data["nick2"] = self.nick2_var.get().strip()
        self.config_data["target1"] = self.target1_var.get().strip()
        self.config_data["target2"] = self.target2_var.get().strip()
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # === ЛЕВАЯ ПАНЕЛЬ ===
        sidebar = ctk.CTkFrame(self, width=380, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 2), pady=0)
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(2, weight=1)
        sidebar.grid_columnconfigure(0, weight=1)

        # 1. Игроки и цели
        players_frame = ctk.CTkFrame(sidebar)
        players_frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))
        players_frame.grid_columnconfigure(0, weight=3)
        players_frame.grid_columnconfigure(1, weight=2)

        ctk.CTkLabel(
            players_frame, text="Игроки и цели (pts)", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 4))

        self.nick1_var = tk.StringVar(value=self.config_data["nick1"])
        self.target1_var = tk.StringVar(value=self.config_data["target1"])
        self.nick2_var = tk.StringVar(value=self.config_data["nick2"])
        self.target2_var = tk.StringVar(value=self.config_data["target2"])

        ctk.CTkLabel(players_frame, text="Мой ник:").grid(row=1, column=0, sticky="w", padx=(10, 4))
        ctk.CTkLabel(players_frame, text="Моя цель:").grid(row=1, column=1, sticky="w", padx=(4, 10))

        ctk.CTkEntry(players_frame, textvariable=self.nick1_var, placeholder_text="Ник в DDNet").grid(
            row=2, column=0, sticky="ew", padx=(10, 4), pady=(0, 6)
        )
        ctk.CTkEntry(players_frame, textvariable=self.target1_var, placeholder_text="10000").grid(
            row=2, column=1, sticky="ew", padx=(4, 10), pady=(0, 6)
        )

        ctk.CTkLabel(players_frame, text="Друг / дамми (необяз.):").grid(row=3, column=0, sticky="w", padx=(10, 4))
        ctk.CTkLabel(players_frame, text="Цель друга:").grid(row=3, column=1, sticky="w", padx=(4, 10))

        ctk.CTkEntry(players_frame, textvariable=self.nick2_var, placeholder_text="Пусто = соло").grid(
            row=4, column=0, sticky="ew", padx=(10, 4), pady=(0, 10)
        )
        ctk.CTkEntry(players_frame, textvariable=self.target2_var, placeholder_text="Пусто = не ему").grid(
            row=4, column=1, sticky="ew", padx=(4, 10), pady=(0, 10)
        )

        # 2. Сортировка, слайдеры и лимиты
        opts_frame = ctk.CTkFrame(sidebar)
        opts_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))
        opts_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            opts_frame, text="Режим сортировки:", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 4))

        self.sort_var = tk.StringVar(value="Баланс: Профит (очки / скилл+время)")
        self.sort_menu = ctk.CTkOptionMenu(
            opts_frame,
            variable=self.sort_var,
            values=list(SORT_PRESETS.keys()),
            command=self._on_sort_preset_changed,
        )
        self.sort_menu.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 6))

        # Слайдеры весов
        self.w_skill_var = tk.DoubleVar(value=1.0)
        self.w_time_var = tk.DoubleVar(value=1.0)
        self.alpha_var = tk.DoubleVar(value=0.6)

        self.w_skill_lbl = ctk.CTkLabel(opts_frame, text="Вес скилла: 1.0", font=ctk.CTkFont(size=11))
        self.w_skill_lbl.grid(row=2, column=0, sticky="w", padx=10)
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=2.0, number_of_steps=20, variable=self.w_skill_var,
            command=lambda v: self._on_weight_slider("skill", v),
        ).grid(row=2, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.w_time_lbl = ctk.CTkLabel(opts_frame, text="Вес времени: 1.0", font=ctk.CTkFont(size=11))
        self.w_time_lbl.grid(row=3, column=0, sticky="w", padx=10)
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=2.0, number_of_steps=20, variable=self.w_time_var,
            command=lambda v: self._on_weight_slider("time", v),
        ).grid(row=3, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.alpha_lbl = ctk.CTkLabel(opts_frame, text="Порог↔Медиана: 60%", font=ctk.CTkFont(size=11))
        self.alpha_lbl.grid(row=4, column=0, sticky="w", padx=10)
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=1.0, number_of_steps=10, variable=self.alpha_var,
            command=lambda v: self._on_weight_slider("alpha", v),
        ).grid(row=4, column=1, sticky="ew", padx=(4, 10), pady=2)

        # Мин Дуо % и Макс время
        self.duo_label = ctk.CTkLabel(opts_frame, text="Мин. Дуо %: 0%", font=ctk.CTkFont(size=11))
        self.duo_label.grid(row=5, column=0, sticky="w", padx=10, pady=(4, 0))
        self.duo_var = tk.DoubleVar(value=0.0)
        ctk.CTkSlider(
            opts_frame, from_=0, to=100, number_of_steps=20, variable=self.duo_var,
            command=self._on_duo_slider,
        ).grid(row=5, column=1, sticky="ew", padx=(4, 10), pady=(4, 2))

        max_time_row = ctk.CTkFrame(opts_frame, fg_color="transparent")
        max_time_row.grid(row=6, column=0, columnspan=2, sticky="ew", padx=10, pady=(2, 2))
        ctk.CTkLabel(max_time_row, text="Макс. время карты (мин):", font=ctk.CTkFont(size=11)).pack(side="left")
        self.max_time_var = tk.StringVar(value="")
        ctk.CTkEntry(
            max_time_row, textvariable=self.max_time_var, width=70, height=24, placeholder_text="без лим."
        ).pack(side="right")

        self.hide_zero_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            opts_frame, text="Скрыть карты на 0 pts (Fun)", variable=self.hide_zero_var,
            command=self._schedule_reapply,
        ).grid(row=7, column=0, columnspan=2, sticky="w", padx=10, pady=2)

        self.auto_exclude_solo_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            opts_frame, text="Авто-исключать Solo в коопе (2 игрока)", variable=self.auto_exclude_solo_var,
            command=self._schedule_reapply,
        ).grid(row=8, column=0, columnspan=2, sticky="w", padx=10, pady=(2, 8))

        # 3. Вкладки Категории / Механики
        tabs = ctk.CTkTabview(sidebar)
        tabs.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 8))
        tab_cats = tabs.add("Категории")
        tab_mechs = tabs.add("Механики")

        # --- Вкладка Категории ---
        cat_btn_row = ctk.CTkFrame(tab_cats, fg_color="transparent")
        cat_btn_row.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(cat_btn_row, text="Все", width=70, height=26, command=self._select_all_cats).pack(
            side="left", padx=(0, 4)
        )
        ctk.CTkButton(cat_btn_row, text="Без тяжёлых", width=110, height=26, command=self._select_chill_cats).pack(
            side="left", padx=4
        )
        ctk.CTkButton(cat_btn_row, text="Сброс", width=70, height=26, command=self._clear_all_cats).pack(
            side="right"
        )

        cat_scroll = ctk.CTkScrollableFrame(tab_cats)
        cat_scroll.pack(fill="both", expand=True)

        self.cat_vars: dict[str, tk.BooleanVar] = {}
        for i, cat in enumerate(ALL_CATEGORIES):
            var = tk.BooleanVar(value=(cat != "Fun"))
            self.cat_vars[cat] = var
            ctk.CTkCheckBox(
                cat_scroll, text=cat, variable=var, command=self._schedule_reapply
            ).grid(row=i // 2, column=i % 2, sticky="w", padx=6, pady=3)

        # --- Вкладка Механики ---
        mech_top = ctk.CTkFrame(tab_mechs, fg_color="transparent")
        mech_top.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(
            mech_top, text="• не важно   |   + нужна   |   − без неё", font=ctk.CTkFont(size=11)
        ).pack(side="left")
        ctk.CTkButton(mech_top, text="Сброс", width=65, height=24, command=self._reset_mechs).pack(side="right")

        mech_scroll = ctk.CTkScrollableFrame(tab_mechs)
        mech_scroll.pack(fill="both", expand=True)
        mech_scroll.grid_columnconfigure(0, weight=1)

        self.mech_vars: dict[str, tk.StringVar] = {}
        for idx, (key, label) in enumerate(MECHANICS_INFO):
            ctk.CTkLabel(mech_scroll, text=label, anchor="w").grid(row=idx, column=0, sticky="w", padx=(4, 6), pady=3)
            mvar = tk.StringVar(value="•")
            self.mech_vars[key] = mvar
            ctk.CTkSegmentedButton(
                mech_scroll, values=["•", "+", "−"], width=96, height=24, variable=mvar,
                command=lambda _v: self._schedule_reapply(),
            ).grid(row=idx, column=1, sticky="e", padx=4, pady=3)

        # 4. Кнопки действий внизу сайдбара
        actions_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        actions_frame.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 12))
        actions_frame.grid_columnconfigure(0, weight=1)

        self.search_btn = ctk.CTkButton(
            actions_frame,
            text="Подобрать маршрут",
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.on_search_clicked,
        )
        self.search_btn.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        db_row = ctk.CTkFrame(actions_frame, fg_color="transparent")
        db_row.grid(row=1, column=0, sticky="ew")
        db_row.grid_columnconfigure(0, weight=1)

        self.refresh_btn = ctk.CTkButton(
            db_row,
            text="Обновить базу карт",
            height=30,
            fg_color="#3b3b3b",
            hover_color="#4f4f4f",
            command=self.on_manual_refresh_clicked,
        )
        self.refresh_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ctk.CTkButton(
            db_row,
            text="⚙",
            width=34,
            height=30,
            fg_color="#3b3b3b",
            hover_color="#4f4f4f",
            command=self._open_settings_dialog,
        ).grid(row=0, column=1)

        self.cache_status_lbl = ctk.CTkLabel(
            actions_frame, text="База карт: загрузка...", font=ctk.CTkFont(size=11), text_color="gray70"
        )
        self.cache_status_lbl.grid(row=2, column=0, sticky="w", pady=(4, 0))

        # === ПРАВАЯ ОСНОВНАЯ ОБЛАСТЬ ===
        main_area = ctk.CTkFrame(self, fg_color="transparent")
        main_area.grid(row=0, column=1, sticky="nsew", padx=12, pady=12)
        main_area.grid_rowconfigure(1, weight=1)
        main_area.grid_columnconfigure(0, weight=1)

        # Верхняя сводка
        summary_frame = ctk.CTkFrame(main_area)
        summary_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        summary_frame.grid_columnconfigure(0, weight=1)

        self.players_summary_lbl = ctk.CTkLabel(
            summary_frame,
            text="Введи ник(и) слева и нажми «Подобрать маршрут».",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        self.players_summary_lbl.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))

        self.route_summary_lbl = ctk.CTkLabel(
            summary_frame,
            text="Двойной клик по карте копирует название. Клик по заголовку колонки сортирует таблицу.",
            font=ctk.CTkFont(size=12),
            text_color="gray75",
            anchor="w",
        )
        self.route_summary_lbl.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))

        self.show_all_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            summary_frame,
            text="Показать все подходящие (не только до цели)",
            variable=self.show_all_var,
            command=self._schedule_reapply,
        ).grid(row=0, column=1, rowspan=2, padx=12, pady=8)

        # Таблица результатов
        table_container = ctk.CTkFrame(main_area)
        table_container.grid(row=1, column=0, sticky="nsew")
        table_container.grid_rowconfigure(0, weight=1)
        table_container.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "DDNet.Treeview",
            background="#242424",
            foreground="#e6e6e6",
            fieldbackground="#242424",
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "DDNet.Treeview.Heading",
            background="#1f538d",
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("DDNet.Treeview", background=[("selected", "#144870")])

        columns = (
            "num", "map", "category", "stars", "points",
            "entry", "median", "time", "duo", "released", "mechanics"
        )
        self.tree = ttk.Treeview(
            table_container, columns=columns, show="headings", style="DDNet.Treeview", selectmode="browse"
        )

        headings = [
            ("num", "№", 42, "center"),
            ("map", "Карта", 195, "w"),
            ("category", "Категория", 100, "center"),
            ("stars", "★", 36, "center"),
            ("points", "+Очки", 58, "center"),
            ("entry", "Порог входа", 92, "center"),
            ("median", "Медиана", 85, "center"),
            ("time", "Время (мед.)", 90, "center"),
            ("duo", "Дуо %", 60, "center"),
            ("released", "Релиз", 82, "center"),
            ("mechanics", "Механики", 210, "w"),
        ]
        for col, title, width, anchor in headings:
            self.tree.heading(col, text=title, command=lambda c=col: self._sort_table_by_column(c))
            self.tree.column(col, width=width, minwidth=36, anchor=anchor)

        vsb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=4)
        vsb.grid(row=0, column=1, sticky="ns", pady=4, padx=(0, 4))

        self.tree.bind("<Double-1>", self._on_tree_double_click)

        # Нижняя панель кнопок + статус
        bottom_bar = ctk.CTkFrame(main_area, fg_color="transparent")
        bottom_bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        bottom_bar.grid_columnconfigure(2, weight=1)

        ctk.CTkButton(
            bottom_bar, text="Открыть на ddnet.org", width=165, height=30, command=self._open_selected_on_web
        ).grid(row=0, column=0, padx=(0, 8))

        ctk.CTkButton(
            bottom_bar, text="Экспорт маршрута (.txt)", width=170, height=30, command=self._export_route
        ).grid(row=0, column=1, padx=(0, 12))

        self.status_lbl = ctk.CTkLabel(bottom_bar, text="Готово.", anchor="e", text_color="gray75")
        self.status_lbl.grid(row=0, column=2, sticky="ew")

    # ------------------------------------------------------------------
    # Обработчики пресетов и слайдеров
    # ------------------------------------------------------------------
    def _on_sort_preset_changed(self, choice: str):
        preset = SORT_PRESETS.get(choice)
        if preset is not None:
            w_s, w_t, alpha = preset
            self._updating_sliders = True
            self.w_skill_var.set(w_s)
            self.w_time_var.set(w_t)
            self.alpha_var.set(alpha)
            self._refresh_slider_labels()
            self._updating_sliders = False
        self._schedule_reapply()

    def _on_weight_slider(self, _which: str, _val: float):
        if self._updating_sliders:
            return
        self._refresh_slider_labels()
        self.sort_var.set("Свой баланс (по слайдерам)")
        self._schedule_reapply()

    def _on_duo_slider(self, val: float):
        self.duo_label.configure(text=f"Мин. Дуо %: {int(val)}%")
        self._schedule_reapply()

    def _refresh_slider_labels(self):
        self.w_skill_lbl.configure(text=f"Вес скилла: {self.w_skill_var.get():.1f}")
        self.w_time_lbl.configure(text=f"Вес времени: {self.w_time_var.get():.1f}")
        self.alpha_lbl.configure(text=f"Порог↔Медиана: {int(round(self.alpha_var.get() * 100))}%")

    def _schedule_reapply(self):
        if self._reapply_job is not None:
            self.after_cancel(self._reapply_job)
        self._reapply_job = self.after(120, self._reapply_if_cached)

    # ------------------------------------------------------------------
    # Быстрые кнопки фильтров
    # ------------------------------------------------------------------
    def _select_all_cats(self):
        for cat, var in self.cat_vars.items():
            var.set(cat != "Fun")
        self._schedule_reapply()

    def _select_chill_cats(self):
        hard = {"Brutal", "Insane", "Fun"}
        for cat, var in self.cat_vars.items():
            var.set(cat not in hard)
        self._schedule_reapply()

    def _clear_all_cats(self):
        for var in self.cat_vars.values():
            var.set(False)
        self._schedule_reapply()

    def _reset_mechs(self):
        for var in self.mech_vars.values():
            var.set("•")
        self._schedule_reapply()

    # ------------------------------------------------------------------
    # Загрузка и кэширование maps_rating.json
    # ------------------------------------------------------------------
    def _update_cache_label(self):
        if not self.rating_path.exists():
            self.cache_status_lbl.configure(text="База карт: локальный файл не найден")
            return
        age = time.time() - self.rating_path.stat().st_mtime
        self.cache_status_lbl.configure(
            text=f"База: {len(self.all_maps)} карт | обновлена {format_age(age)}"
        )

    def _load_rating_from_disk(self) -> bool:
        if not self.rating_path.exists():
            return False
        try:
            with open(self.rating_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                self.all_maps = data
                self._update_cache_label()
                return True
        except Exception as e:
            self.status_lbl.configure(text=f"Ошибка чтения локальной базы: {e}")
        return False

    def _load_initial_rating(self):
        loaded = self._load_rating_from_disk()
        ttl_sec = max(1, int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))) * 3600

        need_download = False
        if not loaded:
            need_download = True
        else:
            age = time.time() - self.rating_path.stat().st_mtime
            if age >= ttl_sec:
                need_download = True

        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if need_download and url:
            self.status_lbl.configure(text="Автообновление базы карт с GitHub...")
            threading.Thread(target=self._download_rating_worker, args=(url, False), daemon=True).start()
        elif not loaded:
            self.status_lbl.configure(
                text="Локальный maps_rating.json не найден. Укажи URL GitHub в ⚙."
            )

    def on_manual_refresh_clicked(self):
        elapsed = time.time() - self.last_manual_refresh
        if elapsed < MANUAL_REFRESH_COOLDOWN:
            wait_sec = int(MANUAL_REFRESH_COOLDOWN - elapsed)
            self.status_lbl.configure(text=f"Кулдаун обновления: подождите ещё {wait_sec} сек.")
            return

        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if not url:
            messagebox.showinfo("Ссылка не задана", "Укажи raw URL на maps_rating.json в настройках ⚙.")
            return

        self.last_manual_refresh = time.time()
        self.refresh_btn.configure(state="disabled")
        self.status_lbl.configure(text="Скачиваем свежий maps_rating.json с GitHub...")
        threading.Thread(target=self._download_rating_worker, args=(url, True), daemon=True).start()

    def _download_rating_worker(self, url: str, manual: bool):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlanner/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Получен пустой или некорректный JSON")

            tmp_path = self.rating_path.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, ensure_ascii=False)
            tmp_path.replace(self.rating_path)

            self.after(0, lambda: self._on_rating_downloaded(parsed, manual))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_rating_download_error(err, manual))

    def _on_rating_downloaded(self, parsed: list[dict], manual: bool):
        self.all_maps = parsed
        self._update_cache_label()
        self.status_lbl.configure(text=f"База карт успешно обновлена ({len(parsed)} карт).")
        if manual:
            self._reapply_if_cached()

    def _on_rating_download_error(self, err: str, manual: bool):
        msg = f"Не удалось скачать базу с GitHub: {err}"
        self.status_lbl.configure(text=msg)
        if manual:
            messagebox.showwarning("Ошибка обновления", f"{msg}\n\nИспользуется локальный кэш (если доступен).")

    def _tick_cooldown(self):
        elapsed = time.time() - self.last_manual_refresh
        if self.last_manual_refresh > 0 and elapsed < MANUAL_REFRESH_COOLDOWN:
            rem = int(MANUAL_REFRESH_COOLDOWN - elapsed) + 1
            self.refresh_btn.configure(state="disabled", text=f"Обновить ({rem}с)")
        else:
            self.refresh_btn.configure(state="normal", text="Обновить базу карт")
        self.after(1000, self._tick_cooldown)

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def _open_settings_dialog(self):
        win = ctk.CTkToplevel(self)
        win.title("Настройки источника и кэша")
        win.geometry("580x240")
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(win, text="Raw URL файла maps_rating.json на GitHub:", anchor="w").pack(
            fill="x", padx=16, pady=(14, 4)
        )
        url_var = tk.StringVar(value=self.config_data.get("github_url", DEFAULT_GITHUB_URL))
        ctk.CTkEntry(win, textvariable=url_var).pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(win, text="Автообновление кэша базы (TTL):", anchor="w").pack(
            fill="x", padx=16, pady=(0, 4)
        )
        ttl_hours = int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))
        ttl_str = "7 дней (168 ч)" if ttl_hours >= 168 else "24 часа"
        ttl_var = tk.StringVar(value=ttl_str)
        ctk.CTkOptionMenu(win, variable=ttl_var, values=["24 часа", "7 дней (168 ч)"]).pack(
            anchor="w", padx=16, pady=(0, 16)
        )

        def save_and_close():
            self.config_data["github_url"] = url_var.get().strip()
            self.config_data["ttl_hours"] = 168 if "168" in ttl_var.get() else 24
            self._save_config()
            win.destroy()

        ctk.CTkButton(win, text="Сохранить", command=save_and_close).pack(pady=(0, 12))

    # ------------------------------------------------------------------
    # Загрузка профилей DDNet с кэшем в памяти
    # ------------------------------------------------------------------
    def _fetch_player_cached(self, nick: str) -> tuple[int, set[str]]:
        now = time.time()
        cached = self.player_cache.get(nick)
        if cached and (now - cached[0] < PLAYER_CACHE_TTL):
            return cached[1], cached[2]

        encoded = urllib.parse.quote(nick, safe="")
        url = f"https://ddnet.org/players/?json2={encoded}"
        req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlanner/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ValueError(f"Игрок '{nick}' не найден (404).")
            if e.code == 429:
                raise ValueError("DDNet временно ограничил частоту запросов (429). Подождите минуту.")
            raise ValueError(f"HTTP ошибка {e.code} при загрузке '{nick}'.")

        if not data or "points" not in data:
            raise ValueError(f"Игрок '{nick}' не найден в базе DDNet.")

        pts = int(data.get("points", {}).get("points", 0))
        done = set()
        for cat_data in data.get("types", {}).values():
            for m_name, m_info in cat_data.get("maps", {}).items():
                if m_info.get("finishes", 0) > 0:
                    done.add(m_name)

        self.player_cache[nick] = (now, pts, done)
        return pts, done

    # ------------------------------------------------------------------
    # Подбор и сортировка маршрута
    # ------------------------------------------------------------------
    def _parse_optional_int(self, val: str, field_name: str):
        val = val.strip()
        if not val:
            return None
        try:
            return int(val)
        except ValueError:
            raise ValueError(f"Поле «{field_name}» должно быть целым числом или пустым.")

    def on_search_clicked(self):
        if self.is_busy:
            return
        if not self.all_maps:
            messagebox.showwarning("Нет базы карт", "Файл maps_rating.json ещё не загружен.")
            return

        nick1 = self.nick1_var.get().strip()
        nick2 = self.nick2_var.get().strip()
        if not nick1:
            messagebox.showwarning("Не указан ник", "Введи свой ник в DDNet.")
            return

        try:
            target1 = self._parse_optional_int(self.target1_var.get(), "Моя цель")
            target2 = self._parse_optional_int(self.target2_var.get(), "Цель друга") if nick2 else None
        except ValueError as e:
            messagebox.showwarning("Ошибка ввода", str(e))
            return

        if not nick2 and target1 is None:
            messagebox.showwarning("Не указана цель", "Введи целевое количество поинтов.")
            return
        if nick2 and target1 is None and target2 is None:
            messagebox.showwarning("Не указана цель", "Укажи цель хотя бы одному из игроков.")
            return

        self._save_config()
        self.is_busy = True
        self.search_btn.configure(state="disabled", text="Загрузка профилей...")
        self.status_lbl.configure(text=f"Запрашиваем профиль '{nick1}'...")

        threading.Thread(
            target=self._search_worker,
            args=(nick1, nick2, target1, target2),
            daemon=True,
        ).start()

    def _search_worker(self, nick1: str, nick2: str, target1, target2):
        try:
            pts1, done1 = self._fetch_player_cached(nick1)
            pts2, done2 = (0, set())
            if nick2:
                self.after(0, lambda: self.status_lbl.configure(text=f"Запрашиваем профиль '{nick2}'..."))
                pts2, done2 = self._fetch_player_cached(nick2)

            self.after(
                0,
                lambda: self._finish_search(nick1, nick2, target1, target2, pts1, done1, pts2, done2),
            )
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_search_error(err))

    def _on_search_error(self, err: str):
        self.is_busy = False
        self.search_btn.configure(state="normal", text="Подобрать маршрут")
        self.status_lbl.configure(text=f"Ошибка: {err}")
        messagebox.showerror("Ошибка загрузки профиля", err)

    def _reapply_if_cached(self):
        self._reapply_job = None
        nick1 = self.nick1_var.get().strip()
        nick2 = self.nick2_var.get().strip()
        if not nick1 or nick1 not in self.player_cache:
            return
        if nick2 and nick2 not in self.player_cache:
            return
        try:
            target1 = self._parse_optional_int(self.target1_var.get(), "Моя цель")
            target2 = self._parse_optional_int(self.target2_var.get(), "Цель друга") if nick2 else None
        except ValueError:
            return
        if (not nick2 and target1 is None) or (nick2 and target1 is None and target2 is None):
            return

        _, pts1, done1 = self.player_cache[nick1]
        _, pts2, done2 = self.player_cache[nick2] if nick2 else (0, 0, set())
        self._finish_search(nick1, nick2, target1, target2, pts1, done1, pts2, done2)

    def _sort_candidates(self, candidates: list[dict]):
        mode = self.sort_var.get()
        w_s = float(self.w_skill_var.get())
        w_t = float(self.w_time_var.get())
        alpha = float(self.alpha_var.get())

        def eff_skill(m: dict) -> float:
            return (1.0 - alpha) * m["entry_skill_pts"] + alpha * m["median_skill_pts"]

        def combined_cost(m: dict) -> float:
            skill_norm = eff_skill(m) / 1000.0
            time_norm = m["median_time_sec"] / 1800.0
            return w_s * skill_norm + w_t * time_norm

        if mode == "Очки в час (макс. pts/час)":
            candidates.sort(
                key=lambda m: (
                    m["points"] / max(m["median_time_sec"] / 3600.0, 0.02),
                    -m["median_skill_pts"],
                ),
                reverse=True,
            )
        elif mode == "Лёгкие и быстрые (минимум усилий)":
            candidates.sort(key=lambda m: (combined_cost(m), -m["points"]))
        elif mode == "От самых лёгких (медиана скилла)":
            candidates.sort(key=lambda m: (m["median_skill_pts"], m["entry_skill_pts"], -m["points"]))
        elif mode == "От самых лёгких (порог входа)":
            candidates.sort(key=lambda m: (m["entry_skill_pts"], m["median_skill_pts"], -m["points"]))
        elif mode == "Сначала жирные (больше очков за карту)":
            candidates.sort(key=lambda m: (-m["points"], m["median_skill_pts"], m["median_time_sec"]))
        elif mode == "Сначала новые карты (по дате релиза)":
            candidates.sort(key=lambda m: (m["median_skill_pts"], -m["points"]))
            candidates.sort(key=lambda m: m.get("released", ""), reverse=True)
        else:
            # Все профит-режимы ("Баланс", "Спид-гринд", "Чилл-гринд", "Свой баланс")
            candidates.sort(
                key=lambda m: m["points"] / (0.2 + combined_cost(m)),
                reverse=True,
            )

    def _finish_search(self, nick1, nick2, target1, target2, pts1, done1, pts2, done2):
        self.is_busy = False
        self.search_btn.configure(state="normal", text="Подобрать маршрут")

        needed1 = max(0, target1 - pts1) if target1 is not None else 0
        needed2 = max(0, target2 - pts2) if (nick2 and target2 is not None) else 0
        max_needed = max(needed1, needed2)

        if nick2:
            p1_txt = f"{nick1}: {pts1:,} pts" + (f" (цель {target1:,}, нужно +{needed1:,})" if target1 is not None else "")
            p2_txt = f"{nick2}: {pts2:,} pts" + (f" (цель {target2:,}, нужно +{needed2:,})" if target2 is not None else "")
            self.players_summary_lbl.configure(text=f"{p1_txt}   |   {p2_txt}")
        else:
            self.players_summary_lbl.configure(
                text=f"{nick1}: {pts1:,} pts (пройдено {len(done1)} карт)   |   Цель: {target1:,} pts (нужно +{needed1:,})"
            )

        if max_needed == 0:
            self.last_route_maps = []
            self._populate_table([])
            self.route_summary_lbl.configure(text="Все заданные цели по поинтам уже выполнены!")
            self.status_lbl.configure(text="Готово.")
            return

        # Фильтры
        allowed_cats = {cat.lower() for cat, var in self.cat_vars.items() if var.get()}
        if nick2 and self.auto_exclude_solo_var.get():
            allowed_cats.discard("solo")

        req_mechs = {k for k, v in self.mech_vars.items() if v.get() == "+"}
        exc_mechs = {k for k, v in self.mech_vars.items() if v.get() == "−"}
        min_duo = float(self.duo_var.get())
        hide_zero = self.hide_zero_var.get()
        combined_done = done1 | done2

        max_time_sec = None
        mt_str = self.max_time_var.get().strip()
        if mt_str:
            try:
                mt_val = float(mt_str)
                if mt_val > 0:
                    max_time_sec = mt_val * 60.0
            except ValueError:
                pass

        candidates = []
        for m in self.all_maps:
            if m["map"] in combined_done:
                continue
            if hide_zero and m["points"] <= 0:
                continue
            if m["category"].lower() not in allowed_cats:
                continue
            if m["duo_percent"] < min_duo:
                continue
            if max_time_sec is not None and m["median_time_sec"] > max_time_sec:
                continue
            m_mechs = set(m.get("mechanics", []))
            if req_mechs and not req_mechs.issubset(m_mechs):
                continue
            if exc_mechs and (exc_mechs & m_mechs):
                continue
            candidates.append(m)

        self._sort_candidates(candidates)

        show_all = self.show_all_var.get()
        selected = []
        gained = 0
        total_time_sec = 0.0
        target_reached = False
        route_count = 0

        for m in candidates:
            if not show_all and target_reached:
                break
            selected.append(m)
            if not target_reached:
                gained += m["points"]
                total_time_sec += m["median_time_sec"]
                route_count += 1
                if gained >= max_needed:
                    target_reached = True

        self.last_route_maps = selected
        self.col_sort_reverse.clear()
        self._populate_table(selected)

        if target_reached:
            self.route_summary_lbl.configure(
                text=f"Маршрут до цели: {route_count} карт (+{gained:,} pts, время ~{format_duration(total_time_sec)}). "
                     f"Показано в таблице: {len(selected)}"
            )
        else:
            self.route_summary_lbl.configure(
                text=f"Подходящие карты закончились: можно добрать максимум +{gained:,} из +{max_needed:,} pts ({len(selected)} карт)."
            )

        self.status_lbl.configure(text=f"Найдено подходящих карт: {len(candidates)}")

    def _populate_table(self, rows: list[dict]):
        self.displayed_rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        for idx, m in enumerate(rows, 1):
            mechs_str = ", ".join(MECHANIC_LABELS.get(t, t) for t in m.get("mechanics", []))
            self.tree.insert(
                "",
                "end",
                values=(
                    idx,
                    m["map"],
                    m["category"],
                    m["stars"],
                    f"+{m['points']}",
                    f"{m['entry_skill_pts']:,}",
                    f"{m['median_skill_pts']:,}",
                    format_duration(m["median_time_sec"]),
                    f"{m['duo_percent']}%",
                    m.get("released", ""),
                    mechs_str,
                ),
            )

    def _sort_table_by_column(self, col: str):
        if not self.last_route_maps:
            return
        if col == "num":
            self.col_sort_reverse.clear()
            self._populate_table(self.last_route_maps)
            return

        reverse = not self.col_sort_reverse.get(col, False)
        self.col_sort_reverse[col] = reverse

        key_funcs = {
            "map": lambda m: m["map"].lower(),
            "category": lambda m: m["category"].lower(),
            "stars": lambda m: m["stars"],
            "points": lambda m: m["points"],
            "entry": lambda m: m["entry_skill_pts"],
            "median": lambda m: m["median_skill_pts"],
            "time": lambda m: m["median_time_sec"],
            "duo": lambda m: m["duo_percent"],
            "released": lambda m: m.get("released", ""),
            "mechanics": lambda m: len(m.get("mechanics", [])),
        }
        rows = sorted(self.displayed_rows, key=key_funcs[col], reverse=reverse)
        self._populate_table(rows)

    # ------------------------------------------------------------------
    # Действия с таблицей и экспорт
    # ------------------------------------------------------------------
    def _get_selected_map_name(self) -> str | None:
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return str(vals[1]) if vals else None

    def _on_tree_double_click(self, _event):
        m_name = self._get_selected_map_name()
        if not m_name:
            return
        self.clipboard_clear()
        self.clipboard_append(m_name)
        self.status_lbl.configure(text=f"Скопировано в буфер: {m_name}")

    def _open_selected_on_web(self):
        m_name = self._get_selected_map_name()
        if not m_name:
            messagebox.showinfo("Выбери карту", "Кликни на строку с картой в таблице.")
            return
        url = f"https://ddnet.org/maps/{urllib.parse.quote(m_name, safe='')}"
        webbrowser.open(url)

    def _export_route(self):
        if not self.displayed_rows:
            messagebox.showinfo("Пусто", "Сначала подбери маршрут.")
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="ddnet_route.txt",
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(f"DDNet Route ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
                f.write(f"Сортировка: {self.sort_var.get()}\n")
                f.write(self.players_summary_lbl.cget("text") + "\n")
                f.write(self.route_summary_lbl.cget("text") + "\n")
                f.write("-" * 80 + "\n")
                for idx, m in enumerate(self.displayed_rows, 1):
                    f.write(
                        f"{idx:>3}. {m['map']} [{m['category']}, {m['stars']}★] "
                        f"+{m['points']} pts | порог {m['entry_skill_pts']} / медиана {m['median_skill_pts']} | "
                        f"~{format_duration(m['median_time_sec'])} | дуо {m['duo_percent']}%\n"
                    )
            self.status_lbl.configure(text=f"Маршрут сохранён: {file_path}")
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))


if __name__ == "__main__":
    app = DDNetPlannerApp()
    app.mainloop()
