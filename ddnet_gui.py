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

MANUAL_REFRESH_COOLDOWN = 60
PLAYER_CACHE_TTL = 300
DEFAULT_TTL_HOURS = 24
MAX_PLAYERS = 10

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

SORT_PRESETS = {
    "Баланс: Профит (очки / усилия)": (1.0, 1.0, 0.6),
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

TABLE_COLUMNS = (
    "num", "map", "category", "stars", "points",
    "entry", "median", "time", "duo", "released", "mechanics"
)

COLUMN_TOOLTIPS = {
    "num": "Порядковый номер карты в подобранном маршруте.\nКлик по «№» возвращает исходный порядок сортировки.",
    "map": "Точное название карты в DDNet.\nДвойной клик по строке копирует название в буфер обмена.",
    "category": "Официальная категория сервера (Novice, Moderate, Brutal, Insane, Dummy, Oldschool, Solo и др.).",
    "stars": "Официальные звёзды сложности от маппера (0–5★).\nЧасто не отражают реальную сложность — для неё смотри соседние колонки скилла.",
    "points": "Количество рейтинговых очков (pts), которое даётся за прохождение карты.",
    "entry": "Порог входа (15-й перцентиль): минимум поинтов, с которым игроки реально начинают проходить эту карту\n(уже очищено от твинков, паровозиков и приведено к современным очкам).",
    "median": "Медианный скилл (50-й перцентиль): сколько поинтов в среднем у типичного игрока, проходящего карту.",
    "time": "Медианное время первого прохождения карты игроками.",
    "duo": "Процент командных финишей ровно вдвоём (из teamrace).\nМалый % на кооп-картах обычно значит, что карта рассчитана на 3–5 игроков.",
    "released": "Дата выхода карты в базе DDNet (используется для расчёта инфляции очков и сортировки новинок).",
    "mechanics": "Игровые тайлы и оружие на карте (из mapinfo).\nНаведи на ячейку, если список обрезался.",
}


# ==============================================================================
# ВСПЛЫВАЮЩИЕ ПОДСКАЗКИ (TOOLTIPS)
# ==============================================================================
class ToolTip:
    def __init__(self, widget, text: str, delay_ms: int = 350):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self._after_id = None
        self._tip_window = None

        widget.bind("<Enter>", self._on_enter, add="+")
        widget.bind("<Leave>", self._on_leave, add="+")
        widget.bind("<ButtonPress>", self._on_leave, add="+")

    def _on_enter(self, _event=None):
        self._cancel()
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _on_leave(self, _event=None):
        self._cancel()
        self._hide()

    def _cancel(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _show(self):
        if self._tip_window or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 18
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except tk.TclError:
            return
        self._tip_window = _create_tip_toplevel(self.widget, self.text, x, y)

    def _hide(self):
        if self._tip_window is not None:
            try:
                self._tip_window.destroy()
            except tk.TclError:
                pass
            self._tip_window = None


class TreeToolTip:
    """Всплывающая подсказка для заголовков и длинных ячеек ttk.Treeview."""

    def __init__(self, tree: ttk.Treeview, delay_ms: int = 350):
        self.tree = tree
        self.delay_ms = delay_ms
        self._after_id = None
        self._tip_window = None
        self._last_key = None

        tree.bind("<Motion>", self._on_motion, add="+")
        tree.bind("<Leave>", self._on_leave, add="+")
        tree.bind("<ButtonPress>", self._on_leave, add="+")

    def _get_target_tip(self, event):
        region = self.tree.identify_region(event.x, event.y)
        col_ref = self.tree.identify_column(event.x)
        if not col_ref.startswith("#"):
            return None, None
        try:
            col_idx = int(col_ref[1:]) - 1
            col_name = TABLE_COLUMNS[col_idx]
        except (ValueError, IndexError):
            return None, None

        if region == "heading":
            return ("heading", col_name), COLUMN_TOOLTIPS.get(col_name)

        if region == "cell" and col_name in ("mechanics", "map"):
            row_id = self.tree.identify_row(event.y)
            if row_id:
                vals = self.tree.item(row_id, "values")
                if vals and len(vals) > col_idx:
                    val_str = str(vals[col_idx]).strip()
                    if col_name == "mechanics" and val_str:
                        return ("cell", row_id, col_name), f"Механики карты:\n{val_str}"
                    if col_name == "map" and len(val_str) > 22:
                        return ("cell", row_id, col_name), val_str
        return None, None

    def _on_motion(self, event):
        key, text = self._get_target_tip(event)
        if key == self._last_key:
            return
        self._hide()
        self._cancel()
        self._last_key = key
        if text:
            rx, ry = event.x_root + 14, event.y_root + 18
            self._after_id = self.tree.after(self.delay_ms, lambda: self._show(text, rx, ry))

    def _on_leave(self, _event=None):
        self._last_key = None
        self._cancel()
        self._hide()

    def _cancel(self):
        if self._after_id is not None:
            try:
                self.tree.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _show(self, text: str, x: int, y: int):
        if self._tip_window:
            return
        self._tip_window = _create_tip_toplevel(self.tree, text, x, y)

    def _hide(self):
        if self._tip_window is not None:
            try:
                self._tip_window.destroy()
            except tk.TclError:
                pass
            self._tip_window = None


def _create_tip_toplevel(parent, text: str, x: int, y: int) -> tk.Toplevel:
    tw = tk.Toplevel(parent)
    tw.wm_overrideredirect(True)
    tw.wm_attributes("-topmost", True)
    tw.configure(bg="#4a84c7")

    inner = tk.Label(
        tw,
        text=text,
        justify="left",
        bg="#161b24",
        fg="#f0f4fa",
        relief="flat",
        font=("Segoe UI", 9),
        wraplength=320,
        padx=9,
        pady=6,
    )
    inner.pack(padx=1, pady=1)

    tw.update_idletasks()
    screen_w = tw.winfo_screenwidth()
    screen_h = tw.winfo_screenheight()
    w = tw.winfo_reqwidth()
    h = tw.winfo_reqheight()
    if x + w > screen_w - 10:
        x = max(10, screen_w - w - 10)
    if y + h > screen_h - 10:
        y = max(10, y - h - 24)

    tw.wm_geometry(f"+{x}+{y}")
    return tw


def attach_tip(widget, text: str):
    ToolTip(widget, text)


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
    if sec < 60:
        return f"{sec}с"
    h, rem = divmod(sec, 3600)
    m, _ = divmod(rem, 60)
    if h > 0:
        return f"{h}ч {m:02d}м"
    return f"{m}м"


def format_stars(stars: int) -> str:
    if 0 <= stars <= 5:
        return "★" * stars + "☆" * (5 - stars)
    return f"{stars}★"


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
        self.geometry("1400x860")
        self.minsize(960, 600)

        self.app_dir = get_app_dir()
        self.rating_path = self.app_dir / RATING_FILENAME
        self.config_path = self.app_dir / CONFIG_FILENAME

        self.all_maps: list[dict] = []
        self.player_cache: dict[str, tuple[float, int, set[str]]] = {}
        self.last_manual_refresh: float = 0.0
        self.last_route_maps: list[dict] = []
        self.route_map_names: set[str] = set()
        self.displayed_rows: list[dict] = []
        self.col_sort_reverse: dict[str, bool] = {}
        self.is_busy: bool = False
        self._reapply_job = None
        self._updating_sliders = False

        self.player_rows: list[dict] = []
        self.config_data = self._load_config()

        self._build_ui()
        self._load_initial_rating()
        self._tick_cooldown()

    # ------------------------------------------------------------------
    # Конфиг
    # ------------------------------------------------------------------
    def _load_config(self) -> dict:
        default = {
            "players": [{"nick": "", "target": "10000"}],
            "github_url": DEFAULT_GITHUB_URL,
            "ttl_hours": DEFAULT_TTL_HOURS,
        }
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if "players" not in loaded and ("nick1" in loaded or "nick2" in loaded):
                    plist = [{"nick": loaded.get("nick1", ""), "target": loaded.get("target1", "10000")}]
                    if loaded.get("nick2", "").strip():
                        plist.append({"nick": loaded.get("nick2", ""), "target": loaded.get("target2", "")})
                    loaded["players"] = plist
                default.update(loaded)
            except Exception:
                pass
        if not default.get("players"):
            default["players"] = [{"nick": "", "target": "10000"}]
        return default

    def _save_config(self):
        players_saved = []
        for row in self.player_rows:
            players_saved.append({
                "nick": row["nick_var"].get().strip(),
                "target": row["target_var"].get().strip(),
            })
        self.config_data["players"] = players_saved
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
        sidebar = ctk.CTkFrame(self, width=410, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 2), pady=0)
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(0, weight=1)
        sidebar.grid_rowconfigure(1, weight=0)
        sidebar.grid_columnconfigure(0, weight=1)

        self.scroll_panel = ctk.CTkScrollableFrame(sidebar, fg_color="transparent")
        self.scroll_panel.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 0))
        self.scroll_panel.grid_columnconfigure(0, weight=1)

        # 1. Игроки (1..10)
        players_box = ctk.CTkFrame(self.scroll_panel)
        players_box.grid(row=0, column=0, sticky="ew", padx=6, pady=(4, 8))
        players_box.grid_columnconfigure(0, weight=1)

        p_header = ctk.CTkFrame(players_box, fg_color="transparent")
        p_header.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        p_lbl = ctk.CTkLabel(
            p_header, text="Игроки и цели (?)", font=ctk.CTkFont(size=14, weight="bold")
        )
        p_lbl.pack(side="left")
        attach_tip(
            p_lbl,
            "Можно указать от 1 до 10 игроков.\n"
            "• Поле «Цель» можно оставить пустым для друга, если поинты нужны только тебе.\n"
            "• Карты будут подобраны так, чтобы подходить всей компании сразу.",
        )

        self.add_player_btn = ctk.CTkButton(
            p_header, text="+ Друг", width=72, height=24, command=lambda: self._add_player_row("", "")
        )
        self.add_player_btn.pack(side="right")
        attach_tip(self.add_player_btn, "Добавить ещё одного игрока (максимум 10).")

        self.players_list_frame = ctk.CTkFrame(players_box, fg_color="transparent")
        self.players_list_frame.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4))
        self.players_list_frame.grid_columnconfigure(0, weight=3)
        self.players_list_frame.grid_columnconfigure(1, weight=2)
        self.players_list_frame.grid_columnconfigure(2, weight=0)

        ctk.CTkLabel(self.players_list_frame, text="Ник DDNet", font=ctk.CTkFont(size=11), text_color="gray75").grid(
            row=0, column=0, sticky="w", padx=(2, 4)
        )
        ctk.CTkLabel(self.players_list_frame, text="Цель (pts)", font=ctk.CTkFont(size=11), text_color="gray75").grid(
            row=0, column=1, sticky="w", padx=(4, 4)
        )

        for p_item in self.config_data.get("players", [])[:MAX_PLAYERS]:
            self._add_player_row(p_item.get("nick", ""), p_item.get("target", ""))

        self.include_no_target_done_var = tk.BooleanVar(value=True)
        chk_no_tgt = ctk.CTkCheckBox(
            players_box,
            text="Учитывать пройденное у друзей без цели",
            variable=self.include_no_target_done_var,
            font=ctk.CTkFont(size=12),
            command=self._schedule_reapply,
        )
        chk_no_tgt.grid(row=2, column=0, sticky="w", padx=10, pady=(2, 8))
        attach_tip(
            chk_no_tgt,
            "Если включено — исключаются карты, которые уже прошёл любой из добавленных игроков.\n"
            "Если выключено — не учитываются пройденные карты тех, у кого поле «Цель» пустое.",
        )

        # 2. Настройки сортировки и фильтры диапазонов
        opts_frame = ctk.CTkFrame(self.scroll_panel)
        opts_frame.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))
        opts_frame.grid_columnconfigure(1, weight=1)

        s_hdr = ctk.CTkLabel(
            opts_frame, text="Как подбирать маршрут (?)", font=ctk.CTkFont(size=13, weight="bold")
        )
        s_hdr.grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 4))
        attach_tip(
            s_hdr,
            "Режим определяет порядок карт в списке:\n"
            "• Баланс: максимум поинтов за единицу сложности и времени.\n"
            "• Спид-гринд: упор на самые быстрые карты.\n"
            "• Чилл-гринд: упор на самые лёгкие карты.\n"
            "• Очки в час: сколько поинтов в среднем приносит карта в час.",
        )

        self.sort_var = tk.StringVar(value="Баланс: Профит (очки / усилия)")
        self.sort_menu = ctk.CTkOptionMenu(
            opts_frame,
            variable=self.sort_var,
            values=list(SORT_PRESETS.keys()),
            command=self._on_sort_preset_changed,
        )
        self.sort_menu.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 8))

        self.w_skill_var = tk.DoubleVar(value=1.0)
        self.w_time_var = tk.DoubleVar(value=1.0)
        self.alpha_var = tk.DoubleVar(value=0.6)

        self.w_skill_lbl = ctk.CTkLabel(opts_frame, text="Важность лёгкости: 1.0 (?)", font=ctk.CTkFont(size=11))
        self.w_skill_lbl.grid(row=2, column=0, sticky="w", padx=10)
        attach_tip(
            self.w_skill_lbl,
            "Насколько сильно при сортировке избегать сложных карт.\n"
            "0.0 = сложность не важна.\n"
            "2.0 = приоритет максимально простым по скиллу картам.",
        )
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=2.0, number_of_steps=20, variable=self.w_skill_var,
            command=lambda v: self._on_weight_slider("skill", v),
        ).grid(row=2, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.w_time_lbl = ctk.CTkLabel(opts_frame, text="Важность скорости: 1.0 (?)", font=ctk.CTkFont(size=11))
        self.w_time_lbl.grid(row=3, column=0, sticky="w", padx=10)
        attach_tip(
            self.w_time_lbl,
            "Насколько сильно избегать долгих карт.\n"
            "0.0 = длительность карты не важна.\n"
            "2.0 = приоритет коротким картам (быстрый гринд за вечер).",
        )
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=2.0, number_of_steps=20, variable=self.w_time_var,
            command=lambda v: self._on_weight_slider("time", v),
        ).grid(row=3, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.alpha_lbl = ctk.CTkLabel(opts_frame, text="Ориентир скилла: 60% (?)", font=ctk.CTkFont(size=11))
        self.alpha_lbl.grid(row=4, column=0, sticky="w", padx=10)
        attach_tip(
            self.alpha_lbl,
            "Какой показатель сложности важнее в расчётах:\n"
            "• 0% = только «Порог входа» (минимум pts, с которым карту начинают проходить).\n"
            "• 100% = только «Медиана» (типичный уровень игрока, уверенно проходящего карту).\n"
            "• 60% = 40% порога + 60% медианы: баланс между «реально пройти» и «без лишней боли».",
        )
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=1.0, number_of_steps=10, variable=self.alpha_var,
            command=lambda v: self._on_weight_slider("alpha", v),
        ).grid(row=4, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.min_duo_var = tk.DoubleVar(value=0.0)
        self.max_duo_var = tk.DoubleVar(value=100.0)

        self.min_duo_lbl = ctk.CTkLabel(opts_frame, text="Дуо % от: 0% (?)", font=ctk.CTkFont(size=11))
        self.min_duo_lbl.grid(row=5, column=0, sticky="w", padx=10, pady=(4, 0))
        attach_tip(
            self.min_duo_lbl,
            "Минимальный % прохождений карты вдвоём (в teamrace).\n"
            "Полезно при игре с другом/дамми: поставьте 50%+, чтобы отсечь карты, рассчитанные на 3–5 игроков.\n"
            "У Solo и Race карт значение всегда 0%.",
        )
        ctk.CTkSlider(
            opts_frame, from_=0, to=100, number_of_steps=20, variable=self.min_duo_var,
            command=self._on_min_duo_slider,
        ).grid(row=5, column=1, sticky="ew", padx=(4, 10), pady=(4, 2))

        self.max_duo_lbl = ctk.CTkLabel(opts_frame, text="Дуо % до: 100% (?)", font=ctk.CTkFont(size=11))
        self.max_duo_lbl.grid(row=6, column=0, sticky="w", padx=10)
        attach_tip(
            self.max_duo_lbl,
            "Максимальный % прохождений вдвоём.\n"
            "Поставьте, например, 25–30% (и уберите Solo/Dummy/Race), если ищете карты для пати из 3+ игроков.",
        )
        ctk.CTkSlider(
            opts_frame, from_=0, to=100, number_of_steps=20, variable=self.max_duo_var,
            command=self._on_max_duo_slider,
        ).grid(row=6, column=1, sticky="ew", padx=(4, 10), pady=2)

        ranges_frame = ctk.CTkFrame(opts_frame, fg_color="transparent")
        ranges_frame.grid(row=7, column=0, columnspan=2, sticky="ew", padx=10, pady=(6, 4))
        ranges_frame.grid_columnconfigure(0, weight=1)

        self.min_time_var = tk.StringVar(value="")
        self.max_time_var = tk.StringVar(value="")
        self.min_skill_var = tk.StringVar(value="")
        self.max_skill_var = tk.StringVar(value="")
        self.min_pts_var = tk.StringVar(value="")
        self.max_pts_var = tk.StringVar(value="")

        self._build_range_row(
            ranges_frame, 0, "Время (мин) (?):",
            self.min_time_var, self.max_time_var,
            "Фильтр по медианному времени прохождения карты (в минутах). Пусто = без ограничения.",
        )
        self._build_range_row(
            ranges_frame, 1, "Скилл медиана (?):",
            self.min_skill_var, self.max_skill_var,
            "Фильтр по медианному скиллу карты (в поинтах). Удобно, чтобы отсечь слишком простые или слишком потные карты.",
        )
        self._build_range_row(
            ranges_frame, 2, "Очки карты (?):",
            self.min_pts_var, self.max_pts_var,
            "Фильтр по количеству поинтов, которые дают за прохождение карты (например: от 8 до 25).",
        )

        self.hide_zero_var = tk.BooleanVar(value=True)
        chk_zero = ctk.CTkCheckBox(
            opts_frame, text="Скрыть карты на 0 pts (Fun)", variable=self.hide_zero_var,
            command=self._schedule_reapply,
        )
        chk_zero.grid(row=8, column=0, columnspan=2, sticky="w", padx=10, pady=2)
        attach_tip(chk_zero, "Исключить карты, за которые не дают рейтинговые очки.")

        self.auto_exclude_solo_var = tk.BooleanVar(value=True)
        chk_solo = ctk.CTkCheckBox(
            opts_frame, text="Авто-исключать Solo, если игроков >= 2", variable=self.auto_exclude_solo_var,
            command=self._schedule_reapply,
        )
        chk_solo.grid(row=9, column=0, columnspan=2, sticky="w", padx=10, pady=(2, 8))
        attach_tip(chk_solo, "При поиске маршрута для 2+ друзей автоматически убирает категорию Solo.")

        # 3. Вкладки Категории / Механики
        tabs = ctk.CTkTabview(self.scroll_panel, height=290)
        tabs.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 8))
        tab_cats = tabs.add("Категории")
        tab_mechs = tabs.add("Механики")

        cat_btn_row = ctk.CTkFrame(tab_cats, fg_color="transparent")
        cat_btn_row.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(cat_btn_row, text="Все", width=65, height=25, command=self._select_all_cats).pack(
            side="left", padx=(0, 4)
        )
        ctk.CTkButton(cat_btn_row, text="Без тяжёлых", width=110, height=25, command=self._select_chill_cats).pack(
            side="left", padx=4
        )
        ctk.CTkButton(cat_btn_row, text="Сброс", width=65, height=25, command=self._clear_all_cats).pack(
            side="right"
        )

        cat_grid = ctk.CTkFrame(tab_cats, fg_color="transparent")
        cat_grid.pack(fill="both", expand=True)

        self.cat_vars: dict[str, tk.BooleanVar] = {}
        for i, cat in enumerate(ALL_CATEGORIES):
            var = tk.BooleanVar(value=(cat != "Fun"))
            self.cat_vars[cat] = var
            ctk.CTkCheckBox(
                cat_grid, text=cat, variable=var, command=self._schedule_reapply
            ).grid(row=i // 2, column=i % 2, sticky="w", padx=6, pady=3)

        mech_top = ctk.CTkFrame(tab_mechs, fg_color="transparent")
        mech_top.pack(fill="x", pady=(0, 6))
        mech_hint = ctk.CTkLabel(
            mech_top, text="• не важно  |  + нужна  |  − без неё (?)", font=ctk.CTkFont(size=11)
        )
        mech_hint.pack(side="left")
        attach_tip(
            mech_hint,
            "Фильтр по тайлам/оружию внутри самой карты (из mapinfo):\n"
            "• не важно\n"
            "+ на карте обязательно должна быть эта механика\n"
            "− скрыть карты с этой механикой",
        )
        ctk.CTkButton(mech_top, text="Сброс", width=60, height=24, command=self._reset_mechs).pack(side="right")

        mech_scroll = ctk.CTkScrollableFrame(tab_mechs, height=200)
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

        # 4. Закреплённый низ сайдбара
        actions_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        actions_frame.grid(row=1, column=0, sticky="ew", padx=12, pady=(8, 12))
        actions_frame.grid_columnconfigure(0, weight=1)

        self.search_btn = ctk.CTkButton(
            actions_frame,
            text="Подобрать маршрут",
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.on_search_clicked,
        )
        self.search_btn.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        attach_tip(self.search_btn, "Загрузить профили игроков с ddnet.org и построить оптимальный маршрут.")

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
        attach_tip(self.refresh_btn, "Скачать свежий maps_rating.json с GitHub (кулдаун 60 сек).")

        cfg_btn = ctk.CTkButton(
            db_row,
            text="⚙",
            width=34,
            height=30,
            fg_color="#3b3b3b",
            hover_color="#4f4f4f",
            command=self._open_settings_dialog,
        )
        cfg_btn.grid(row=0, column=1)
        attach_tip(cfg_btn, "Настройки ссылки на GitHub и срока жизни локального кэша (TTL).")

        self.cache_status_lbl = ctk.CTkLabel(
            actions_frame, text="База карт: загрузка...", font=ctk.CTkFont(size=11), text_color="gray70"
        )
        self.cache_status_lbl.grid(row=2, column=0, sticky="w", pady=(4, 0))

        # === ПРАВАЯ ОСНОВНАЯ ОБЛАСТЬ ===
        main_area = ctk.CTkFrame(self, fg_color="transparent")
        main_area.grid(row=0, column=1, sticky="nsew", padx=12, pady=12)
        main_area.grid_rowconfigure(1, weight=1)
        main_area.grid_columnconfigure(0, weight=1)

        summary_frame = ctk.CTkFrame(main_area)
        summary_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        summary_frame.grid_columnconfigure(0, weight=1)

        self.players_summary_lbl = ctk.CTkLabel(
            summary_frame,
            text="Добавь игроков слева и нажми «Подобрать маршрут».",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
            justify="left",
        )
        self.players_summary_lbl.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))

        self.route_summary_lbl = ctk.CTkLabel(
            summary_frame,
            text="Наведи на любой заголовок колонки для пояснения • Двойной клик копирует карту • ПКМ — меню.",
            font=ctk.CTkFont(size=12),
            text_color="gray75",
            anchor="w",
        )
        self.route_summary_lbl.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))

        self.show_all_var = tk.BooleanVar(value=False)
        chk_all = ctk.CTkCheckBox(
            summary_frame,
            text="Показать все подходящие\n(не только до цели)",
            variable=self.show_all_var,
            command=self._schedule_reapply,
        )
        chk_all.grid(row=0, column=1, rowspan=2, padx=12, pady=8)
        attach_tip(
            chk_all,
            "Если включено — покажет и запасные карты сверх цели (они будут приглушённого цвета).",
        )

        # Таблица результатов (синий / светло-синий)
        table_container = ctk.CTkFrame(main_area)
        table_container.grid(row=1, column=0, sticky="nsew")
        table_container.grid_rowconfigure(0, weight=1)
        table_container.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "DDNet.Treeview",
            background="#1b2c44",
            foreground="#f2f6fc",
            fieldbackground="#1b2c44",
            rowheight=28,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "DDNet.Treeview.Heading",
            background="#143661",
            foreground="#ffffff",
            relief="flat",
            padding=(4, 6),
            font=("Segoe UI", 10, "bold"),
        )
        style.map("DDNet.Treeview.Heading", background=[("active", "#1f4f8c")])
        style.map("DDNet.Treeview", background=[("selected", "#356cb5")], foreground=[("selected", "#ffffff")])

        self.tree = ttk.Treeview(
            table_container, columns=TABLE_COLUMNS, show="headings", style="DDNet.Treeview", selectmode="browse"
        )

        headings = [
            ("num", "№", 42, "center", False),
            ("map", "Карта", 205, "w", True),
            ("category", "Категория", 98, "center", False),
            ("stars", "★", 64, "center", False),
            ("points", "+Очки", 58, "center", False),
            ("entry", "Порог входа", 92, "center", False),
            ("median", "Медиана", 82, "center", False),
            ("time", "Время", 74, "center", False),
            ("duo", "Дуо %", 60, "center", False),
            ("released", "Релиз", 84, "center", False),
            ("mechanics", "Механики", 225, "w", True),
        ]
        for col, title, width, anchor, stretch in headings:
            self.tree.heading(col, text=title, command=lambda c=col: self._sort_table_by_column(c))
            self.tree.column(col, width=width, minwidth=36, anchor=anchor, stretch=stretch)

        # Порядное чередование: синий / светло-синий (+ приглушённый для карт сверх цели)
        self.tree.tag_configure("odd", background="#1b2c44", foreground="#f2f6fc")
        self.tree.tag_configure("even", background="#253b59", foreground="#f2f6fc")
        self.tree.tag_configure("extra", background="#151e2b", foreground="#8495ab")

        TreeToolTip(self.tree)

        vsb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=(4, 0))
        vsb.grid(row=0, column=1, sticky="ns", pady=(4, 0), padx=(0, 4))
        hsb.grid(row=1, column=0, sticky="ew", padx=(4, 0), pady=(0, 4))

        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._on_tree_right_click)

        self.context_menu = tk.Menu(self, tearoff=0, bg="#1b2c44", fg="#f2f6fc", activebackground="#356cb5")
        self.context_menu.add_command(label="Копировать название карты", command=self._copy_selected_map)
        self.context_menu.add_command(label="Открыть карту на ddnet.org", command=self._open_selected_on_web)

        bottom_bar = ctk.CTkFrame(main_area, fg_color="transparent")
        bottom_bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        bottom_bar.grid_columnconfigure(3, weight=1)

        ctk.CTkButton(
            bottom_bar, text="Копировать карту", width=140, height=30, command=self._copy_selected_map
        ).grid(row=0, column=0, padx=(0, 8))

        ctk.CTkButton(
            bottom_bar, text="Открыть на ddnet.org", width=155, height=30, command=self._open_selected_on_web
        ).grid(row=0, column=1, padx=(0, 8))

        ctk.CTkButton(
            bottom_bar, text="Экспорт (.txt)", width=125, height=30, command=self._export_route
        ).grid(row=0, column=2, padx=(0, 12))

        self.status_lbl = ctk.CTkLabel(bottom_bar, text="Готово.", anchor="e", text_color="gray75")
        self.status_lbl.grid(row=0, column=3, sticky="ew")

    def _build_range_row(self, parent, row_idx: int, label_text: str, min_var, max_var, tip_text: str):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.grid(row=row_idx, column=0, sticky="ew", pady=2)
        lbl = ctk.CTkLabel(row, text=label_text, font=ctk.CTkFont(size=11))
        lbl.pack(side="left")
        attach_tip(lbl, tip_text)

        e_max = ctk.CTkEntry(row, textvariable=max_var, width=64, height=24, placeholder_text="до")
        e_max.pack(side="right")
        ctk.CTkLabel(row, text="—", text_color="gray65").pack(side="right", padx=3)
        e_min = ctk.CTkEntry(row, textvariable=min_var, width=64, height=24, placeholder_text="от")
        e_min.pack(side="right")

        e_min.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        e_max.bind("<KeyRelease>", lambda _e: self._schedule_reapply())

    # ------------------------------------------------------------------
    # Управление динамическим списком игроков (1..10)
    # ------------------------------------------------------------------
    def _add_player_row(self, nick: str = "", target: str = ""):
        if len(self.player_rows) >= MAX_PLAYERS:
            return
        idx = len(self.player_rows) + 1
        nick_var = tk.StringVar(value=nick)
        target_var = tk.StringVar(value=target)

        nick_entry = ctk.CTkEntry(
            self.players_list_frame, textvariable=nick_var, height=26,
            placeholder_text="Твой ник" if idx == 1 else f"Друг #{idx - 1}",
        )
        target_entry = ctk.CTkEntry(
            self.players_list_frame, textvariable=target_var, height=26,
            placeholder_text="10000" if idx == 1 else "необяз.",
        )

        row_data = {
            "nick_var": nick_var,
            "target_var": target_var,
            "nick_entry": nick_entry,
            "target_entry": target_entry,
            "remove_btn": None,
        }

        if idx > 1:
            rem_btn = ctk.CTkButton(
                self.players_list_frame, text="✕", width=26, height=26,
                fg_color="#4a2c2c", hover_color="#6e3636",
                command=lambda r=row_data: self._remove_player_row(r),
            )
            row_data["remove_btn"] = rem_btn

        self.player_rows.append(row_data)
        self._relayout_player_rows()

    def _remove_player_row(self, row_data: dict):
        if len(self.player_rows) <= 1:
            return
        row_data["nick_entry"].destroy()
        row_data["target_entry"].destroy()
        if row_data["remove_btn"] is not None:
            row_data["remove_btn"].destroy()
        self.player_rows.remove(row_data)
        self._relayout_player_rows()
        self._schedule_reapply()

    def _relayout_player_rows(self):
        for i, row_data in enumerate(self.player_rows, start=1):
            row_data["nick_entry"].grid(row=i, column=0, sticky="ew", padx=(0, 4), pady=2)
            row_data["target_entry"].grid(row=i, column=1, sticky="ew", padx=(4, 4), pady=2)
            if row_data["remove_btn"] is not None:
                row_data["remove_btn"].grid(row=i, column=2, padx=(2, 0), pady=2)

        if len(self.player_rows) >= MAX_PLAYERS:
            self.add_player_btn.configure(state="disabled", text="Макс. 10")
        else:
            self.add_player_btn.configure(state="normal", text=f"+ Друг ({len(self.player_rows)}/{MAX_PLAYERS})")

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

    def _on_min_duo_slider(self, val: float):
        v = int(val)
        if v > int(self.max_duo_var.get()):
            self.max_duo_var.set(v)
        self._refresh_duo_labels()
        self._schedule_reapply()

    def _on_max_duo_slider(self, val: float):
        v = int(val)
        if v < int(self.min_duo_var.get()):
            self.min_duo_var.set(v)
        self._refresh_duo_labels()
        self._schedule_reapply()

    def _refresh_duo_labels(self):
        self.min_duo_lbl.configure(text=f"Дуо % от: {int(self.min_duo_var.get())}% (?)")
        self.max_duo_lbl.configure(text=f"Дуо % до: {int(self.max_duo_var.get())}% (?)")

    def _refresh_slider_labels(self):
        self.w_skill_lbl.configure(text=f"Важность лёгкости: {self.w_skill_var.get():.1f} (?)")
        self.w_time_lbl.configure(text=f"Важность скорости: {self.w_time_var.get():.1f} (?)")
        self.alpha_lbl.configure(text=f"Ориентир скилла: {int(round(self.alpha_var.get() * 100))}% (?)")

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
            self.status_lbl.configure(text="Локальный maps_rating.json не найден. Укажи URL GitHub в ⚙.")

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
    def _parse_float_opt(self, s: str) -> float | None:
        s = s.strip()
        if not s:
            return None
        try:
            return float(s.replace(",", "."))
        except ValueError:
            return None

    def _collect_players_input(self) -> list[tuple[str, int | None]]:
        players = []
        seen = set()
        for row in self.player_rows:
            nick = row["nick_var"].get().strip()
            t_str = row["target_var"].get().strip()
            if not nick or nick in seen:
                continue
            seen.add(nick)
            if not t_str:
                target = None
            else:
                try:
                    target = int(t_str)
                except ValueError:
                    raise ValueError(f"Цель для игрока '{nick}' должна быть целым числом или пустой.")
            players.append((nick, target))
        return players

    def on_search_clicked(self):
        if self.is_busy:
            return
        if not self.all_maps:
            messagebox.showwarning("Нет базы карт", "Файл maps_rating.json ещё не загружен.")
            return

        try:
            players_input = self._collect_players_input()
        except ValueError as e:
            messagebox.showwarning("Ошибка ввода", str(e))
            return

        if not players_input:
            messagebox.showwarning("Не указан ник", "Введи хотя бы один ник в DDNet.")
            return

        if all(tgt is None for _, tgt in players_input):
            messagebox.showwarning("Не указана цель", "Укажи цель по поинтам хотя бы одному игроку.")
            return

        self._save_config()
        self.is_busy = True
        self.search_btn.configure(state="disabled", text="Загрузка профилей...")

        threading.Thread(
            target=self._search_worker,
            args=(players_input,),
            daemon=True,
        ).start()

    def _search_worker(self, players_input: list[tuple[str, int | None]]):
        try:
            results = []
            total = len(players_input)
            for idx, (nick, target) in enumerate(players_input, start=1):
                self.after(0, lambda i=idx, t=total, n=nick: self.status_lbl.configure(
                    text=f"Загружаем профиль {i}/{t}: {n}..."
                ))
                pts, done = self._fetch_player_cached(nick)
                results.append((nick, target, pts, done))

            self.after(0, lambda: self._finish_search(results))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_search_error(err))

    def _on_search_error(self, err: str):
        self.is_busy = False
        self.search_btn.configure(state="normal", text="Подобрать маршрут")
        self.status_lbl.configure(text=f"Ошибка: {err}")
        messagebox.showerror("Ошибка загрузки профиля", err)

    def _reapply_if_cached(self):
        self._reapply_job = None
        try:
            players_input = self._collect_players_input()
        except ValueError:
            return
        if not players_input or all(tgt is None for _, tgt in players_input):
            return
        if any(nick not in self.player_cache for nick, _ in players_input):
            return

        results = []
        for nick, target in players_input:
            _, pts, done = self.player_cache[nick]
            results.append((nick, target, pts, done))
        self._finish_search(results)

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
            candidates.sort(
                key=lambda m: m["points"] / (0.2 + combined_cost(m)),
                reverse=True,
            )

    def _finish_search(self, results: list[tuple[str, int | None, int, set[str]]]):
        self.is_busy = False
        self.search_btn.configure(state="normal", text="Подобрать маршрут")

        summary_parts = []
        max_needed = 0
        combined_done: set[str] = set()
        include_no_target = self.include_no_target_done_var.get()

        for nick, target, pts, done in results:
            if target is not None:
                needed = max(0, target - pts)
                if needed > max_needed:
                    max_needed = needed
                summary_parts.append(f"{nick}: {pts:,} → {target:,} (+{needed:,})")
                combined_done |= done
            else:
                summary_parts.append(f"{nick}: {pts:,} pts (помощь)")
                if include_no_target:
                    combined_done |= done

        lines = ["   |   ".join(summary_parts[i:i + 3]) for i in range(0, len(summary_parts), 3)]
        self.players_summary_lbl.configure(text="\n".join(lines))

        if max_needed == 0:
            self.last_route_maps = []
            self.route_map_names = set()
            self._populate_table([])
            self.route_summary_lbl.configure(text="Все заданные цели по поинтам уже выполнены!")
            self.status_lbl.configure(text="Готово.")
            return

        allowed_cats = {cat.lower() for cat, var in self.cat_vars.items() if var.get()}
        if len(results) >= 2 and self.auto_exclude_solo_var.get():
            allowed_cats.discard("solo")

        req_mechs = {k for k, v in self.mech_vars.items() if v.get() == "+"}
        exc_mechs = {k for k, v in self.mech_vars.items() if v.get() == "−"}
        min_duo = float(self.min_duo_var.get())
        max_duo = float(self.max_duo_var.get())
        hide_zero = self.hide_zero_var.get()

        min_time_m = self._parse_float_opt(self.min_time_var.get())
        max_time_m = self._parse_float_opt(self.max_time_var.get())
        min_time_sec = min_time_m * 60.0 if (min_time_m is not None and min_time_m > 0) else None
        max_time_sec = max_time_m * 60.0 if (max_time_m is not None and max_time_m > 0) else None

        min_skill = self._parse_float_opt(self.min_skill_var.get())
        max_skill = self._parse_float_opt(self.max_skill_var.get())
        min_pts = self._parse_float_opt(self.min_pts_var.get())
        max_pts = self._parse_float_opt(self.max_pts_var.get())

        candidates = []
        for m in self.all_maps:
            if m["map"] in combined_done:
                continue
            if hide_zero and m["points"] <= 0:
                continue
            if m["category"].lower() not in allowed_cats:
                continue
            if m["duo_percent"] < min_duo or m["duo_percent"] > max_duo:
                continue
            if min_time_sec is not None and m["median_time_sec"] < min_time_sec:
                continue
            if max_time_sec is not None and m["median_time_sec"] > max_time_sec:
                continue
            if min_skill is not None and m["median_skill_pts"] < min_skill:
                continue
            if max_skill is not None and m["median_skill_pts"] > max_skill:
                continue
            if min_pts is not None and m["points"] < min_pts:
                continue
            if max_pts is not None and m["points"] > max_pts:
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
        route_names = set()
        gained = 0
        total_time_sec = 0.0
        target_reached = False
        route_count = 0

        for m in candidates:
            if not show_all and target_reached:
                break
            selected.append(m)
            if not target_reached:
                route_names.add(m["map"])
                gained += m["points"]
                total_time_sec += m["median_time_sec"]
                route_count += 1
                if gained >= max_needed:
                    target_reached = True

        self.last_route_maps = selected
        self.route_map_names = route_names
        self.col_sort_reverse.clear()
        self._populate_table(selected)

        if target_reached:
            self.route_summary_lbl.configure(
                text=f"Маршрут до цели: {route_count} карт (+{gained:,} pts, суммарно ~{format_duration(total_time_sec)}). "
                     f"Показано в таблице: {len(selected)}"
            )
        else:
            self.route_summary_lbl.configure(
                text=f"Подходящие карты закончились: можно добрать +{gained:,} из +{max_needed:,} pts ({len(selected)} карт)."
            )

        self.status_lbl.configure(text=f"Подходящих карт: {len(candidates)} | Игроков в группе: {len(results)}")

    def _populate_table(self, rows: list[dict]):
        self.displayed_rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        for idx, m in enumerate(rows, 1):
            mechs_str = ", ".join(MECHANIC_LABELS.get(t, t) for t in m.get("mechanics", []))
            in_route = m["map"] in self.route_map_names
            tag = ("even" if idx % 2 == 0 else "odd") if in_route else "extra"
            self.tree.insert(
                "",
                "end",
                tags=(tag,),
                values=(
                    idx,
                    m["map"],
                    m["category"],
                    format_stars(int(m["stars"])),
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

    def _copy_selected_map(self):
        m_name = self._get_selected_map_name()
        if not m_name:
            messagebox.showinfo("Выбери карту", "Кликни на строку с картой в таблице.")
            return
        self.clipboard_clear()
        self.clipboard_append(m_name)
        self.status_lbl.configure(text=f"Скопировано в буфер: {m_name}")

    def _on_tree_double_click(self, _event):
        if self._get_selected_map_name():
            self._copy_selected_map()

    def _on_tree_right_click(self, event):
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self.context_menu.tk_popup(event.x_root, event.y_root)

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
