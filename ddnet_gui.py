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

MECHANICS_LIST = [
    ("rifle", "Laser / Rifle", "Laser / Rifle"),
    ("grenade", "Grenade", "Grenade"),
    ("shotgun", "Shotgun", "Shotgun"),
    ("jetpack", "Jetpack", "Jetpack"),
    ("walljump", "Walljump", "Walljump"),
    ("dragger", "Dragger", "Dragger"),
    ("dfreeze", "Deep Freeze", "Deep Freeze"),
    ("ehook", "Endless Hook", "Endless Hook"),
    ("tele_laser", "Tele-Laser", "Tele-Laser"),
    ("tele_gun", "Tele-Gun", "Tele-Gun"),
    ("tele_grenade", "Tele-Grenade", "Tele-Grenade"),
    ("ninja", "Ninja", "Ninja"),
    ("plasma", "Plasma", "Plasma"),
    ("solo_part", "Solo-части", "Solo parts"),
    ("oldlaser", "Oldschool Laser", "Oldschool Laser"),
    ("crazy_shotgun", "Crazy Shotgun", "Crazy Shotgun"),
    ("tune", "Tune-зоны", "Tune zones"),
]

# key -> (ru_label, en_label, (skill_bias, w_time, alpha) or None)
SORT_MODES = [
    ("balance", "Баланс: Профит (очки / усилия)", "Balanced: Profit (pts / effort)", (1.0, 1.0, 0.6)),
    ("speed", "Спид-гринд (быстрее добить очки)", "Speed-grind (faster points)", (0.4, 1.8, 0.5)),
    ("chill", "Чилл-гринд (проще, пусть и дольше)", "Chill-grind (easier maps)", (1.8, 0.3, 0.7)),
    ("hard_profit", "Хард-профит (сложные + очки)", "Hard profit (challenging + pts)", (-1.0, 0.3, 0.6)),
    ("pts_hour", "Очки в час (макс. pts/час)", "Points per hour (pts/h)", None),
    ("easy_fast", "Лёгкие и быстрые (мин. усилий)", "Easy & fast (min effort)", (1.0, 1.0, 0.6)),
    ("easy_med", "От самых лёгких (медиана скилла)", "Easiest first (median skill)", (1.0, 0.0, 1.0)),
    ("easy_entry", "От самых лёгких (порог входа)", "Easiest first (entry skill)", (1.0, 0.0, 0.0)),
    ("hardest", "Сначала самые сложные (челлендж)", "Hardest first (challenge)", (-1.0, 0.0, 0.6)),
    ("fat", "Сначала жирные (больше очков за карту)", "Highest points per map", None),
    ("newest", "Сначала новые карты (по дате релиза)", "Newest maps first", None),
    ("custom", "Свой баланс (по слайдерам)", "Custom balance (sliders)", None),
]
SORT_PRESETS = {k: p for k, _, _, p in SORT_MODES}

TABLE_COLUMNS = (
    "num", "map", "category", "stars", "points",
    "entry", "median", "time", "duo", "released", "mechanics"
)

I18N = {
    "ru": {
        "app_title": "DDNet Route & Difficulty Planner",
        "lang_label": "Язык:",
        "players_hdr": "Игроки и цели (?)",
        "players_tip": (
            "Можно указать от 1 до 10 игроков.\n"
            "• Поле «Цель» можно оставить пустым для друга, если поинты нужны только тебе.\n"
            "• Карты будут подобраны так, чтобы подходить всей компании сразу."
        ),
        "add_friend": "+ Друг",
        "max_10": "Макс. 10",
        "add_friend_tip": "Добавить ещё одного игрока (максимум 10).",
        "nick_col": "Ник DDNet",
        "target_col": "Цель (pts)",
        "nick_ph_1": "Твой ник",
        "nick_ph_n": "Друг #{n}",
        "target_ph_1": "10000",
        "target_ph_n": "необяз.",
        "inc_no_tgt": "Учитывать пройденное у друзей без цели",
        "inc_no_tgt_tip": (
            "Если включено — исключаются карты, которые уже прошёл любой из добавленных игроков.\n"
            "Если выключено — не учитываются пройденные карты тех, у кого поле «Цель» пустое."
        ),
        "sort_hdr": "Как подбирать маршрут (?)",
        "sort_tip": (
            "Режим определяет порядок карт в списке:\n"
            "• Баланс: максимум поинтов за единицу сложности и времени.\n"
            "• Спид-гринд: упор на самые быстрые карты.\n"
            "• Чилл-гринд: упор на самые лёгкие карты.\n"
            "• Хард-профит / Сложные: выводят наверх сложные карты для челленджа.\n"
            "• Очки в час: сколько поинтов в среднем приносит карта в час."
        ),
        "bias_easy": "Упор на лёгкость: +{v:.1f} (?)",
        "bias_zero": "Скилл не важен: 0.0 (?)",
        "bias_hard": "Упор на сложность: {v:.1f} (?)",
        "bias_tip": (
            "Направление приоритета по скиллу:\n"
            "• Справа (> 0): упор на лёгкие карты (проще пройти).\n"
            "• Центр (0.0): сложность не влияет на порядок.\n"
            "• Слева (< 0): упор на сложные карты (челлендж / пропуск лёгких)."
        ),
        "speed_lbl": "Важность скорости: {v:.1f} (?)",
        "speed_tip": (
            "Насколько сильно избегать долгих карт.\n"
            "0.0 = длительность карты не важна.\n"
            "2.0 = приоритет коротким картам (быстрый гринд за вечер)."
        ),
        "alpha_lbl": "Ориентир скилла: {v}% (?)",
        "alpha_tip": (
            "Какой показатель сложности важнее в расчётах:\n"
            "• 0% = только «Порог входа» (минимум pts, с которым карту начинают проходить).\n"
            "• 100% = только «Медиана» (типичный уровень игрока, уверенно проходящего карту).\n"
            "• 60% = 40% порога + 60% медианы: баланс между «реально пройти» и «без лишней боли»."
        ),
        "min_duo_lbl": "Дуо % от: {v}% (?)",
        "min_duo_tip": (
            "Минимальный % прохождений карты вдвоём (в teamrace).\n"
            "Полезно при игре с другом/дамми: поставьте 50%+, чтобы отсечь карты, рассчитанные на 3–5 игроков.\n"
            "У Solo и Race карт значение всегда 0%."
        ),
        "max_duo_lbl": "Дуо % до: {v}% (?)",
        "max_duo_tip": (
            "Максимальный % прохождений вдвоём.\n"
            "Поставьте 25–30% (и уберите Solo/Dummy/Race), если ищете карты для пати из 3+ игроков."
        ),
        "range_time": "Время (мин) (?):",
        "range_time_tip": "Фильтр по медианному времени прохождения карты (в минутах). Пусто = без ограничения.",
        "range_skill": "Скилл медиана (?):",
        "range_skill_tip": "Фильтр по медианному скиллу карты (в поинтах).",
        "range_pts": "Очки карты (?):",
        "range_pts_tip": "Фильтр по количеству поинтов, которые дают за прохождение карты (например: от 8 до 25).",
        "ph_from": "от",
        "ph_to": "до",
        "hide_zero": "Скрыть карты на 0 pts (Fun)",
        "hide_zero_tip": "Исключить карты, за которые не дают рейтинговые очки.",
        "auto_solo": "Авто-исключать Solo, если игроков >= 2",
        "auto_solo_tip": "При поиске маршрута для 2+ друзей автоматически убирает категорию Solo.",
        "tab_cats": "Категории",
        "tab_mechs": "Механики",
        "btn_all": "Все",
        "btn_chill": "Без тяжёлых",
        "btn_clear": "Сброс",
        "mech_hint": "• не важно  |  + нужна  |  − без неё (?)",
        "mech_tip": (
            "Фильтр по тайлам/оружию внутри самой карты (из mapinfo):\n"
            "• не важно\n"
            "+ на карте обязательно должна быть эта механика\n"
            "− скрыть карты с этой механикой"
        ),
        "btn_search": "Подобрать маршрут",
        "btn_search_loading": "Загрузка профилей...",
        "btn_search_tip": "Загрузить профили игроков с ddnet.org и построить оптимальный маршрут.",
        "btn_refresh": "Обновить базу карт",
        "btn_refresh_cd": "Обновить ({s}с)",
        "btn_refresh_tip": "Скачать свежий maps_rating.json с GitHub (кулдаун 60 сек).",
        "cfg_tip": "Настройки ссылки на GitHub и срока жизни локального кэша (TTL).",
        "cache_missing": "База карт: локальный файл не найден",
        "cache_status": "База: {n} карт | обновлена {age}",
        "summary_empty": "Добавь игроков слева и нажми «Подобрать маршрут».",
        "summary_hint": "Наведи на любой заголовок колонки для пояснения • Двойной клик копирует карту • ПКМ — меню.",
        "show_all": "Показать все подходящие\n(не только до цели)",
        "show_all_tip": "Если включено — покажет и запасные карты сверх цели (они будут приглушённого цвета).",
        "col_num": "№",
        "col_map": "Карта",
        "col_category": "Категория",
        "col_stars": "★",
        "col_points": "+Очки",
        "col_entry": "Порог входа",
        "col_median": "Медиана",
        "col_time": "Время",
        "col_duo": "Дуо %",
        "col_released": "Релиз",
        "col_mechanics": "Механики",
        "col_tip_num": "Порядковый номер карты в подобранном маршруте.\nКлик по «№» возвращает исходный порядок сортировки.",
        "col_tip_map": "Точное название карты в DDNet.\nДвойной клик по строке копирует название в буфер обмена.",
        "col_tip_category": "Официальная категория сервера (Novice, Moderate, Brutal, Insane, Dummy, Oldschool, Solo и др.).",
        "col_tip_stars": "Официальные звёзды сложности от маппера (0–5★).\nЧасто не отражают реальную сложность — смотри соседние колонки скилла.",
        "col_tip_points": "Количество рейтинговых очков (pts), которое даётся за прохождение карты.",
        "col_tip_entry": "Порог входа (15-й перцентиль): минимум поинтов, с которым игроки реально начинают проходить карту\n(очищено от твинков, паровозиков и приведено к современным очкам).",
        "col_tip_median": "Медианный скилл (50-й перцентиль): сколько поинтов в среднем у типичного игрока, проходящего карту.",
        "col_tip_time": "Медианное время первого прохождения карты игроками.",
        "col_tip_duo": "Процент командных финишей ровно вдвоём (из teamrace).\nМалый % на кооп-картах обычно значит, что карта рассчитана на 3–5 игроков.",
        "col_tip_released": "Дата выхода карты в базе DDNet (используется для инфляции очков и сортировки новинок).",
        "col_tip_mechanics": "Игровые тайлы и оружие на карте (из mapinfo).\nНаведи на ячейку, если список обрезался.",
        "mech_cell_prefix": "Механики карты:",
        "ctx_copy": "Копировать название карты",
        "ctx_open": "Открыть карту на ddnet.org",
        "btn_copy": "Копировать карту",
        "btn_web": "Открыть на ddnet.org",
        "btn_export": "Экспорт (.txt)",
        "status_ready": "Готово.",
        "status_fetching": "Загружаем профиль {i}/{t}: {n}...",
        "status_copied": "Скопировано в буфер: {m}",
        "status_found": "Подходящих карт: {n} | Игроков в группе: {p}",
        "goals_done": "Все заданные цели по поинтам уже выполнены!",
        "route_done": "Маршрут до цели: {c} карт (+{g} pts, суммарно ~{t}). Показано в таблице: {s}",
        "route_partial": "Подходящие карты закончились: можно добрать +{g} из +{need} pts ({s} карт).",
        "help_tag": "помощь",
        "err_no_db": "Файл maps_rating.json ещё не загружен.",
        "err_no_nick": "Введи хотя бы один ник в DDNet.",
        "err_no_target": "Укажи цель по поинтам хотя бы одному игроку.",
        "err_target_int": "Цель для игрока '{n}' должна быть целым числом или пустой.",
        "err_select_map": "Кликни на строку с картой в таблице.",
        "err_empty_export": "Сначала подбери маршрут.",
        "saved_ok": "Маршрут сохранён: {p}",
        "settings_title": "Настройки источника и кэша",
        "settings_url": "Raw URL файла maps_rating.json на GitHub:",
        "settings_ttl": "Автообновление кэша базы (TTL):",
        "ttl_24": "24 часа",
        "ttl_168": "7 дней (168 ч)",
        "btn_save": "Сохранить",
        "age_now": "только что",
        "age_min": "{n} мин назад",
        "age_hr": "{n} ч назад",
        "age_day": "{n} дн назад",
        "dur_s": "{s}с",
        "dur_m": "{m}м",
        "dur_hm": "{h}ч {m:02d}м",
    },
    "en": {
        "app_title": "DDNet Route & Difficulty Planner",
        "lang_label": "Lang:",
        "players_hdr": "Players & Targets (?)",
        "players_tip": (
            "Add from 1 to 10 players.\n"
            "• Leave «Target» empty for a friend if only you need points.\n"
            "• Recommended maps will be uncompleted by the whole group."
        ),
        "add_friend": "+ Friend",
        "max_10": "Max 10",
        "add_friend_tip": "Add another player (up to 10).",
        "nick_col": "DDNet Nick",
        "target_col": "Target (pts)",
        "nick_ph_1": "Your nick",
        "nick_ph_n": "Friend #{n}",
        "target_ph_1": "10000",
        "target_ph_n": "optional",
        "inc_no_tgt": "Exclude maps beaten by friends without target",
        "inc_no_tgt_tip": (
            "When enabled, skips maps finished by ANY listed player.\n"
            "When disabled, ignores finished maps of players with an empty target."
        ),
        "sort_hdr": "Route Sorting (?)",
        "sort_tip": (
            "Controls how maps are prioritized:\n"
            "• Balanced: best points per skill & time effort.\n"
            "• Speed-grind: favors short maps.\n"
            "• Chill-grind: favors lower-skill maps.\n"
            "• Hard profit / Hardest: pushes challenging maps to the top.\n"
            "• Points per hour: average points gained per hour."
        ),
        "bias_easy": "Prefer easier: +{v:.1f} (?)",
        "bias_zero": "Skill neutral: 0.0 (?)",
        "bias_hard": "Prefer harder: {v:.1f} (?)",
        "bias_tip": (
            "Skill priority direction:\n"
            "• Right (> 0): favor easier maps.\n"
            "• Center (0.0): skill doesn't affect ranking.\n"
            "• Left (< 0): favor harder maps (challenge / skip easy ones)."
        ),
        "speed_lbl": "Speed importance: {v:.1f} (?)",
        "speed_tip": (
            "How strongly to avoid long maps.\n"
            "0.0 = map duration doesn't matter.\n"
            "2.0 = strongly favor quick maps."
        ),
        "alpha_lbl": "Skill reference: {v}% (?)",
        "alpha_tip": (
            "Which difficulty metric weighs more:\n"
            "• 0% = Entry Skill only (15th percentile — minimum pts to beat it).\n"
            "• 100% = Median Skill only (50th percentile — typical finisher skill).\n"
            "• 60% = 40% entry + 60% median: sweet spot between doable and comfortable."
        ),
        "min_duo_lbl": "Duo % min: {v}% (?)",
        "min_duo_tip": (
            "Minimum % of 2-player teamrace finishes.\n"
            "Set 50%+ when playing as a duo/dummy to filter out 3–5 player maps.\n"
            "Solo & Race maps always show 0%."
        ),
        "max_duo_lbl": "Duo % max: {v}% (?)",
        "max_duo_tip": (
            "Maximum % of 2-player teamrace finishes.\n"
            "Set 25–30% (and disable Solo/Dummy/Race) to find maps for 3+ player groups."
        ),
        "range_time": "Time (min) (?):",
        "range_time_tip": "Filter by median completion time (in minutes). Empty = no limit.",
        "range_skill": "Median skill (?):",
        "range_skill_tip": "Filter by map's median skill points.",
        "range_pts": "Map points (?):",
        "range_pts_tip": "Filter by points awarded for beating the map (e.g. 8 to 25).",
        "ph_from": "min",
        "ph_to": "max",
        "hide_zero": "Hide 0-pt maps (Fun)",
        "hide_zero_tip": "Exclude maps that award 0 rank points.",
        "auto_solo": "Auto-exclude Solo when players >= 2",
        "auto_solo_tip": "Automatically excludes Solo category when searching for 2+ players.",
        "tab_cats": "Categories",
        "tab_mechs": "Mechanics",
        "btn_all": "All",
        "btn_chill": "No Brutal+",
        "btn_clear": "Clear",
        "mech_hint": "• any  |  + require  |  − exclude (?)",
        "mech_tip": (
            "Filter by map tiles/weapons (from mapinfo):\n"
            "• don't care\n"
            "+ map must contain this mechanic\n"
            "− hide maps with this mechanic"
        ),
        "btn_search": "Find Route",
        "btn_search_loading": "Fetching profiles...",
        "btn_search_tip": "Fetch player profiles from ddnet.org and build the optimal route.",
        "btn_refresh": "Update map DB",
        "btn_refresh_cd": "Update ({s}s)",
        "btn_refresh_tip": "Download fresh maps_rating.json from GitHub (60s cooldown).",
        "cfg_tip": "Configure GitHub raw URL and local cache TTL.",
        "cache_missing": "Map DB: local file not found",
        "cache_status": "DB: {n} maps | updated {age}",
        "summary_empty": "Add player(s) on the left and click «Find Route».",
        "summary_hint": "Hover any column header for info • Double-click copies map name • Right-click for menu.",
        "show_all": "Show all matching\n(beyond target)",
        "show_all_tip": "When enabled, also shows spare maps beyond your target (dimmed).",
        "col_num": "#",
        "col_map": "Map",
        "col_category": "Category",
        "col_stars": "★",
        "col_points": "+Pts",
        "col_entry": "Entry Skill",
        "col_median": "Median",
        "col_time": "Time",
        "col_duo": "Duo %",
        "col_released": "Released",
        "col_mechanics": "Mechanics",
        "col_tip_num": "Step number in the recommended route.\nClick «#» to restore the original route order.",
        "col_tip_map": "Exact DDNet map name.\nDouble-click any row to copy it to clipboard.",
        "col_tip_category": "Official server category (Novice, Moderate, Brutal, Insane, Dummy, Oldschool, Solo, etc.).",
        "col_tip_stars": "Official mapper star rating (0–5★).\nOften inaccurate — check Entry Skill and Median columns for real difficulty.",
        "col_tip_points": "Rank points (pts) awarded for finishing the map.",
        "col_tip_entry": "Entry Skill (15th percentile): minimum points players usually have when beating this map\n(adjusted for inflation, smurfs and carries filtered out).",
        "col_tip_median": "Median Skill (50th percentile): typical points of players who beat this map.",
        "col_tip_time": "Median time of players' very first completion.",
        "col_tip_duo": "Percentage of 2-player teamrace finishes.\nLow % on coop maps usually means 3–5 players are required.",
        "col_tip_released": "Map release date in DDNet stats (used for point inflation & newest sort).",
        "col_tip_mechanics": "Map tiles & weapons (from mapinfo).\nHover a cell to see the full list if truncated.",
        "mech_cell_prefix": "Map mechanics:",
        "ctx_copy": "Copy map name",
        "ctx_open": "Open on ddnet.org",
        "btn_copy": "Copy map",
        "btn_web": "Open on ddnet.org",
        "btn_export": "Export (.txt)",
        "status_ready": "Ready.",
        "status_fetching": "Fetching profile {i}/{t}: {n}...",
        "status_copied": "Copied to clipboard: {m}",
        "status_found": "Matching maps: {n} | Players in group: {p}",
        "goals_done": "All specified point targets are already reached!",
        "route_done": "Route to target: {c} maps (+{g} pts, est. ~{t}). Rows shown: {s}",
        "route_partial": "Ran out of matching maps: max +{g} of +{need} pts ({s} maps).",
        "help_tag": "helper",
        "err_no_db": "maps_rating.json is not loaded yet.",
        "err_no_nick": "Enter at least one DDNet nickname.",
        "err_no_target": "Specify a point target for at least one player.",
        "err_target_int": "Target for '{n}' must be an integer or empty.",
        "err_select_map": "Select a map row in the table first.",
        "err_empty_export": "Build a route first.",
        "saved_ok": "Route saved: {p}",
        "settings_title": "Source & Cache Settings",
        "settings_url": "GitHub Raw URL for maps_rating.json:",
        "settings_ttl": "Auto-refresh cache TTL:",
        "ttl_24": "24 hours",
        "ttl_168": "7 days (168h)",
        "btn_save": "Save",
        "age_now": "just now",
        "age_min": "{n}m ago",
        "age_hr": "{n}h ago",
        "age_day": "{n}d ago",
        "dur_s": "{s}s",
        "dur_m": "{m}m",
        "dur_hm": "{h}h {m:02d}m",
    },
}


# ==============================================================================
# ВСПОМОГАТЕЛЬНЫЕ КЛАССЫ ПОДСКАЗОК (TOOLTIPS)
# ==============================================================================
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
        wraplength=330,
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


class ToolTip:
    def __init__(self, widget, text: str = "", delay_ms: int = 350):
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
    """Подсказки для заголовков и длинных ячеек ttk.Treeview."""

    def __init__(self, app, tree: ttk.Treeview, delay_ms: int = 350):
        self.app = app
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
            return ("heading", col_name, self.app.lang), self.app.tr(f"col_tip_{col_name}")

        if region == "cell" and col_name in ("mechanics", "map"):
            row_id = self.tree.identify_row(event.y)
            if row_id:
                vals = self.tree.item(row_id, "values")
                if vals and len(vals) > col_idx:
                    val_str = str(vals[col_idx]).strip()
                    if col_name == "mechanics" and val_str:
                        return ("cell", row_id, col_name), f"{self.app.tr('mech_cell_prefix')}\n{val_str}"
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


def format_stars(stars: int) -> str:
    if 0 <= stars <= 5:
        return "★" * stars + "☆" * (5 - stars)
    return f"{stars}★"


class DDNetPlannerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.app_dir = get_app_dir()
        self.rating_path = self.app_dir / RATING_FILENAME
        self.config_path = self.app_dir / CONFIG_FILENAME

        self.config_data = self._load_config()
        self.lang: str = self.config_data.get("lang", "ru")
        if self.lang not in ("ru", "en"):
            self.lang = "ru"

        self.title(self.tr("app_title"))
        self.geometry("1400x860")
        self.minsize(960, 600)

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
        self.current_sort_key: str = "balance"
        self.active_tab: str = "cats"

        self.player_rows: list[dict] = []
        self.tips: dict[str, ToolTip] = {}

        self._build_ui()
        self._apply_language()
        self._load_initial_rating()
        self._tick_cooldown()

    def tr(self, key: str, **kwargs) -> str:
        tmpl = I18N[self.lang].get(key, key)
        return tmpl.format(**kwargs) if kwargs else tmpl

    def _add_tip(self, tip_id: str, widget, text_key: str):
        self.tips[tip_id] = ToolTip(widget, self.tr(text_key))

    def format_duration(self, sec: float) -> str:
        s = max(0, int(round(sec)))
        if s < 60:
            return self.tr("dur_s", s=s)
        h, rem = divmod(s, 3600)
        m, _ = divmod(rem, 60)
        if h > 0:
            return self.tr("dur_hm", h=h, m=m)
        return self.tr("dur_m", m=m)

    def format_age(self, seconds: float) -> str:
        if seconds < 60:
            return self.tr("age_now")
        if seconds < 3600:
            return self.tr("age_min", n=int(seconds // 60))
        if seconds < 86400:
            return self.tr("age_hr", n=int(seconds // 3600))
        return self.tr("age_day", n=int(seconds // 86400))

    def _sort_label_for(self, key: str) -> str:
        idx = 1 if self.lang == "ru" else 2
        for k, ru_l, en_l, _ in SORT_MODES:
            if k == key:
                return ru_l if idx == 1 else en_l
        return SORT_MODES[0][idx]

    def _sort_key_from_label(self, label: str) -> str:
        for k, ru_l, en_l, _ in SORT_MODES:
            if label == ru_l or label == en_l:
                return k
        return "balance"

    # ------------------------------------------------------------------
    # Конфиг
    # ------------------------------------------------------------------
    def _load_config(self) -> dict:
        default = {
            "lang": "ru",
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
        self.config_data["lang"] = self.lang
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
        sidebar.grid_rowconfigure(0, weight=0)
        sidebar.grid_rowconfigure(1, weight=1)
        sidebar.grid_rowconfigure(2, weight=0)
        sidebar.grid_columnconfigure(0, weight=1)

        # Верхняя строка: Переключатель языка
        top_lang_bar = ctk.CTkFrame(sidebar, fg_color="transparent")
        top_lang_bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))
        self.lang_title_lbl = ctk.CTkLabel(
            top_lang_bar, text="DDNet Planner", font=ctk.CTkFont(size=14, weight="bold")
        )
        self.lang_title_lbl.pack(side="left")
        self.lang_seg = ctk.CTkSegmentedButton(
            top_lang_bar,
            values=["RU", "EN"],
            width=88,
            height=26,
            command=self._on_lang_changed,
        )
        self.lang_seg.set(self.lang.upper())
        self.lang_seg.pack(side="right")

        self.scroll_panel = ctk.CTkScrollableFrame(sidebar, fg_color="transparent")
        self.scroll_panel.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2, 0))
        self.scroll_panel.grid_columnconfigure(0, weight=1)

        # 1. Игроки (1..10)
        players_box = ctk.CTkFrame(self.scroll_panel)
        players_box.grid(row=0, column=0, sticky="ew", padx=6, pady=(4, 8))
        players_box.grid_columnconfigure(0, weight=1)

        p_header = ctk.CTkFrame(players_box, fg_color="transparent")
        p_header.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        self.p_hdr_lbl = ctk.CTkLabel(p_header, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.p_hdr_lbl.pack(side="left")
        self._add_tip("players_hdr", self.p_hdr_lbl, "players_tip")

        self.add_player_btn = ctk.CTkButton(
            p_header, text="", width=82, height=24, command=lambda: self._add_player_row("", "")
        )
        self.add_player_btn.pack(side="right")
        self._add_tip("add_friend", self.add_player_btn, "add_friend_tip")

        self.players_list_frame = ctk.CTkFrame(players_box, fg_color="transparent")
        self.players_list_frame.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 4))
        self.players_list_frame.grid_columnconfigure(0, weight=3)
        self.players_list_frame.grid_columnconfigure(1, weight=2)
        self.players_list_frame.grid_columnconfigure(2, weight=0)

        self.nick_col_lbl = ctk.CTkLabel(self.players_list_frame, text="", font=ctk.CTkFont(size=11), text_color="gray75")
        self.nick_col_lbl.grid(row=0, column=0, sticky="w", padx=(2, 4))
        self.target_col_lbl = ctk.CTkLabel(self.players_list_frame, text="", font=ctk.CTkFont(size=11), text_color="gray75")
        self.target_col_lbl.grid(row=0, column=1, sticky="w", padx=(4, 4))

        for p_item in self.config_data.get("players", [])[:MAX_PLAYERS]:
            self._add_player_row(p_item.get("nick", ""), p_item.get("target", ""))

        self.include_no_target_done_var = tk.BooleanVar(value=True)
        self.chk_no_tgt = ctk.CTkCheckBox(
            players_box, text="", variable=self.include_no_target_done_var,
            font=ctk.CTkFont(size=12), command=self._schedule_reapply,
        )
        self.chk_no_tgt.grid(row=2, column=0, sticky="w", padx=10, pady=(2, 8))
        self._add_tip("inc_no_tgt", self.chk_no_tgt, "inc_no_tgt_tip")

        # 2. Сортировка и фильтры диапазонов
        opts_frame = ctk.CTkFrame(self.scroll_panel)
        opts_frame.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))
        opts_frame.grid_columnconfigure(1, weight=1)

        self.s_hdr_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=13, weight="bold"))
        self.s_hdr_lbl.grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(8, 4))
        self._add_tip("sort_hdr", self.s_hdr_lbl, "sort_tip")

        self.sort_var = tk.StringVar(value=self._sort_label_for(self.current_sort_key))
        self.sort_menu = ctk.CTkOptionMenu(
            opts_frame,
            variable=self.sort_var,
            values=[self._sort_label_for(k) for k, _, _, _ in SORT_MODES],
            command=self._on_sort_preset_changed,
        )
        self.sort_menu.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 8))

        # Двусторонний слайдер Сложность (-1.0) <-> Лёгкость (+2.0)
        self.skill_bias_var = tk.DoubleVar(value=1.0)
        self.w_time_var = tk.DoubleVar(value=1.0)
        self.alpha_var = tk.DoubleVar(value=0.6)

        self.skill_bias_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=11))
        self.skill_bias_lbl.grid(row=2, column=0, sticky="w", padx=10)
        self._add_tip("skill_bias", self.skill_bias_lbl, "bias_tip")
        ctk.CTkSlider(
            opts_frame, from_=-1.0, to=2.0, number_of_steps=30, variable=self.skill_bias_var,
            command=lambda v: self._on_weight_slider("skill", v),
        ).grid(row=2, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.w_time_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=11))
        self.w_time_lbl.grid(row=3, column=0, sticky="w", padx=10)
        self._add_tip("w_time", self.w_time_lbl, "speed_tip")
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=2.0, number_of_steps=20, variable=self.w_time_var,
            command=lambda v: self._on_weight_slider("time", v),
        ).grid(row=3, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.alpha_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=11))
        self.alpha_lbl.grid(row=4, column=0, sticky="w", padx=10)
        self._add_tip("alpha", self.alpha_lbl, "alpha_tip")
        ctk.CTkSlider(
            opts_frame, from_=0.0, to=1.0, number_of_steps=10, variable=self.alpha_var,
            command=lambda v: self._on_weight_slider("alpha", v),
        ).grid(row=4, column=1, sticky="ew", padx=(4, 10), pady=2)

        self.min_duo_var = tk.DoubleVar(value=0.0)
        self.max_duo_var = tk.DoubleVar(value=100.0)

        self.min_duo_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=11))
        self.min_duo_lbl.grid(row=5, column=0, sticky="w", padx=10, pady=(4, 0))
        self._add_tip("min_duo", self.min_duo_lbl, "min_duo_tip")
        ctk.CTkSlider(
            opts_frame, from_=0, to=100, number_of_steps=20, variable=self.min_duo_var,
            command=self._on_min_duo_slider,
        ).grid(row=5, column=1, sticky="ew", padx=(4, 10), pady=(4, 2))

        self.max_duo_lbl = ctk.CTkLabel(opts_frame, text="", font=ctk.CTkFont(size=11))
        self.max_duo_lbl.grid(row=6, column=0, sticky="w", padx=10)
        self._add_tip("max_duo", self.max_duo_lbl, "max_duo_tip")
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

        self.range_widgets = []
        self.range_widgets.append(
            self._build_range_row(ranges_frame, 0, "range_time", "range_time_tip", self.min_time_var, self.max_time_var)
        )
        self.range_widgets.append(
            self._build_range_row(ranges_frame, 1, "range_skill", "range_skill_tip", self.min_skill_var, self.max_skill_var)
        )
        self.range_widgets.append(
            self._build_range_row(ranges_frame, 2, "range_pts", "range_pts_tip", self.min_pts_var, self.max_pts_var)
        )

        self.hide_zero_var = tk.BooleanVar(value=True)
        self.chk_zero = ctk.CTkCheckBox(
            opts_frame, text="", variable=self.hide_zero_var, command=self._schedule_reapply
        )
        self.chk_zero.grid(row=8, column=0, columnspan=2, sticky="w", padx=10, pady=2)
        self._add_tip("hide_zero", self.chk_zero, "hide_zero_tip")

        self.auto_exclude_solo_var = tk.BooleanVar(value=True)
        self.chk_solo = ctk.CTkCheckBox(
            opts_frame, text="", variable=self.auto_exclude_solo_var, command=self._schedule_reapply
        )
        self.chk_solo.grid(row=9, column=0, columnspan=2, sticky="w", padx=10, pady=(2, 8))
        self._add_tip("auto_solo", self.chk_solo, "auto_solo_tip")

        # 3. Вкладки Категории / Механики (собственный чистый переключатель с переводом)
        tabs_box = ctk.CTkFrame(self.scroll_panel)
        tabs_box.grid(row=2, column=0, sticky="ew", padx=6, pady=(0, 8))
        tabs_box.grid_columnconfigure(0, weight=1)
        tabs_box.grid_rowconfigure(1, weight=1)

        tab_bar = ctk.CTkFrame(tabs_box, fg_color="transparent")
        tab_bar.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        tab_bar.grid_columnconfigure(0, weight=1)
        tab_bar.grid_columnconfigure(1, weight=1)

        self.tab_cats_btn = ctk.CTkButton(
            tab_bar, text="", height=28, command=lambda: self._switch_tab("cats")
        )
        self.tab_cats_btn.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.tab_mechs_btn = ctk.CTkButton(
            tab_bar, text="", height=28, command=lambda: self._switch_tab("mechs")
        )
        self.tab_mechs_btn.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self.tabs_content = ctk.CTkFrame(tabs_box, fg_color="transparent", height=250)
        self.tabs_content.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.tabs_content.grid_propagate(False)
        self.tabs_content.grid_rowconfigure(0, weight=1)
        self.tabs_content.grid_columnconfigure(0, weight=1)

        # --- Категории ---
        self.cats_frame = ctk.CTkFrame(self.tabs_content, fg_color="transparent")
        self.cats_frame.grid(row=0, column=0, sticky="nsew")

        cat_btn_row = ctk.CTkFrame(self.cats_frame, fg_color="transparent")
        cat_btn_row.pack(fill="x", pady=(0, 6))
        self.btn_cat_all = ctk.CTkButton(cat_btn_row, text="", width=65, height=25, command=self._select_all_cats)
        self.btn_cat_all.pack(side="left", padx=(0, 4))
        self.btn_cat_chill = ctk.CTkButton(cat_btn_row, text="", width=110, height=25, command=self._select_chill_cats)
        self.btn_cat_chill.pack(side="left", padx=4)
        self.btn_cat_clr = ctk.CTkButton(cat_btn_row, text="", width=65, height=25, command=self._clear_all_cats)
        self.btn_cat_clr.pack(side="right")

        cat_grid = ctk.CTkFrame(self.cats_frame, fg_color="transparent")
        cat_grid.pack(fill="both", expand=True)

        self.cat_vars: dict[str, tk.BooleanVar] = {}
        for i, cat in enumerate(ALL_CATEGORIES):
            var = tk.BooleanVar(value=(cat != "Fun"))
            self.cat_vars[cat] = var
            ctk.CTkCheckBox(
                cat_grid, text=cat, variable=var, command=self._schedule_reapply
            ).grid(row=i // 2, column=i % 2, sticky="w", padx=6, pady=3)

        # --- Механики ---
        self.mechs_frame = ctk.CTkFrame(self.tabs_content, fg_color="transparent")
        self.mechs_frame.grid(row=0, column=0, sticky="nsew")

        mech_top = ctk.CTkFrame(self.mechs_frame, fg_color="transparent")
        mech_top.pack(fill="x", pady=(0, 6))
        self.mech_hint_lbl = ctk.CTkLabel(mech_top, text="", font=ctk.CTkFont(size=11))
        self.mech_hint_lbl.pack(side="left")
        self._add_tip("mech_hint", self.mech_hint_lbl, "mech_tip")
        self.btn_mech_rst = ctk.CTkButton(mech_top, text="", width=60, height=24, command=self._reset_mechs)
        self.btn_mech_rst.pack(side="right")

        mech_scroll = ctk.CTkScrollableFrame(self.mechs_frame, height=205)
        mech_scroll.pack(fill="both", expand=True)
        mech_scroll.grid_columnconfigure(0, weight=1)

        self.mech_vars: dict[str, tk.StringVar] = {}
        self.mech_labels_widgets: dict[str, ctk.CTkLabel] = {}
        for idx, (key, ru_lbl, _en_lbl) in enumerate(MECHANICS_LIST):
            lbl = ctk.CTkLabel(mech_scroll, text=ru_lbl, anchor="w")
            lbl.grid(row=idx, column=0, sticky="w", padx=(4, 6), pady=3)
            self.mech_labels_widgets[key] = lbl
            mvar = tk.StringVar(value="•")
            self.mech_vars[key] = mvar
            ctk.CTkSegmentedButton(
                mech_scroll, values=["•", "+", "−"], width=96, height=24, variable=mvar,
                command=lambda _v: self._schedule_reapply(),
            ).grid(row=idx, column=1, sticky="e", padx=4, pady=3)

        self._switch_tab("cats")

        # 4. Закреплённый низ сайдбара
        actions_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        actions_frame.grid(row=2, column=0, sticky="ew", padx=12, pady=(8, 12))
        actions_frame.grid_columnconfigure(0, weight=1)

        self.search_btn = ctk.CTkButton(
            actions_frame, text="", height=40,
            font=ctk.CTkFont(size=14, weight="bold"), command=self.on_search_clicked,
        )
        self.search_btn.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self._add_tip("search_btn", self.search_btn, "btn_search_tip")

        db_row = ctk.CTkFrame(actions_frame, fg_color="transparent")
        db_row.grid(row=1, column=0, sticky="ew")
        db_row.grid_columnconfigure(0, weight=1)

        self.refresh_btn = ctk.CTkButton(
            db_row, text="", height=30, fg_color="#3b3b3b", hover_color="#4f4f4f",
            command=self.on_manual_refresh_clicked,
        )
        self.refresh_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._add_tip("refresh_btn", self.refresh_btn, "btn_refresh_tip")

        cfg_btn = ctk.CTkButton(
            db_row, text="⚙", width=34, height=30, fg_color="#3b3b3b", hover_color="#4f4f4f",
            command=self._open_settings_dialog,
        )
        cfg_btn.grid(row=0, column=1)
        self._add_tip("cfg_btn", cfg_btn, "cfg_tip")

        self.cache_status_lbl = ctk.CTkLabel(
            actions_frame, text="", font=ctk.CTkFont(size=11), text_color="gray70"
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
            summary_frame, text="", font=ctk.CTkFont(size=13, weight="bold"), anchor="w", justify="left"
        )
        self.players_summary_lbl.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))

        self.route_summary_lbl = ctk.CTkLabel(
            summary_frame, text="", font=ctk.CTkFont(size=12), text_color="gray75", anchor="w"
        )
        self.route_summary_lbl.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 8))

        self.show_all_var = tk.BooleanVar(value=False)
        self.chk_all = ctk.CTkCheckBox(
            summary_frame, text="", variable=self.show_all_var, command=self._schedule_reapply
        )
        self.chk_all.grid(row=0, column=1, rowspan=2, padx=12, pady=8)
        self._add_tip("show_all", self.chk_all, "show_all_tip")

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

        col_specs = [
            ("num", 42, "center", False),
            ("map", 205, "w", True),
            ("category", 98, "center", False),
            ("stars", 64, "center", False),
            ("points", 58, "center", False),
            ("entry", 92, "center", False),
            ("median", 82, "center", False),
            ("time", 74, "center", False),
            ("duo", 60, "center", False),
            ("released", 84, "center", False),
            ("mechanics", 225, "w", True),
        ]
        for col, width, anchor, stretch in col_specs:
            self.tree.heading(col, text="", command=lambda c=col: self._sort_table_by_column(c))
            self.tree.column(col, width=width, minwidth=36, anchor=anchor, stretch=stretch)

        self.tree.tag_configure("odd", background="#1b2c44", foreground="#f2f6fc")
        self.tree.tag_configure("even", background="#253b59", foreground="#f2f6fc")
        self.tree.tag_configure("extra", background="#151e2b", foreground="#8495ab")

        TreeToolTip(self, self.tree)

        vsb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=(4, 0))
        vsb.grid(row=0, column=1, sticky="ns", pady=(4, 0), padx=(0, 4))
        hsb.grid(row=1, column=0, sticky="ew", padx=(4, 0), pady=(0, 4))

        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._on_tree_right_click)

        self.context_menu = tk.Menu(self, tearoff=0, bg="#1b2c44", fg="#f2f6fc", activebackground="#356cb5")
        self.context_menu.add_command(label="", command=self._copy_selected_map)
        self.context_menu.add_command(label="", command=self._open_selected_on_web)

        bottom_bar = ctk.CTkFrame(main_area, fg_color="transparent")
        bottom_bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        bottom_bar.grid_columnconfigure(3, weight=1)

        self.btn_copy = ctk.CTkButton(bottom_bar, text="", width=140, height=30, command=self._copy_selected_map)
        self.btn_copy.grid(row=0, column=0, padx=(0, 8))

        self.btn_web = ctk.CTkButton(bottom_bar, text="", width=155, height=30, command=self._open_selected_on_web)
        self.btn_web.grid(row=0, column=1, padx=(0, 8))

        self.btn_export = ctk.CTkButton(bottom_bar, text="", width=125, height=30, command=self._export_route)
        self.btn_export.grid(row=0, column=2, padx=(0, 12))

        self.status_lbl = ctk.CTkLabel(bottom_bar, text="", anchor="e", text_color="gray75")
        self.status_lbl.grid(row=0, column=3, sticky="ew")

    def _build_range_row(self, parent, row_idx: int, label_key: str, tip_key: str, min_var, max_var):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.grid(row=row_idx, column=0, sticky="ew", pady=2)
        lbl = ctk.CTkLabel(row, text="", font=ctk.CTkFont(size=11))
        lbl.pack(side="left")
        self._add_tip(label_key, lbl, tip_key)

        e_max = ctk.CTkEntry(row, textvariable=max_var, width=64, height=24)
        e_max.pack(side="right")
        ctk.CTkLabel(row, text="—", text_color="gray65").pack(side="right", padx=3)
        e_min = ctk.CTkEntry(row, textvariable=min_var, width=64, height=24)
        e_min.pack(side="right")

        e_min.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        e_max.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        return (lbl, label_key, e_min, e_max)

    def _switch_tab(self, tab: str):
        self.active_tab = tab
        if tab == "cats":
            self.cats_frame.tkraise()
            self.tab_cats_btn.configure(fg_color="#1f538d", hover_color="#2a69b0")
            self.tab_mechs_btn.configure(fg_color="#33363d", hover_color="#454952")
        else:
            self.mechs_frame.tkraise()
            self.tab_mechs_btn.configure(fg_color="#1f538d", hover_color="#2a69b0")
            self.tab_cats_btn.configure(fg_color="#33363d", hover_color="#454952")

    # ------------------------------------------------------------------
    # Переключение языка RU <-> EN
    # ------------------------------------------------------------------
    def _on_lang_changed(self, value: str):
        new_lang = value.lower()
        if new_lang not in ("ru", "en") or new_lang == self.lang:
            return
        self.lang = new_lang
        self._save_config()
        self._apply_language()
        if not self._reapply_if_cached():
            self.players_summary_lbl.configure(text=self.tr("summary_empty"))
            self.route_summary_lbl.configure(text=self.tr("summary_hint"))
        else:
            self._populate_table(self.displayed_rows)

    def _apply_language(self):
        self.title(self.tr("app_title"))
        self.p_hdr_lbl.configure(text=self.tr("players_hdr"))
        self.nick_col_lbl.configure(text=self.tr("nick_col"))
        self.target_col_lbl.configure(text=self.tr("target_col"))
        self.chk_no_tgt.configure(text=self.tr("inc_no_tgt"))
        self.s_hdr_lbl.configure(text=self.tr("sort_hdr"))

        self.sort_menu.configure(values=[self._sort_label_for(k) for k, _, _, _ in SORT_MODES])
        self.sort_var.set(self._sort_label_for(self.current_sort_key))

        self._refresh_slider_labels()
        self._refresh_duo_labels()

        for lbl, l_key, e_min, e_max in self.range_widgets:
            lbl.configure(text=self.tr(l_key))
            e_min.configure(placeholder_text=self.tr("ph_from"))
            e_max.configure(placeholder_text=self.tr("ph_to"))

        self.chk_zero.configure(text=self.tr("hide_zero"))
        self.chk_solo.configure(text=self.tr("auto_solo"))

        self.tab_cats_btn.configure(text=self.tr("tab_cats"))
        self.tab_mechs_btn.configure(text=self.tr("tab_mechs"))
        self.btn_cat_all.configure(text=self.tr("btn_all"))
        self.btn_cat_chill.configure(text=self.tr("btn_chill"))
        self.btn_cat_clr.configure(text=self.tr("btn_clear"))
        self.mech_hint_lbl.configure(text=self.tr("mech_hint"))
        self.btn_mech_rst.configure(text=self.tr("btn_clear"))

        idx_lbl = 1 if self.lang == "ru" else 2
        for key, ru_lbl, en_lbl in MECHANICS_LIST:
            self.mech_labels_widgets[key].configure(text=ru_lbl if idx_lbl == 1 else en_lbl)

        self.search_btn.configure(text=self.tr("btn_search_loading" if self.is_busy else "btn_search"))
        self.chk_all.configure(text=self.tr("show_all"))
        self.btn_copy.configure(text=self.tr("btn_copy"))
        self.btn_web.configure(text=self.tr("btn_web"))
        self.btn_export.configure(text=self.tr("btn_export"))
        self.status_lbl.configure(text=self.tr("status_ready"))

        for col in TABLE_COLUMNS:
            self.tree.heading(col, text=self.tr(f"col_{col}"))

        self.context_menu.entryconfigure(0, label=self.tr("ctx_copy"))
        self.context_menu.entryconfigure(1, label=self.tr("ctx_open"))

        # Обновляем плейсхолдеры строк игроков
        for i, row_data in enumerate(self.player_rows, start=1):
            row_data["nick_entry"].configure(
                placeholder_text=self.tr("nick_ph_1") if i == 1 else self.tr("nick_ph_n", n=i - 1)
            )
            row_data["target_entry"].configure(
                placeholder_text=self.tr("target_ph_1") if i == 1 else self.tr("target_ph_n")
            )
        self._relayout_player_rows()

        # Обновляем тексты тултипов
        tip_map = {
            "players_hdr": "players_tip",
            "add_friend": "add_friend_tip",
            "inc_no_tgt": "inc_no_tgt_tip",
            "sort_hdr": "sort_tip",
            "skill_bias": "bias_tip",
            "w_time": "speed_tip",
            "alpha": "alpha_tip",
            "min_duo": "min_duo_tip",
            "max_duo": "max_duo_tip",
            "range_time": "range_time_tip",
            "range_skill": "range_skill_tip",
            "range_pts": "range_pts_tip",
            "hide_zero": "hide_zero_tip",
            "auto_solo": "auto_solo_tip",
            "mech_hint": "mech_tip",
            "search_btn": "btn_search_tip",
            "refresh_btn": "btn_refresh_tip",
            "cfg_btn": "cfg_tip",
            "show_all": "show_all_tip",
        }
        for tid, tkey in tip_map.items():
            if tid in self.tips:
                self.tips[tid].text = self.tr(tkey)

        self._update_cache_label()
        if not self.displayed_rows:
            self.players_summary_lbl.configure(text=self.tr("summary_empty"))
            self.route_summary_lbl.configure(text=self.tr("summary_hint"))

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
            placeholder_text=self.tr("nick_ph_1") if idx == 1 else self.tr("nick_ph_n", n=idx - 1),
        )
        target_entry = ctk.CTkEntry(
            self.players_list_frame, textvariable=target_var, height=26,
            placeholder_text=self.tr("target_ph_1") if idx == 1 else self.tr("target_ph_n"),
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
            self.add_player_btn.configure(state="disabled", text=self.tr("max_10"))
        else:
            self.add_player_btn.configure(
                state="normal", text=f"{self.tr('add_friend')} ({len(self.player_rows)}/{MAX_PLAYERS})"
            )

    # ------------------------------------------------------------------
    # Обработчики пресетов и слайдеров
    # ------------------------------------------------------------------
    def _on_sort_preset_changed(self, choice: str):
        key = self._sort_key_from_label(choice)
        self.current_sort_key = key
        preset = SORT_PRESETS.get(key)
        if preset is not None:
            bias, w_t, alpha = preset
            self._updating_sliders = True
            self.skill_bias_var.set(bias)
            self.w_time_var.set(w_t)
            self.alpha_var.set(alpha)
            self._refresh_slider_labels()
            self._updating_sliders = False
        self._schedule_reapply()

    def _on_weight_slider(self, _which: str, _val: float):
        if self._updating_sliders:
            return
        self._refresh_slider_labels()
        self.current_sort_key = "custom"
        self.sort_var.set(self._sort_label_for("custom"))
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
        self.min_duo_lbl.configure(text=self.tr("min_duo_lbl", v=int(self.min_duo_var.get())))
        self.max_duo_lbl.configure(text=self.tr("max_duo_lbl", v=int(self.max_duo_var.get())))

    def _refresh_slider_labels(self):
        b = round(float(self.skill_bias_var.get()), 1)
        if b > 0.05:
            self.skill_bias_lbl.configure(text=self.tr("bias_easy", v=b))
        elif b < -0.05:
            self.skill_bias_lbl.configure(text=self.tr("bias_hard", v=abs(b)))
        else:
            self.skill_bias_lbl.configure(text=self.tr("bias_zero"))
        self.w_time_lbl.configure(text=self.tr("speed_lbl", v=self.w_time_var.get()))
        self.alpha_lbl.configure(text=self.tr("alpha_lbl", v=int(round(self.alpha_var.get() * 100))))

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
            self.cache_status_lbl.configure(text=self.tr("cache_missing"))
            return
        age = time.time() - self.rating_path.stat().st_mtime
        self.cache_status_lbl.configure(
            text=self.tr("cache_status", n=len(self.all_maps), age=self.format_age(age))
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
            self.status_lbl.configure(text=str(e))
        return False

    def _load_initial_rating(self):
        loaded = self._load_rating_from_disk()
        ttl_sec = max(1, int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))) * 3600

        need_download = (not loaded) or ((time.time() - self.rating_path.stat().st_mtime) >= ttl_sec)
        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if need_download and url:
            self.status_lbl.configure(text="Updating maps_rating.json...")
            threading.Thread(target=self._download_rating_worker, args=(url, False), daemon=True).start()

    def on_manual_refresh_clicked(self):
        elapsed = time.time() - self.last_manual_refresh
        if elapsed < MANUAL_REFRESH_COOLDOWN:
            return
        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if not url:
            return

        self.last_manual_refresh = time.time()
        self.refresh_btn.configure(state="disabled")
        self.status_lbl.configure(text="Downloading maps_rating.json...")
        threading.Thread(target=self._download_rating_worker, args=(url, True), daemon=True).start()

    def _download_rating_worker(self, url: str, manual: bool):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlanner/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Invalid JSON")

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
        self.status_lbl.configure(text=self.tr("status_ready"))
        if manual:
            self._reapply_if_cached()

    def _on_rating_download_error(self, err: str, manual: bool):
        self.status_lbl.configure(text=f"GitHub error: {err}")
        if manual:
            messagebox.showwarning("Error", err)

    def _tick_cooldown(self):
        elapsed = time.time() - self.last_manual_refresh
        if self.last_manual_refresh > 0 and elapsed < MANUAL_REFRESH_COOLDOWN:
            rem = int(MANUAL_REFRESH_COOLDOWN - elapsed) + 1
            self.refresh_btn.configure(state="disabled", text=self.tr("btn_refresh_cd", s=rem))
        else:
            self.refresh_btn.configure(state="normal", text=self.tr("btn_refresh"))
        self.after(1000, self._tick_cooldown)

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------
    def _open_settings_dialog(self):
        win = ctk.CTkToplevel(self)
        win.title(self.tr("settings_title"))
        win.geometry("580x240")
        win.transient(self)
        win.grab_set()

        ctk.CTkLabel(win, text=self.tr("settings_url"), anchor="w").pack(fill="x", padx=16, pady=(14, 4))
        url_var = tk.StringVar(value=self.config_data.get("github_url", DEFAULT_GITHUB_URL))
        ctk.CTkEntry(win, textvariable=url_var).pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(win, text=self.tr("settings_ttl"), anchor="w").pack(fill="x", padx=16, pady=(0, 4))
        ttl_hours = int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))
        ttl_str = self.tr("ttl_168") if ttl_hours >= 168 else self.tr("ttl_24")
        ttl_var = tk.StringVar(value=ttl_str)
        ctk.CTkOptionMenu(win, variable=ttl_var, values=[self.tr("ttl_24"), self.tr("ttl_168")]).pack(
            anchor="w", padx=16, pady=(0, 16)
        )

        def save_and_close():
            self.config_data["github_url"] = url_var.get().strip()
            self.config_data["ttl_hours"] = 168 if ("168" in ttl_var.get() or "7" in ttl_var.get()) else 24
            self._save_config()
            win.destroy()

        ctk.CTkButton(win, text=self.tr("btn_save"), command=save_and_close).pack(pady=(0, 12))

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
                raise ValueError(f"Player '{nick}' not found (404).")
            if e.code == 429:
                raise ValueError("DDNet rate limit (429). Wait a minute.")
            raise ValueError(f"HTTP {e.code} for '{nick}'.")

        if not data or "points" not in data:
            raise ValueError(f"Player '{nick}' not found.")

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
                    raise ValueError(self.tr("err_target_int", n=nick))
            players.append((nick, target))
        return players

    def on_search_clicked(self):
        if self.is_busy:
            return
        if not self.all_maps:
            messagebox.showwarning("Warning", self.tr("err_no_db"))
            return

        try:
            players_input = self._collect_players_input()
        except ValueError as e:
            messagebox.showwarning("Warning", str(e))
            return

        if not players_input:
            messagebox.showwarning("Warning", self.tr("err_no_nick"))
            return

        if all(tgt is None for _, tgt in players_input):
            messagebox.showwarning("Warning", self.tr("err_no_target"))
            return

        self._save_config()
        self.is_busy = True
        self.search_btn.configure(state="disabled", text=self.tr("btn_search_loading"))

        threading.Thread(target=self._search_worker, args=(players_input,), daemon=True).start()

    def _search_worker(self, players_input: list[tuple[str, int | None]]):
        try:
            results = []
            total = len(players_input)
            for idx, (nick, target) in enumerate(players_input, start=1):
                self.after(0, lambda i=idx, t=total, n=nick: self.status_lbl.configure(
                    text=self.tr("status_fetching", i=i, t=t, n=n)
                ))
                pts, done = self._fetch_player_cached(nick)
                results.append((nick, target, pts, done))

            self.after(0, lambda: self._finish_search(results))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_search_error(err))

    def _on_search_error(self, err: str):
        self.is_busy = False
        self.search_btn.configure(state="normal", text=self.tr("btn_search"))
        self.status_lbl.configure(text=err)
        messagebox.showerror("Error", err)

    def _reapply_if_cached(self) -> bool:
        self._reapply_job = None
        try:
            players_input = self._collect_players_input()
        except ValueError:
            return False
        if not players_input or all(tgt is None for _, tgt in players_input):
            return False
        if any(nick not in self.player_cache for nick, _ in players_input):
            return False

        results = []
        for nick, target in players_input:
            _, pts, done = self.player_cache[nick]
            results.append((nick, target, pts, done))
        self._finish_search(results)
        return True

    def _sort_candidates(self, candidates: list[dict]):
        key = self.current_sort_key
        bias = float(self.skill_bias_var.get())
        w_t = float(self.w_time_var.get())
        alpha = float(self.alpha_var.get())

        def eff_skill(m: dict) -> float:
            return (1.0 - alpha) * m["entry_skill_pts"] + alpha * m["median_skill_pts"]

        def combined_cost(m: dict) -> float:
            s_norm = eff_skill(m) / 1000.0
            t_norm = m["median_time_sec"] / 1800.0
            return max(0.0, bias) * s_norm + w_t * t_norm

        if key == "pts_hour":
            candidates.sort(
                key=lambda m: (m["points"] / max(m["median_time_sec"] / 3600.0, 0.02), -m["median_skill_pts"]),
                reverse=True,
            )
        elif key == "easy_fast":
            candidates.sort(key=lambda m: (combined_cost(m), -m["points"]))
        elif key == "easy_med":
            candidates.sort(key=lambda m: (m["median_skill_pts"], m["entry_skill_pts"], -m["points"]))
        elif key == "easy_entry":
            candidates.sort(key=lambda m: (m["entry_skill_pts"], m["median_skill_pts"], -m["points"]))
        elif key == "hardest":
            candidates.sort(key=lambda m: (eff_skill(m), m["points"]), reverse=True)
        elif key == "fat":
            candidates.sort(key=lambda m: (-m["points"], m["median_skill_pts"], m["median_time_sec"]))
        elif key == "newest":
            candidates.sort(key=lambda m: (m["median_skill_pts"], -m["points"]))
            candidates.sort(key=lambda m: m.get("released", ""), reverse=True)
        else:
            def profit_score(m: dict) -> float:
                s_norm = eff_skill(m) / 1000.0
                t_norm = m["median_time_sec"] / 1800.0
                if bias >= 0:
                    return m["points"] / (0.2 + bias * s_norm + w_t * t_norm)
                hard_mul = 1.0 + abs(bias) * min(s_norm, 15.0)
                return (m["points"] * hard_mul) / (0.2 + w_t * t_norm)

            candidates.sort(key=profit_score, reverse=True)

    def _finish_search(self, results: list[tuple[str, int | None, int, set[str]]]):
        self.is_busy = False
        self.search_btn.configure(state="normal", text=self.tr("btn_search"))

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
                summary_parts.append(f"{nick}: {pts:,} pts ({self.tr('help_tag')})")
                if include_no_target:
                    combined_done |= done

        lines = ["   |   ".join(summary_parts[i:i + 3]) for i in range(0, len(summary_parts), 3)]
        self.players_summary_lbl.configure(text="\n".join(lines))

        if max_needed == 0:
            self.last_route_maps = []
            self.route_map_names = set()
            self._populate_table([])
            self.route_summary_lbl.configure(text=self.tr("goals_done"))
            self.status_lbl.configure(text=self.tr("status_ready"))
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
                text=self.tr(
                    "route_done",
                    c=route_count,
                    g=f"{gained:,}",
                    t=self.format_duration(total_time_sec),
                    s=len(selected),
                )
            )
        else:
            self.route_summary_lbl.configure(
                text=self.tr("route_partial", g=f"{gained:,}", need=f"{max_needed:,}", s=len(selected))
            )

        self.status_lbl.configure(text=self.tr("status_found", n=len(candidates), p=len(results)))

    def _populate_table(self, rows: list[dict]):
        self.displayed_rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        idx_lbl = 1 if self.lang == "ru" else 2
        mech_dict = {k: (ru if idx_lbl == 1 else en) for k, ru, en in MECHANICS_LIST}

        for idx, m in enumerate(rows, 1):
            mechs_str = ", ".join(mech_dict.get(t, t) for t in m.get("mechanics", []))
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
                    self.format_duration(m["median_time_sec"]),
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
            messagebox.showinfo("Info", self.tr("err_select_map"))
            return
        self.clipboard_clear()
        self.clipboard_append(m_name)
        self.status_lbl.configure(text=self.tr("status_copied", m=m_name))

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
            messagebox.showinfo("Info", self.tr("err_select_map"))
            return
        url = f"https://ddnet.org/maps/{urllib.parse.quote(m_name, safe='')}"
        webbrowser.open(url)

    def _export_route(self):
        if not self.displayed_rows:
            messagebox.showinfo("Info", self.tr("err_empty_export"))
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
                f.write(f"Sort: {self.sort_var.get()}\n")
                f.write(self.players_summary_lbl.cget("text") + "\n")
                f.write(self.route_summary_lbl.cget("text") + "\n")
                f.write("-" * 80 + "\n")
                for idx, m in enumerate(self.displayed_rows, 1):
                    f.write(
                        f"{idx:>3}. {m['map']} [{m['category']}, {m['stars']}★] "
                        f"+{m['points']} pts | entry {m['entry_skill_pts']} / med {m['median_skill_pts']} | "
                        f"~{self.format_duration(m['median_time_sec'])} | duo {m['duo_percent']}%\n"
                    )
            self.status_lbl.configure(text=self.tr("saved_ok", p=file_path))
        except Exception as e:
            messagebox.showerror("Error", str(e))


if __name__ == "__main__":
    app = DDNetPlannerApp()
    app.mainloop()
