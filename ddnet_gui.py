import json
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# ==============================================================================
# НАСТРОЙКИ ПО УМОЛЧАНИЮ
# ==============================================================================
DEFAULT_GITHUB_URL = (
    "https://raw.githubusercontent.com/5opka-boss/map_rating_ddnet/main/maps_rating.json"
)
DEFAULT_CP_URL = (
    "https://raw.githubusercontent.com/5opka-boss/map_rating_ddnet/main/maps_checkpoints.json"
)
RATING_FILENAME = "maps_rating.json"
CP_FILENAME = "maps_checkpoints.json"
CONFIG_FILENAME = "ddnet_planner_config.json"

MANUAL_REFRESH_COOLDOWN = 60
PLAYER_CACHE_TTL = 600
DEFAULT_TTL_HOURS = 24
MAX_PLAYERS = 10

# Палитры Windows XP: Luna (светлая) и Royale Noir (тёмная)
THEMES = {
    "luna": {
        "bg": "#ECE9D8",
        "panel": "#F4F2EA",
        "surface": "#FFFFFF",
        "fg": "#000000",
        "muted": "#555555",
        "border": "#ACA899",
        "in_border": "#7F9DB9",
        "hdr_bg": "#0054E3",
        "hdr_hi": "#3D95FF",
        "hdr_lo": "#003699",
        "hdr_fg": "#FFFFFF",
        "badge_bg": "#1C68EE",
        "accent": "#003399",
        "accent_bright": "#0054E3",
        "sel_bg": "#316AC5",
        "sel_fg": "#FFFFFF",
        "primary_bg": "#389438",
        "primary_active": "#45AC45",
        "btn_bg": "#EAE6D9",
        "btn_active": "#DCD6C4",
        "tab_bg": "#E1DDD0",
        "tab_hover": "#EEF4FF",
        "tree_hdr_bg": "#DCE6F7",
        "tree_hdr_active": "#C5D7F5",
        "tree_hdr_fg": "#003399",
        "odd": "#FFFFFF",
        "even": "#EEF4FF",
        "extra": "#E5E2D6",
        "extra_fg": "#555555",
        "tip_bg": "#FFFFE1",
        "tip_fg": "#000000",
        "tip_border": "#000000",
        "del_bg": "#D9B6B6",
        "del_fg": "#660000",
        "mech_exc": "#B83B3B",
        "grid": "#E5E3D8",
        "act_zero": "#E5E2D6",
        "graph_colors": ["#0054E3", "#1E8E3E", "#D97706", "#C026D3", "#7C3AED"],
        "form_active": "#0054E3",
        "form_prog": "#1E8E3E",
        "form_slow": "#C47200",
        "cp_red": "#CC3333",
        "cp_orange": "#D9822B",
        "cp_blue": "#0054E3",
    },
    "noir": {
        "bg": "#23262C",
        "panel": "#2B2F37",
        "surface": "#1A1D22",
        "fg": "#E6EAF2",
        "muted": "#9AA4B5",
        "border": "#404754",
        "in_border": "#4D586B",
        "hdr_bg": "#15181E",
        "hdr_hi": "#3A4252",
        "hdr_lo": "#0B0D11",
        "hdr_fg": "#F0F4FA",
        "badge_bg": "#263042",
        "accent": "#7EB2FF",
        "accent_bright": "#5594F5",
        "sel_bg": "#2E5FA8",
        "sel_fg": "#FFFFFF",
        "primary_bg": "#2E7D4B",
        "primary_active": "#38965B",
        "btn_bg": "#343944",
        "btn_active": "#424957",
        "tab_bg": "#252931",
        "tab_hover": "#333945",
        "tree_hdr_bg": "#2A3240",
        "tree_hdr_active": "#364154",
        "tree_hdr_fg": "#D6E3F8",
        "odd": "#1D2026",
        "even": "#242932",
        "extra": "#16181D",
        "extra_fg": "#747E90",
        "tip_bg": "#1F242E",
        "tip_fg": "#E8EEF7",
        "tip_border": "#5D8AD6",
        "del_bg": "#592B30",
        "del_fg": "#FFBABA",
        "mech_exc": "#A3363B",
        "grid": "#2A2F3A",
        "act_zero": "#2B313D",
        "graph_colors": ["#5AA3FF", "#34D399", "#FBBF24", "#F472B6", "#A78BFA"],
        "form_active": "#5AA3FF",
        "form_prog": "#34D399",
        "form_slow": "#FBBF24",
        "cp_red": "#E05D5D",
        "cp_orange": "#E6993E",
        "cp_blue": "#4D92F5",
    },
}

FONT_MAIN = ("Tahoma", 9)
FONT_BOLD = ("Tahoma", 9, "bold")
FONT_SMALL = ("Tahoma", 8)
FONT_TITLE = ("Tahoma", 11, "bold")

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
    "entry", "median", "time", "duo", "replay", "mapper", "mechanics"
)

I18N = {
    "ru": {
        "app_title": "DDNet Route & Difficulty Planner [Windows XP Edition]",
        "tab_main_route": "📋 Подборщик маршрута",
        "tab_main_maps": "🗺 Карты и Чекпоинты",
        "tab_main_graph": "📈 График и Активность",
        "players_hdr": "Игроки и цели (?)",
        "players_tip": (
            "От 1 до 10 игроков.\n"
            "• Поле «Цель» можно оставить пустым для друга, если поинты нужны только тебе.\n"
            "• Карты подбираются так, чтобы быть не пройденными всей компанией."
        ),
        "add_friend": "+ Друг",
        "max_10": "Макс. 10",
        "nick_col": "Ник DDNet",
        "target_col": "Цель (pts)",
        "inc_no_tgt": "Учитывать пройденное у друзей без цели",
        "inc_no_tgt_tip": "Если включено — исключаются карты, уже пройденные друзьями без цели.",
        "sort_hdr": "Сортировка и веса (?)",
        "sort_tip": "Режим определяет порядок карт в маршруте.",
        "bias_easy": "Упор на лёгкость: +{v:.1f} (?)",
        "bias_zero": "Скилл не важен: 0.0 (?)",
        "bias_hard": "Упор на сложность: {v:.1f} (?)",
        "bias_tip": "> 0: упор на лёгкие карты.\n0.0: нейтрально.\n< 0: упор на сложные карты (челлендж).",
        "speed_lbl": "Важность скорости: {v:.1f} (?)",
        "speed_tip": "Насколько сильно избегать долгих карт (0 = не важно, 2 = только быстрые).",
        "alpha_lbl": "Ориентир скилла: {v}% (?)",
        "alpha_tip": "0% = Порог входа (15%), 100% = Медиана (50%), 60% = сбалансированный ориентир.",
        "min_duo_lbl": "Дуо % от: {v}% (?)",
        "min_duo_tip": "Мин. % прохождений вдвоём (50%+ убирает карты для 3–5 игроков).",
        "max_duo_lbl": "Дуо % до: {v}% (?)",
        "max_duo_tip": "Макс. % прохождений вдвоём (≤30% для поиска карт под 3+ игроков).",
        "range_time": "Время (мин) (?):",
        "range_time_tip": "Медианное время прохождения карты (в минутах).",
        "range_skill": "Скилл медиана (?):",
        "range_skill_tip": "Медианный скилл карты (pts).",
        "range_pts": "Очки карты (?):",
        "range_pts_tip": "Награда за карту (pts).",
        "hide_zero": "Скрыть карты на 0 pts (Fun)",
        "auto_solo": "Авто-исключать Solo, если игроков >= 2",
        "tab_cats": "Категории",
        "tab_mechs": "Механики",
        "btn_all": "Все",
        "btn_chill": "Без тяжёлых",
        "btn_clear": "Сброс",
        "mech_hint": "• не важно | + нужна | − без неё (?)",
        "mech_tip": "• не важно\n+ механика обязательна\n− скрыть карты с механикой",
        "btn_search": "🔍 Подобрать маршрут (с профилями)",
        "btn_search_loading": "Загрузка профилей...",
        "btn_catalog": "📋 Каталог (без профилей)",
        "btn_refresh": "🔄 Обновить базу",
        "btn_refresh_cd": "Обновить ({s}с)",
        "cache_missing": "База: нет файла",
        "cache_status": "База: {n} карт | обн. {age}",
        "summary_empty": "Добавь игроков слева и нажми «Подобрать маршрут» (или «Каталог»).",
        "summary_hint": "Двойной клик копирует карту • Наведи на шапку таблицы для подсказки • ПКМ — меню.",
        "search_lbl": "Поиск:",
        "show_all": "Показать сверх цели",
        "col_num": "№",
        "col_map": "Карта",
        "col_category": "Категория",
        "col_stars": "★",
        "col_points": "+Очки",
        "col_entry": "Порог входа",
        "col_median": "Медиана",
        "col_time": "Время",
        "col_duo": "Дуо %",
        "col_replay": "Реигр.",
        "col_mapper": "Маппер",
        "col_mechanics": "Механики",
        "col_tip_num": "Порядковый номер в маршруте.\nКлик по «№» возвращает исходную сортировку.",
        "col_tip_map": "Название карты в DDNet. Двойной клик копирует в буфер.",
        "col_tip_category": "Категория сервера DDNet.",
        "col_tip_stars": "Звёзды сложности от маппера (0–5★).",
        "col_tip_points": "Очки рейтинга (pts) за карту.",
        "col_tip_entry": "Порог входа (15-й перцентиль).",
        "col_tip_median": "Медиана скилла (50-й перцентиль).",
        "col_tip_time": "Медианное время первого прохождения.",
        "col_tip_duo": "% командных финишей ровно вдвоём.",
        "col_tip_replay": "Реиграбельность: всего финишей / уникальных игроков.",
        "col_tip_mapper": "Автор карты (ПКМ отфильтрует карты этого маппера).",
        "col_tip_mechanics": "Тайлы и оружие на карте.",
        "ctx_copy": "Копировать название карты",
        "ctx_mapper": "Фильтр по этому мапперу",
        "ctx_details": "Открыть в «Карты и Чекпоинты»",
        "ctx_open": "Открыть на ddnet.org",
        "btn_copy": "Копировать карту",
        "btn_details": "Карточка / Чеки",
        "btn_web": "Открыть ddnet.org",
        "btn_export": "Экспорт (.txt)",
        "status_ready": "Готово.",
        "status_fetching": "Загружаем профиль {i}/{t}: {n}...",
        "status_copied": "Скопировано: {m}",
        "status_found": "Найдено карт: {n} | Игроков: {p}",
        "catalog_hdr": "Режим каталога карт (без фильтра пройденных)",
        "goals_done": "Все заданные цели уже выполнены!",
        "route_done": "Маршрут: {c} карт (+{g} pts, ~{t}). Показано: {s}",
        "route_partial": "Максимум доступно: +{g} из +{need} pts ({s} карт).",
        "help_tag": "помощь",
        "err_no_db": "Файл maps_rating.json ещё не загружен.",
        "err_no_nick": "Введи хотя бы один ник в DDNet.",
        "err_no_target": "Укажи цель хотя бы одному игроку.",
        "err_target_int": "Цель для '{n}' должна быть целым числом или пустой.",
        "err_select_map": "Сначала выбери строку с картой.",
        "err_empty_export": "Таблица пуста.",
        "saved_ok": "Сохранено: {p}",
        "settings_title": "Настройки источника и кэша",
        "settings_url": "Raw URL базы maps_rating.json:",
        "settings_cp_url": "Raw URL базы maps_checkpoints.json:",
        "settings_ttl": "Автообновление кэша (TTL):",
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
        # Tab 2
        "mp_search_hdr": "Поиск карты или маппера",
        "mp_card_hdr": "Карточка карты",
        "mp_cp_hdr": "Калькулятор чекпоинтов (ETA) и разрез сегментов",
        "mp_preview": "👁 Превью (ddnet.org)",
        "mp_page": "📄 Страница карты",
        "mp_cp_num": "Чекпоинт №:",
        "mp_cp_timer": "Таймер (мин):",
        # Tab 3
        "g_hdr": "Игроки (до 5 чел.)",
        "g_from_planner": "Взять из подборщика",
        "g_add": "+ Игрок",
        "g_build": "📈 Построить график",
        "g_hint": "Колёсико — зум | Зажатая ЛКМ — сдвиг | 2× клик — сброс зума",
        "gm_pts": "Рост поинтов",
        "gm_peak": "Пик скилла (Top-5)",
        "gm_skill": "Сложность карт",
        "gm_maps": "Кол-во карт",
        "ga_dates": "По датам",
        "ga_day0": "С 1-го дня",
        "tf_1d": "1Д", "tf_1w": "1Н", "tf_1m": "1М", "tf_1y": "1Г", "tf_3y": "3Г", "tf_all": "Всё",
        "atf_1m": "30д", "atf_3m": "3М", "atf_1y": "1Г",
        "act_hint": "Колёсико / клик по месяцу — зум в дни",
        "al_0": "0ч (нет)", "al_low": "<1ч (мало)", "al_norm": "1–4ч (норм)", "al_high": "4ч+ (много)",
        "theme_tip": "Переключить тему: Windows XP Luna ↔ Royale Noir",
    },
    "en": {
        "app_title": "DDNet Route & Difficulty Planner [Windows XP Edition]",
        "tab_main_route": "📋 Route Planner",
        "tab_main_maps": "🗺 Maps & Checkpoints",
        "tab_main_graph": "📈 Graph & Activity",
        "players_hdr": "Players & Targets (?)",
        "players_tip": (
            "1 to 10 players.\n"
            "• Leave Target empty for helper friends.\n"
            "• Recommends maps uncompleted by the whole group."
        ),
        "add_friend": "+ Friend",
        "max_10": "Max 10",
        "nick_col": "DDNet Nick",
        "target_col": "Target (pts)",
        "inc_no_tgt": "Exclude maps beaten by friends without target",
        "inc_no_tgt_tip": "When enabled, skips maps finished by helper friends too.",
        "sort_hdr": "Sorting & Weights (?)",
        "sort_tip": "Controls route ranking order.",
        "bias_easy": "Prefer easier: +{v:.1f} (?)",
        "bias_zero": "Skill neutral: 0.0 (?)",
        "bias_hard": "Prefer harder: {v:.1f} (?)",
        "bias_tip": "> 0: prefer easier maps.\n0.0: neutral.\n< 0: prefer harder maps.",
        "speed_lbl": "Speed importance: {v:.1f} (?)",
        "speed_tip": "Avoid long maps (0 = don't care, 2 = fast only).",
        "alpha_lbl": "Skill reference: {v}% (?)",
        "alpha_tip": "0% = Entry (15th pct), 100% = Median (50th pct), 60% = balanced.",
        "min_duo_lbl": "Duo % min: {v}% (?)",
        "min_duo_tip": "Min % of 2-player finishes.",
        "max_duo_lbl": "Duo % max: {v}% (?)",
        "max_duo_tip": "Max % of 2-player finishes.",
        "range_time": "Time (min) (?):",
        "range_time_tip": "Median completion time (minutes).",
        "range_skill": "Median skill (?):",
        "range_skill_tip": "Median skill points.",
        "range_pts": "Map points (?):",
        "range_pts_tip": "Map rank points.",
        "hide_zero": "Hide 0-pt maps (Fun)",
        "auto_solo": "Auto-exclude Solo when players >= 2",
        "tab_cats": "Categories",
        "tab_mechs": "Mechanics",
        "btn_all": "All",
        "btn_chill": "No Brutal+",
        "btn_clear": "Clear",
        "mech_hint": "• any | + require | − exclude (?)",
        "mech_tip": "• any\n+ required\n− excluded",
        "btn_search": "🔍 Find Route (with profiles)",
        "btn_search_loading": "Fetching profiles...",
        "btn_catalog": "📋 Catalog (no profiles)",
        "btn_refresh": "🔄 Update DB",
        "btn_refresh_cd": "Update ({s}s)",
        "cache_missing": "DB: missing file",
        "cache_status": "DB: {n} maps | upd. {age}",
        "summary_empty": "Add players on the left and click «Find Route» (or «Catalog»).",
        "summary_hint": "Double-click copies map • Hover headers for info • Right-click for menu.",
        "search_lbl": "Search:",
        "show_all": "Show beyond target",
        "col_num": "#",
        "col_map": "Map",
        "col_category": "Category",
        "col_stars": "★",
        "col_points": "+Pts",
        "col_entry": "Entry",
        "col_median": "Median",
        "col_time": "Time",
        "col_duo": "Duo %",
        "col_replay": "Replay",
        "col_mapper": "Mapper",
        "col_mechanics": "Mechanics",
        "col_tip_num": "Route step number.\nClick «#» to restore route order.",
        "col_tip_map": "DDNet map name. Double-click to copy.",
        "col_tip_category": "Server category.",
        "col_tip_stars": "Mapper stars (0–5★).",
        "col_tip_points": "Rank points awarded.",
        "col_tip_entry": "Entry skill (15th percentile).",
        "col_tip_median": "Median skill (50th percentile).",
        "col_tip_time": "Median first-finish time.",
        "col_tip_duo": "% of 2-player teamrace finishes.",
        "col_tip_replay": "Replayability: total finishes / unique finishers.",
        "col_tip_mapper": "Map author (right-click to filter).",
        "col_tip_mechanics": "Map tiles & weapons.",
        "ctx_copy": "Copy map name",
        "ctx_mapper": "Filter by this mapper",
        "ctx_details": "Open in «Maps & Checkpoints»",
        "ctx_open": "Open on ddnet.org",
        "btn_copy": "Copy map",
        "btn_details": "Map Card / CPs",
        "btn_web": "Open ddnet.org",
        "btn_export": "Export (.txt)",
        "status_ready": "Ready.",
        "status_fetching": "Fetching {i}/{t}: {n}...",
        "status_copied": "Copied: {m}",
        "status_found": "Maps found: {n} | Players: {p}",
        "catalog_hdr": "Map Catalog Mode (no profile filter)",
        "goals_done": "All point targets reached!",
        "route_done": "Route: {c} maps (+{g} pts, ~{t}). Shown: {s}",
        "route_partial": "Max available: +{g} of +{need} pts ({s} maps).",
        "help_tag": "helper",
        "err_no_db": "maps_rating.json is not loaded yet.",
        "err_no_nick": "Enter at least one DDNet nickname.",
        "err_no_target": "Set a target for at least one player.",
        "err_target_int": "Target for '{n}' must be an integer or empty.",
        "err_select_map": "Select a map row first.",
        "err_empty_export": "Table is empty.",
        "saved_ok": "Saved: {p}",
        "settings_title": "Data Source & Cache Settings",
        "settings_url": "GitHub Raw URL for maps_rating.json:",
        "settings_cp_url": "GitHub Raw URL for maps_checkpoints.json:",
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
        # Tab 2
        "mp_search_hdr": "Search Map or Mapper",
        "mp_card_hdr": "Map Card",
        "mp_cp_hdr": "Checkpoint ETA Calculator & Breakdown",
        "mp_preview": "👁 Preview (ddnet.org)",
        "mp_page": "📄 Map Page",
        "mp_cp_num": "Checkpoint #:",
        "mp_cp_timer": "Timer (min):",
        # Tab 3
        "g_hdr": "Players (up to 5)",
        "g_from_planner": "From Planner",
        "g_add": "+ Player",
        "g_build": "📈 Build Chart",
        "g_hint": "Wheel: zoom | Drag: pan | Double-click: reset zoom",
        "gm_pts": "Points growth",
        "gm_peak": "Peak skill (Top-5)",
        "gm_skill": "Map difficulty",
        "gm_maps": "Maps beaten",
        "ga_dates": "By date",
        "ga_day0": "From Day 0",
        "tf_1d": "1D", "tf_1w": "1W", "tf_1m": "1M", "tf_1y": "1Y", "tf_3y": "3Y", "tf_all": "All",
        "atf_1m": "30d", "atf_3m": "3M", "atf_1y": "1Y",
        "act_hint": "Wheel / click month to zoom into days",
        "al_0": "0h (none)", "al_low": "<1h (low)", "al_norm": "1–4h (norm)", "al_high": "4h+ (high)",
        "theme_tip": "Toggle theme: Windows XP Luna ↔ Royale Noir",
    },
}


# ==============================================================================
# TOOLTIPS (XP YELLOW / NOIR DARK)
# ==============================================================================
def _get_pal(widget) -> dict:
    try:
        top = widget.winfo_toplevel()
        if hasattr(top, "pal"):
            return top.pal
    except Exception:
        pass
    return THEMES["luna"]


def _create_xp_tip(parent, text: str, x: int, y: int) -> tk.Toplevel:
    pal = _get_pal(parent)
    tw = tk.Toplevel(parent)
    tw.wm_overrideredirect(True)
    tw.wm_attributes("-topmost", True)
    tw.configure(bg=pal["tip_border"])
    lbl = tk.Label(
        tw, text=text, justify="left", bg=pal["tip_bg"], fg=pal["tip_fg"],
        font=FONT_SMALL, wraplength=340, padx=7, pady=4,
    )
    lbl.pack(padx=1, pady=1)
    tw.update_idletasks()
    sw, sh = tw.winfo_screenwidth(), tw.winfo_screenheight()
    w, h = tw.winfo_reqwidth(), tw.winfo_reqheight()
    if x + w > sw - 8:
        x = max(8, sw - w - 8)
    if y + h > sh - 8:
        y = max(8, y - h - 22)
    tw.wm_geometry(f"+{x}+{y}")
    return tw


class ToolTip:
    def __init__(self, widget, text: str = "", delay_ms: int = 350):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self._after_id = None
        self._tip_win = None
        widget.bind("<Enter>", self._on_enter, add="+")
        widget.bind("<Leave>", self._on_leave, add="+")
        widget.bind("<ButtonPress>", self._on_leave, add="+")

    def _on_enter(self, _e=None):
        self._cancel()
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _on_leave(self, _e=None):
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
        if self._tip_win or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 14
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        except tk.TclError:
            return
        self._tip_win = _create_xp_tip(self.widget, self.text, x, y)

    def _hide(self):
        if self._tip_win is not None:
            try:
                self._tip_win.destroy()
            except tk.TclError:
                pass
            self._tip_win = None


class TreeToolTip:
    def __init__(self, app, tree: ttk.Treeview, delay_ms: int = 350):
        self.app = app
        self.tree = tree
        self.delay_ms = delay_ms
        self._after_id = None
        self._tip_win = None
        self._last_key = None
        tree.bind("<Motion>", self._on_motion, add="+")
        tree.bind("<Leave>", self._on_leave, add="+")
        tree.bind("<ButtonPress>", self._on_leave, add="+")

    def _get_tip(self, event):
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
            return ("h", col_name, self.app.lang), self.app.tr(f"col_tip_{col_name}")
        if region == "cell" and col_name in ("mechanics", "map"):
            row_id = self.tree.identify_row(event.y)
            if row_id:
                vals = self.tree.item(row_id, "values")
                if vals and len(vals) > col_idx:
                    val = str(vals[col_idx]).strip()
                    if val and (col_name == "mechanics" or len(val) > 22):
                        return ("c", row_id, col_name), val
        return None, None

    def _on_motion(self, event):
        key, txt = self._get_tip(event)
        if key == self._last_key:
            return
        self._hide()
        self._cancel()
        self._last_key = key
        if txt:
            rx, ry = event.x_root + 14, event.y_root + 18
            self._after_id = self.tree.after(self.delay_ms, lambda: self._show(txt, rx, ry))

    def _on_leave(self, _e=None):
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

    def _show(self, txt: str, x: int, y: int):
        if not self._tip_win:
            self._tip_win = _create_xp_tip(self.tree, txt, x, y)

    def _hide(self):
        if self._tip_win is not None:
            try:
                self._tip_win.destroy()
            except tk.TclError:
                pass
            self._tip_win = None


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    tmp = base / ".write_test_tmp"
    try:
        tmp.touch()
        tmp.unlink()
        return base
    except OSError:
        fb = Path.home() / ".ddnet_planner"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def format_stars(stars: int) -> str:
    if 0 <= stars <= 5:
        return "★" * stars + "☆" * (5 - stars)
    return f"{stars}★"


def xp_entry(parent, textvariable=None, width=None, **kw) -> tk.Entry:
    pal = _get_pal(parent)
    opts = dict(
        bg=pal["surface"], fg=pal["fg"], insertbackground=pal["fg"],
        relief="solid", bd=1, highlightthickness=1,
        highlightbackground=pal["in_border"], highlightcolor=pal["accent_bright"],
        font=FONT_MAIN,
    )
    if textvariable is not None:
        opts["textvariable"] = textvariable
    if width is not None:
        opts["width"] = width
    opts.update(kw)
    return tk.Entry(parent, **opts)


def xp_button(parent, text="", command=None, primary=False, width=None, **kw) -> tk.Button:
    pal = _get_pal(parent)
    bg = pal["primary_bg"] if primary else pal["btn_bg"]
    fg = "#FFFFFF" if primary else pal["fg"]
    abg = pal["primary_active"] if primary else pal["btn_active"]
    opts = dict(
        text=text, command=command, bg=bg, fg=fg,
        activebackground=abg, activeforeground=fg,
        relief="raised", bd=2, font=FONT_BOLD if primary else FONT_MAIN,
        cursor="hand2", padx=8, pady=2,
    )
    if width is not None:
        opts["width"] = width
    opts.update(kw)
    return tk.Button(parent, **opts)


# ==============================================================================
# ГЛАВНОЕ ПРИЛОЖЕНИЕ (WINDOWS XP LUNA / ROYALE NOIR EDITION)
# ==============================================================================
class DDNetPlannerXPApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.app_dir = get_app_dir()
        self.rating_path = self.app_dir / RATING_FILENAME
        self.cp_path = self.app_dir / CP_FILENAME
        self.config_path = self.app_dir / CONFIG_FILENAME

        self.config_data = self._load_config()
        self.lang = self.config_data.get("lang", "ru")
        if self.lang not in ("ru", "en"):
            self.lang = "ru"

        self.theme_name = self.config_data.get("theme", "luna")
        if self.theme_name not in THEMES:
            self.theme_name = "luna"
        self.pal = THEMES[self.theme_name]

        self.configure(bg=self.pal["bg"])

        # Реестры виджетов для мгновенного переключения темы
        self._w_bg: list[tk.Widget] = []
        self._w_panel: list[tk.Widget] = []
        self._w_surface: list[tk.Widget] = []
        self._w_muted: list[tk.Widget] = []
        self._w_accent: list[tk.Widget] = []
        self._w_btn: list[tk.Button] = []
        self._w_primary_btn: list[tk.Button] = []
        self._w_del_btn: list[tk.Button] = []
        self._w_entries: list[tk.Entry] = []
        self._w_scales: list[tk.Scale] = []
        self._w_chks_bg: list[tk.Checkbutton] = []
        self._w_chks_panel: list[tk.Checkbutton] = []
        self._w_in_borders: list[tk.Widget] = []
        self._w_borders: list[tk.Widget] = []

        self.title(self.tr("app_title"))
        self.geometry("1380x860")
        self.minsize(980, 620)

        # Состояние баз и подбора
        self.all_maps: list[dict] = []
        self.map_by_name: dict[str, dict] = {}
        self.checkpoints_data: dict | None = None
        self.player_cache: dict[str, dict] = {}
        self.last_fetched_players: list[tuple[str, int | None, int, set[str]]] | None = None
        self.last_manual_refresh: float = 0.0
        self.last_route_maps: list[dict] = []
        self.route_map_names: set[str] = set()
        self.displayed_rows: list[dict] = []
        self.col_sort_reverse: dict[str, bool] = {}
        self.is_busy: bool = False
        self._reapply_job = None
        self._updating_sliders = False
        self.current_sort_key: str = "balance"
        self.player_rows: list[dict] = []
        self.tips: dict[str, ToolTip] = {}

        # Состояние Tab 2 (Карты & Чеки)
        self.selected_map_name: str | None = None
        self.selected_cp_num: int = 1

        # Состояние Tab 3 (График & Активность)
        self.graph_nick_rows: list[dict] = []
        self.graph_players_data: list[dict] = []
        self.graph_series_cache: list[dict] = []
        self.graph_metric = "pts"
        self.graph_axis = "dates"
        self.graph_tf = "all"
        self.act_tf = "1y"
        self.graph_full_bounds = None
        self.graph_view_bounds = None
        self._graph_meta = None
        self._g_drag = None
        self._canvas_tip_win = None

        self.act_player_idx = 0
        self.act_daily_map: dict[str, float] = {}
        self.act_fin_day: dict[str, tuple[int, int]] = {}
        self.act_fin_mon: dict[str, tuple[int, int]] = {}
        self.act_full_bounds = None
        self.act_view_bounds = None
        self.act_hitboxes: list[dict] = []
        self._act_drag = None

        self._setup_xp_ttk_styles()
        self._build_ui()
        self._apply_language()
        self._apply_theme()
        self._load_initial_rating()
        self._tick_cooldown()

    def tr(self, key: str, **kwargs) -> str:
        tmpl = I18N[self.lang].get(key, key)
        return tmpl.format(**kwargs) if kwargs else tmpl

    def _add_tip(self, tid: str, widget, tkey: str):
        self.tips[tid] = ToolTip(widget, self.tr(tkey))

    def format_duration(self, sec: float) -> str:
        s = max(0, int(round(sec)))
        if s < 60:
            return self.tr("dur_s", s=s)
        h, rem = divmod(s, 3600)
        m = rem // 60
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

    # ------------------------------------------------------------------
    # Стиль ttk под Windows XP (Luna / Royale Noir)
    # ------------------------------------------------------------------
    def _setup_xp_ttk_styles(self):
        p = self.pal
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".", background=p["bg"], foreground=p["fg"], font=FONT_MAIN)
        style.configure("TFrame", background=p["bg"])
        style.configure("TNotebook", background=p["bg"], borderwidth=1, tabmargins=[2, 4, 2, 0])
        style.configure(
            "TNotebook.Tab", background=p["tab_bg"], foreground=p["fg"],
            padding=[12, 4], font=FONT_MAIN, bordercolor=p["border"],
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", p["panel"]), ("active", p["tab_hover"])],
            foreground=[("selected", p["accent"])],
            font=[("selected", FONT_BOLD)],
        )

        style.configure(
            "XP.Treeview", background=p["odd"], foreground=p["fg"],
            fieldbackground=p["surface"], rowheight=23, font=FONT_MAIN, bordercolor=p["in_border"],
        )
        style.configure(
            "XP.Treeview.Heading", background=p["tree_hdr_bg"], foreground=p["tree_hdr_fg"],
            relief="raised", borderwidth=1, padding=(4, 4), font=FONT_BOLD,
        )
        style.map("XP.Treeview.Heading", background=[("active", p["tree_hdr_active"])])
        style.map("XP.Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])

        style.configure(
            "XP.TCombobox", fieldbackground=p["surface"], background=p["btn_bg"],
            foreground=p["fg"], arrowcolor=p["fg"], bordercolor=p["in_border"], arrowsize=14,
        )
        style.map(
            "XP.TCombobox",
            fieldbackground=[("readonly", p["surface"])],
            foreground=[("readonly", p["fg"])],
            selectbackground=[("readonly", p["sel_bg"])],
            selectforeground=[("readonly", p["sel_fg"])],
        )
        style.configure("Vertical.TScrollbar", background=p["btn_bg"], troughcolor=p["bg"], bordercolor=p["border"], arrowcolor=p["fg"])
        style.configure("Horizontal.TScrollbar", background=p["btn_bg"], troughcolor=p["bg"], bordercolor=p["border"], arrowcolor=p["fg"])

        self.option_add("*TCombobox*Listbox.background", p["surface"])
        self.option_add("*TCombobox*Listbox.foreground", p["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", p["sel_bg"])
        self.option_add("*TCombobox*Listbox.selectForeground", p["sel_fg"])

    def _toggle_theme(self):
        self.theme_name = "noir" if self.theme_name == "luna" else "luna"
        self.pal = THEMES[self.theme_name]
        self._save_config()
        self._apply_theme()

    def _apply_theme(self):
        p = self.pal
        self.configure(bg=p["bg"])
        self._setup_xp_ttk_styles()

        # Заголовок
        self.top_bar.configure(bg=p["hdr_bg"])
        self.top_hi.configure(bg=p["hdr_hi"])
        self.top_lo.configure(bg=p["hdr_lo"])
        self.top_title_lbl.configure(bg=p["hdr_bg"], fg=p["hdr_fg"])
        self.right_hdr.configure(bg=p["hdr_bg"])
        self.db_badge_lbl.configure(bg=p["badge_bg"], fg=p["hdr_fg"])
        self.theme_btn.configure(text="☀ Luna" if self.theme_name == "noir" else "🌙 Noir")

        def apply_list(lst, fn):
            alive = []
            for w in lst:
                try:
                    if w.winfo_exists():
                        fn(w)
                        alive.append(w)
                except tk.TclError:
                    pass
            lst[:] = alive

        apply_list(self._w_bg, lambda w: w.configure(bg=p["bg"]))
        apply_list(self._w_panel, lambda w: w.configure(bg=p["panel"]))
        apply_list(self._w_surface, lambda w: w.configure(bg=p["surface"]))
        apply_list(self._w_muted, lambda w: w.configure(fg=p["muted"]))
        apply_list(self._w_accent, lambda w: w.configure(fg=p["accent"]))
        apply_list(self._w_in_borders, lambda w: w.configure(bg=p["in_border"]))
        apply_list(self._w_borders, lambda w: w.configure(bg=p["border"]))

        apply_list(self._w_btn, lambda b: b.configure(bg=p["btn_bg"], fg=p["fg"], activebackground=p["btn_active"], activeforeground=p["fg"]))
        apply_list(self._w_primary_btn, lambda b: b.configure(bg=p["primary_bg"], fg="#FFFFFF", activebackground=p["primary_active"], activeforeground="#FFFFFF"))
        apply_list(self._w_del_btn, lambda b: b.configure(bg=p["del_bg"], fg=p["del_fg"], activebackground=p["del_bg"], activeforeground=p["del_fg"]))
        apply_list(self._w_entries, lambda e: e.configure(bg=p["surface"], fg=p["fg"], insertbackground=p["fg"], highlightbackground=p["in_border"], highlightcolor=p["accent_bright"]))
        apply_list(self._w_scales, lambda s: s.configure(bg=p["bg"], troughcolor=p["surface"], activebackground=p["btn_active"]))
        apply_list(self._w_chks_bg, lambda c: c.configure(bg=p["bg"], fg=p["fg"], activebackground=p["bg"], activeforeground=p["fg"], selectcolor=p["surface"]))
        apply_list(self._w_chks_panel, lambda c: c.configure(bg=p["panel"], fg=p["fg"], activebackground=p["panel"], activeforeground=p["fg"], selectcolor=p["surface"]))

        # Конкретные текстовые цвета
        for lbl in (self.players_summary_lbl, self.md_title_lbl, self.act_stats_lbl, self.status_lbl):
            lbl.configure(fg=p["fg"])
        self.md_mapper_lbl.configure(bg=p["panel"], fg=p["accent_bright"])
        self.cp_eta_lbl.configure(bg=p["surface"], fg=p["fg"])

        # Обычные текстовые метки на фоне bg / panel
        for lbl in (self.cp_num_lbl, self.cp_timer_lbl, self.search_lbl):
            lbl.configure(fg=p["fg"])
        for lbl, _k in self.range_labels:
            lbl.configure(fg=p["fg"])
        for lbl in (self.skill_bias_lbl, self.w_time_lbl, self.alpha_lbl, self.min_duo_lbl, self.max_duo_lbl):
            lbl.configure(fg=p["fg"])
        for lbl in self.mech_labels.values():
            lbl.configure(bg=p["surface"], fg=p["fg"])

        # Canvas рамки
        self.graph_canvas.configure(bg=p["surface"], highlightbackground=p["in_border"])
        self.act_canvas.configure(bg=p["surface"], highlightbackground=p["in_border"])
        self.cp_seg_canvas.configure(bg=p["surface"], highlightbackground=p["in_border"])
        self.md_team_canvas.configure(bg=p["panel"])

        # Таблица, меню, подсказки поиска
        self.tree.tag_configure("odd", background=p["odd"], foreground=p["fg"])
        self.tree.tag_configure("even", background=p["even"], foreground=p["fg"])
        self.tree.tag_configure("extra", background=p["extra"], foreground=p["extra_fg"])
        self.ctx_menu.configure(bg=p["surface"], fg=p["fg"], activebackground=p["sel_bg"], activeforeground=p["sel_fg"])
        self.mp_sug_box.configure(bg=p["surface"], fg=p["fg"], selectbackground=p["sel_bg"], selectforeground=p["sel_fg"])

        # Точки игроков на вкладке графика
        for i, rd in enumerate(self.graph_nick_rows):
            rd["dot"].configure(bg=p["bg"], fg=p["graph_colors"][i % len(p["graph_colors"])])

        # Перерисовка активных состояний
        for k in self.mech_states:
            self._paint_mech_row(k)
        self._paint_graph_toolbar()
        self._paint_act_toolbar()
        if self.selected_map_name:
            self._render_map_detail()
        if self.graph_players_data:
            self._prepare_activity_data(False)
            self._rebuild_graph_series(False)

    # ------------------------------------------------------------------
    # Конфиг
    # ------------------------------------------------------------------
    def _load_config(self) -> dict:
        default = {
            "lang": "ru",
            "theme": "luna",
            "players": [{"nick": "", "target": "10000"}],
            "graph_nicks": [""],
            "github_url": DEFAULT_GITHUB_URL,
            "cp_url": DEFAULT_CP_URL,
            "ttl_hours": DEFAULT_TTL_HOURS,
        }
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                default.update(loaded)
            except Exception:
                pass
        if not default.get("players"):
            default["players"] = [{"nick": "", "target": "10000"}]
        if not default.get("graph_nicks"):
            default["graph_nicks"] = [""]
        return default

    def _save_config(self):
        self.config_data["players"] = [
            {"nick": r["nick_var"].get().strip(), "target": r["target_var"].get().strip()}
            for r in self.player_rows
        ]
        self.config_data["graph_nicks"] = [r["var"].get().strip() for r in self.graph_nick_rows]
        self.config_data["lang"] = self.lang
        self.config_data["theme"] = self.theme_name
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Построение UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        p = self.pal
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # === XP ЗАГОЛОВОК ===
        self.top_bar = tk.Frame(self, bg=p["hdr_bg"], height=38, bd=0)
        self.top_bar.grid(row=0, column=0, sticky="ew")
        self.top_bar.grid_propagate(False)

        self.top_hi = tk.Frame(self.top_bar, bg=p["hdr_hi"], height=2)
        self.top_hi.pack(side="top", fill="x")
        self.top_lo = tk.Frame(self.top_bar, bg=p["hdr_lo"], height=2)
        self.top_lo.pack(side="bottom", fill="x")

        self.top_title_lbl = tk.Label(
            self.top_bar, text="🗺 DDNet Route & Difficulty Planner",
            bg=p["hdr_bg"], fg=p["hdr_fg"], font=FONT_TITLE, padx=12,
        )
        self.top_title_lbl.pack(side="left", pady=4)

        self.right_hdr = tk.Frame(self.top_bar, bg=p["hdr_bg"])
        self.right_hdr.pack(side="right", padx=10, pady=4)

        self.db_badge_lbl = tk.Label(
            self.right_hdr, text="...", bg=p["badge_bg"], fg=p["hdr_fg"],
            font=FONT_SMALL, relief="solid", bd=1, padx=8, pady=1,
        )
        self.db_badge_lbl.pack(side="left", padx=(0, 8))

        self.lang_btn = xp_button(self.right_hdr, text="RU / EN", command=self._toggle_lang)
        self.lang_btn.pack(side="left", padx=(0, 6))
        self._w_btn.append(self.lang_btn)

        self.theme_btn = xp_button(self.right_hdr, text="🌙 Noir", command=self._toggle_theme)
        self.theme_btn.pack(side="left", padx=(0, 6))
        self._w_btn.append(self.theme_btn)
        self._add_tip("theme_tip", self.theme_btn, "theme_tip")

        self.cfg_hdr_btn = xp_button(self.right_hdr, text="⚙", width=3, command=self._open_settings_dialog)
        self.cfg_hdr_btn.pack(side="left")
        self._w_btn.append(self.cfg_hdr_btn)

        # === ГЛАВНЫЕ ВКЛАДКИ ===
        self.main_nb = ttk.Notebook(self)
        self.main_nb.grid(row=1, column=0, sticky="nsew", padx=6, pady=(4, 2))
        self.main_nb.bind("<<NotebookTabChanged>>", self._on_main_tab_changed)

        self.tab_route = tk.Frame(self.main_nb, bg=p["bg"])
        self.tab_maps = tk.Frame(self.main_nb, bg=p["bg"])
        self.tab_graph = tk.Frame(self.main_nb, bg=p["bg"])
        self._w_bg.extend([self.tab_route, self.tab_maps, self.tab_graph])

        self.main_nb.add(self.tab_route, text="Route")
        self.main_nb.add(self.tab_maps, text="Maps & CPs")
        self.main_nb.add(self.tab_graph, text="Graph")

        self._build_route_tab()
        self._build_maps_tab()
        self._build_graph_tab()

        # === НИЖНЯЯ XP СТРОКА СОСТОЯНИЯ ===
        sb = tk.Frame(self, bg=p["bg"], relief="sunken", bd=1)
        sb.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 3))
        self._w_bg.append(sb)
        self.status_lbl = tk.Label(sb, text="...", bg=p["bg"], fg=p["fg"], font=FONT_SMALL, anchor="w", padx=6)
        self.status_lbl.pack(side="left", fill="x", expand=True)
        self._w_bg.append(self.status_lbl)
        self.cache_status_lbl = tk.Label(sb, text="...", bg=p["bg"], fg=p["muted"], font=FONT_SMALL, anchor="e", padx=8)
        self.cache_status_lbl.pack(side="right")
        self._w_bg.append(self.cache_status_lbl)
        self._w_muted.append(self.cache_status_lbl)

        self.bind_all("<MouseWheel>", self._on_global_mousewheel)
        self.bind_all("<Button-4>", self._on_global_mousewheel)
        self.bind_all("<Button-5>", self._on_global_mousewheel)

    def _is_descendant(self, widget, ancestor) -> bool:
        w = widget
        while w is not None:
            if w == ancestor:
                return True
            w = getattr(w, "master", None)
        return False

    def _on_global_mousewheel(self, event):
        w = event.widget
        delta = -1 if (getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4) else 1
        if hasattr(self, "mech_canvas") and self._is_descendant(w, self.mech_canvas):
            self.mech_canvas.yview_scroll(delta, "units")
        elif hasattr(self, "sidebar_canvas") and self._is_descendant(w, self.sidebar_canvas):
            self.sidebar_canvas.yview_scroll(delta, "units")

    # ------------------------------------------------------------------
    # TAB 1: ПОДБОРЩИК МАРШРУТА
    # ------------------------------------------------------------------
    def _build_route_tab(self):
        p = self.pal
        self.tab_route.grid_rowconfigure(0, weight=1)
        self.tab_route.grid_columnconfigure(1, weight=1)

        # Левая колонка
        left_wrap = tk.Frame(self.tab_route, bg=p["bg"], width=395)
        left_wrap.grid(row=0, column=0, sticky="ns", padx=(4, 6), pady=6)
        left_wrap.grid_propagate(False)
        left_wrap.grid_rowconfigure(0, weight=1)
        left_wrap.grid_columnconfigure(0, weight=1)
        self._w_bg.append(left_wrap)

        self.sidebar_canvas = tk.Canvas(left_wrap, bg=p["bg"], highlightthickness=0, bd=0)
        sb_scroll = ttk.Scrollbar(left_wrap, orient="vertical", command=self.sidebar_canvas.yview)
        self.sidebar_canvas.configure(yscrollcommand=sb_scroll.set)
        self.sidebar_canvas.grid(row=0, column=0, sticky="nsew")
        sb_scroll.grid(row=0, column=1, sticky="ns")
        self._w_bg.append(self.sidebar_canvas)

        sb_inner = tk.Frame(self.sidebar_canvas, bg=p["bg"])
        sb_win = self.sidebar_canvas.create_window((0, 0), window=sb_inner, anchor="nw")
        sb_inner.bind("<Configure>", lambda _e: self.sidebar_canvas.configure(scrollregion=self.sidebar_canvas.bbox("all")))
        self.sidebar_canvas.bind("<Configure>", lambda e: self.sidebar_canvas.itemconfigure(sb_win, width=e.width))
        self._w_bg.append(sb_inner)

        # 1) Игроки
        self.players_box = tk.LabelFrame(sb_inner, text="", bg=p["bg"], fg=p["accent"], font=FONT_BOLD, padx=8, pady=6)
        self.players_box.pack(fill="x", padx=2, pady=(0, 6))
        self._w_bg.append(self.players_box)
        self._w_accent.append(self.players_box)
        self._add_tip("players_hdr", self.players_box, "players_tip")

        p_top = tk.Frame(self.players_box, bg=p["bg"])
        p_top.pack(fill="x")
        self._w_bg.append(p_top)
        self.nick_col_lbl = tk.Label(p_top, text="", bg=p["bg"], fg=p["muted"], font=FONT_SMALL)
        self.nick_col_lbl.pack(side="left")
        self._w_bg.append(self.nick_col_lbl)
        self._w_muted.append(self.nick_col_lbl)

        self.add_player_btn = xp_button(p_top, text="", command=lambda: self._add_player_row("", ""))
        self.add_player_btn.pack(side="right")
        self._w_btn.append(self.add_player_btn)

        self.players_list_frame = tk.Frame(self.players_box, bg=p["bg"])
        self.players_list_frame.pack(fill="x", pady=(4, 2))
        self.players_list_frame.grid_columnconfigure(0, weight=3)
        self.players_list_frame.grid_columnconfigure(1, weight=2)
        self.players_list_frame.grid_columnconfigure(2, weight=0)
        self._w_bg.append(self.players_list_frame)

        for p_item in self.config_data.get("players", [])[:MAX_PLAYERS]:
            self._add_player_row(p_item.get("nick", ""), p_item.get("target", ""))

        self.inc_no_tgt_var = tk.BooleanVar(value=True)
        self.chk_no_tgt = tk.Checkbutton(
            self.players_box, text="", variable=self.inc_no_tgt_var,
            bg=p["bg"], fg=p["fg"], activebackground=p["bg"], activeforeground=p["fg"],
            selectcolor=p["surface"], font=FONT_SMALL, command=self._schedule_reapply,
        )
        self.chk_no_tgt.pack(anchor="w", pady=(2, 0))
        self._w_chks_bg.append(self.chk_no_tgt)
        self._add_tip("inc_no_tgt", self.chk_no_tgt, "inc_no_tgt_tip")

        # 2) Сортировка и веса
        self.sort_box = tk.LabelFrame(sb_inner, text="", bg=p["bg"], fg=p["accent"], font=FONT_BOLD, padx=8, pady=6)
        self.sort_box.pack(fill="x", padx=2, pady=(0, 6))
        self._w_bg.append(self.sort_box)
        self._w_accent.append(self.sort_box)
        self._add_tip("sort_hdr", self.sort_box, "sort_tip")

        self.sort_var = tk.StringVar()
        self.sort_combo = ttk.Combobox(self.sort_box, textvariable=self.sort_var, state="readonly", style="XP.TCombobox")
        self.sort_combo.pack(fill="x", pady=(0, 6))
        self.sort_combo.bind("<<ComboboxSelected>>", self._on_sort_preset_changed)

        self.skill_bias_var = tk.DoubleVar(value=1.0)
        self.w_time_var = tk.DoubleVar(value=1.0)
        self.alpha_var = tk.DoubleVar(value=0.6)
        self.min_duo_var = tk.IntVar(value=0)
        self.max_duo_var = tk.IntVar(value=100)

        self.skill_bias_lbl = self._make_xp_slider(
            self.sort_box, self.skill_bias_var, -1.0, 2.0, 0.1,
            lambda _v: self._on_weight_slider(), "bias_tip", "skill_bias",
        )
        self.w_time_lbl = self._make_xp_slider(
            self.sort_box, self.w_time_var, 0.0, 2.0, 0.1,
            lambda _v: self._on_weight_slider(), "speed_tip", "w_time",
        )
        self.alpha_lbl = self._make_xp_slider(
            self.sort_box, self.alpha_var, 0.0, 1.0, 0.1,
            lambda _v: self._on_weight_slider(), "alpha_tip", "alpha",
        )
        self.min_duo_lbl = self._make_xp_slider(
            self.sort_box, self.min_duo_var, 0, 100, 5,
            self._on_min_duo_slider, "min_duo_tip", "min_duo",
        )
        self.max_duo_lbl = self._make_xp_slider(
            self.sort_box, self.max_duo_var, 0, 100, 5,
            self._on_max_duo_slider, "max_duo_tip", "max_duo",
        )

        # Диапазоны
        rng_frame = tk.Frame(self.sort_box, bg=p["bg"])
        rng_frame.pack(fill="x", pady=(4, 2))
        self._w_bg.append(rng_frame)
        self.min_time_var, self.max_time_var = tk.StringVar(), tk.StringVar()
        self.min_skill_var, self.max_skill_var = tk.StringVar(), tk.StringVar()
        self.min_pts_var, self.max_pts_var = tk.StringVar(), tk.StringVar()
        self.range_labels = []
        self.range_labels.append(self._make_range_row(rng_frame, 0, "range_time", "range_time_tip", self.min_time_var, self.max_time_var))
        self.range_labels.append(self._make_range_row(rng_frame, 1, "range_skill", "range_skill_tip", self.min_skill_var, self.max_skill_var))
        self.range_labels.append(self._make_range_row(rng_frame, 2, "range_pts", "range_pts_tip", self.min_pts_var, self.max_pts_var))

        self.hide_zero_var = tk.BooleanVar(value=True)
        self.chk_zero = tk.Checkbutton(
            self.sort_box, text="", variable=self.hide_zero_var,
            bg=p["bg"], fg=p["fg"], activebackground=p["bg"], activeforeground=p["fg"],
            selectcolor=p["surface"], font=FONT_SMALL, command=self._schedule_reapply,
        )
        self.chk_zero.pack(anchor="w")
        self._w_chks_bg.append(self.chk_zero)

        self.auto_solo_var = tk.BooleanVar(value=True)
        self.chk_solo = tk.Checkbutton(
            self.sort_box, text="", variable=self.auto_solo_var,
            bg=p["bg"], fg=p["fg"], activebackground=p["bg"], activeforeground=p["fg"],
            selectcolor=p["surface"], font=FONT_SMALL, command=self._schedule_reapply,
        )
        self.chk_solo.pack(anchor="w")
        self._w_chks_bg.append(self.chk_solo)

        # 3) Категории / Механики
        self.sub_nb = ttk.Notebook(sb_inner)
        self.sub_nb.pack(fill="x", padx=2, pady=(0, 6))

        self.cats_tab = tk.Frame(self.sub_nb, bg=p["panel"], padx=6, pady=6)
        self.mechs_tab = tk.Frame(self.sub_nb, bg=p["panel"], padx=6, pady=6)
        self._w_panel.extend([self.cats_tab, self.mechs_tab])
        self.sub_nb.add(self.cats_tab, text="Categories")
        self.sub_nb.add(self.mechs_tab, text="Mechanics")

        c_btns = tk.Frame(self.cats_tab, bg=p["panel"])
        c_btns.pack(fill="x", pady=(0, 4))
        self._w_panel.append(c_btns)
        self.btn_cat_all = xp_button(c_btns, text="", command=self._select_all_cats)
        self.btn_cat_all.pack(side="left", padx=(0, 4))
        self.btn_cat_chill = xp_button(c_btns, text="", command=self._select_chill_cats)
        self.btn_cat_chill.pack(side="left", padx=(0, 4))
        self.btn_cat_clr = xp_button(c_btns, text="", command=self._clear_all_cats)
        self.btn_cat_clr.pack(side="right")
        self._w_btn.extend([self.btn_cat_all, self.btn_cat_chill, self.btn_cat_clr])

        c_grid = tk.Frame(self.cats_tab, bg=p["panel"])
        c_grid.pack(fill="x")
        self._w_panel.append(c_grid)
        self.cat_vars: dict[str, tk.BooleanVar] = {}
        for i, cat in enumerate(ALL_CATEGORIES):
            v = tk.BooleanVar(value=(cat != "Fun"))
            self.cat_vars[cat] = v
            cb = tk.Checkbutton(
                c_grid, text=cat, variable=v,
                bg=p["panel"], fg=p["fg"], activebackground=p["panel"], activeforeground=p["fg"],
                selectcolor=p["surface"], font=FONT_SMALL, command=self._schedule_reapply,
            )
            cb.grid(row=i // 2, column=i % 2, sticky="w", padx=4, pady=1)
            self._w_chks_panel.append(cb)

        m_top = tk.Frame(self.mechs_tab, bg=p["panel"])
        m_top.pack(fill="x", pady=(0, 4))
        self._w_panel.append(m_top)
        self.mech_hint_lbl = tk.Label(m_top, text="", bg=p["panel"], fg=p["muted"], font=FONT_SMALL)
        self.mech_hint_lbl.pack(side="left")
        self._w_panel.append(self.mech_hint_lbl)
        self._w_muted.append(self.mech_hint_lbl)
        self._add_tip("mech_hint", self.mech_hint_lbl, "mech_tip")
        self.btn_mech_rst = xp_button(m_top, text="", command=self._reset_mechs)
        self.btn_mech_rst.pack(side="right")
        self._w_btn.append(self.btn_mech_rst)

        m_box = tk.Frame(self.mechs_tab, bg=p["surface"], relief="solid", bd=1)
        m_box.pack(fill="x")
        self._w_surface.append(m_box)
        self.mech_canvas = tk.Canvas(m_box, bg=p["surface"], height=170, highlightthickness=0)
        m_sc = ttk.Scrollbar(m_box, orient="vertical", command=self.mech_canvas.yview)
        self.mech_canvas.configure(yscrollcommand=m_sc.set)
        self.mech_canvas.pack(side="left", fill="both", expand=True)
        m_sc.pack(side="right", fill="y")
        self._w_surface.append(self.mech_canvas)

        m_inner = tk.Frame(self.mech_canvas, bg=p["surface"])
        m_win = self.mech_canvas.create_window((0, 0), window=m_inner, anchor="nw")
        m_inner.bind("<Configure>", lambda _e: self.mech_canvas.configure(scrollregion=self.mech_canvas.bbox("all")))
        self.mech_canvas.bind("<Configure>", lambda e: self.mech_canvas.itemconfigure(m_win, width=e.width))
        self._w_surface.append(m_inner)

        self.mech_states: dict[str, str] = {k: "." for k, _, _ in MECHANICS_LIST}
        self.mech_labels: dict[str, tk.Label] = {}
        self.mech_btns: dict[str, list[tk.Button]] = {}
        for key, ru_l, _en_l in MECHANICS_LIST:
            row = tk.Frame(m_inner, bg=p["surface"])
            row.pack(fill="x", padx=4, pady=1)
            self._w_surface.append(row)
            lbl = tk.Label(row, text=ru_l, bg=p["surface"], fg=p["fg"], font=FONT_SMALL, anchor="w")
            lbl.pack(side="left")
            self.mech_labels[key] = lbl
            seg = tk.Frame(row, bg=p["surface"])
            seg.pack(side="right")
            self._w_surface.append(seg)
            btns = []
            for sym, st in [("•", "."), ("+", "+"), ("−", "-")]:
                b = tk.Button(
                    seg, text=sym, width=2, font=FONT_SMALL, relief="raised", bd=1,
                    command=lambda k=key, s=st: self._set_mech_state(k, s),
                )
                b.pack(side="left", padx=1)
                btns.append(b)
            self.mech_btns[key] = btns
            self._paint_mech_row(key)

        # Закреплённые кнопки снизу сайдбара
        bot_act = tk.Frame(left_wrap, bg=p["bg"])
        bot_act.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self._w_bg.append(bot_act)
        self.search_btn = xp_button(bot_act, text="", primary=True, command=self.on_search_clicked)
        self.search_btn.pack(fill="x", pady=(0, 4))
        self._w_primary_btn.append(self.search_btn)

        row2 = tk.Frame(bot_act, bg=p["bg"])
        row2.pack(fill="x")
        self._w_bg.append(row2)
        self.catalog_btn = xp_button(row2, text="", command=self.on_catalog_clicked)
        self.catalog_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.refresh_btn = xp_button(row2, text="", command=self.on_manual_refresh_clicked)
        self.refresh_btn.pack(side="right")
        self._w_btn.extend([self.catalog_btn, self.refresh_btn])

        # === ПРАВАЯ КОЛОНКА (РЕЗУЛЬТАТ И ТАБЛИЦА) ===
        right_col = tk.Frame(self.tab_route, bg=p["bg"])
        right_col.grid(row=0, column=1, sticky="nsew", padx=(0, 6), pady=6)
        right_col.grid_rowconfigure(1, weight=1)
        right_col.grid_columnconfigure(0, weight=1)
        self._w_bg.append(right_col)

        sum_box = tk.LabelFrame(right_col, text="", bg=p["panel"], padx=8, pady=6)
        sum_box.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        sum_box.grid_columnconfigure(0, weight=1)
        self._w_panel.append(sum_box)

        self.players_summary_lbl = tk.Label(sum_box, text="", bg=p["panel"], fg=p["fg"], font=FONT_BOLD, anchor="w", justify="left")
        self.players_summary_lbl.grid(row=0, column=0, sticky="ew")
        self._w_panel.append(self.players_summary_lbl)
        self.route_summary_lbl = tk.Label(sum_box, text="", bg=p["panel"], fg=p["muted"], font=FONT_SMALL, anchor="w")
        self.route_summary_lbl.grid(row=1, column=0, sticky="ew")
        self._w_panel.append(self.route_summary_lbl)
        self._w_muted.append(self.route_summary_lbl)

        flt_right = tk.Frame(sum_box, bg=p["panel"])
        flt_right.grid(row=0, column=1, rowspan=2, sticky="e", padx=(8, 0))
        self._w_panel.append(flt_right)
        self.search_lbl = tk.Label(flt_right, text="", bg=p["panel"], fg=p["fg"], font=FONT_SMALL)
        self.search_lbl.pack(side="left", padx=(0, 4))
        self._w_panel.append(self.search_lbl)
        self.search_map_var = tk.StringVar()
        e_search = xp_entry(flt_right, textvariable=self.search_map_var, width=20)
        e_search.pack(side="left", padx=(0, 8))
        e_search.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        self._w_entries.append(e_search)

        self.show_all_var = tk.BooleanVar(value=False)
        self.chk_all = tk.Checkbutton(
            flt_right, text="", variable=self.show_all_var,
            bg=p["panel"], fg=p["fg"], activebackground=p["panel"], activeforeground=p["fg"],
            selectcolor=p["surface"], font=FONT_SMALL, command=self._schedule_reapply,
        )
        self.chk_all.pack(side="left")
        self._w_chks_panel.append(self.chk_all)

        tbl_box = tk.Frame(right_col, bg=p["in_border"], bd=1, relief="solid")
        tbl_box.grid(row=1, column=0, sticky="nsew")
        tbl_box.grid_rowconfigure(0, weight=1)
        tbl_box.grid_columnconfigure(0, weight=1)
        self._w_in_borders.append(tbl_box)

        self.tree = ttk.Treeview(tbl_box, columns=TABLE_COLUMNS, show="headings", style="XP.Treeview", selectmode="browse")
        col_specs = [
            ("num", 38, "center", False), ("map", 185, "w", True), ("category", 88, "center", False),
            ("stars", 62, "center", False), ("points", 52, "center", False), ("entry", 76, "center", False),
            ("median", 72, "center", False), ("time", 64, "center", False), ("duo", 54, "center", False),
            ("replay", 56, "center", False), ("mapper", 105, "w", False), ("mechanics", 190, "w", True),
        ]
        for c, w, anc, st in col_specs:
            self.tree.heading(c, text=c, command=lambda col=c: self._sort_table_by_column(col))
            self.tree.column(c, width=w, minwidth=34, anchor=anc, stretch=st)

        self.tree.tag_configure("odd", background=p["odd"], foreground=p["fg"])
        self.tree.tag_configure("even", background=p["even"], foreground=p["fg"])
        self.tree.tag_configure("extra", background=p["extra"], foreground=p["extra_fg"])
        TreeToolTip(self, self.tree)

        vsb = ttk.Scrollbar(tbl_box, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tbl_box, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<Double-1>", lambda _e: self._copy_selected_map())
        self.tree.bind("<Button-3>", self._on_tree_right_click)

        self.ctx_menu = tk.Menu(
            self, tearoff=0, bg=p["surface"], fg=p["fg"],
            activebackground=p["sel_bg"], activeforeground=p["sel_fg"], font=FONT_MAIN,
        )
        self.ctx_menu.add_command(label="", command=self._copy_selected_map)
        self.ctx_menu.add_command(label="", command=self._filter_by_selected_mapper)
        self.ctx_menu.add_command(label="", command=self._open_selected_in_details)
        self.ctx_menu.add_command(label="", command=self._open_selected_on_web)

        bot_bar = tk.Frame(right_col, bg=p["bg"])
        bot_bar.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self._w_bg.append(bot_bar)
        self.btn_copy = xp_button(bot_bar, text="", command=self._copy_selected_map)
        self.btn_copy.pack(side="left", padx=(0, 6))
        self.btn_details = xp_button(bot_bar, text="", command=self._open_selected_in_details)
        self.btn_details.pack(side="left", padx=(0, 6))
        self.btn_web = xp_button(bot_bar, text="", command=self._open_selected_on_web)
        self.btn_web.pack(side="left", padx=(0, 6))
        self.btn_export = xp_button(bot_bar, text="", command=self._export_route)
        self.btn_export.pack(side="left")
        self._w_btn.extend([self.btn_copy, self.btn_details, self.btn_web, self.btn_export])

    def _make_xp_slider(self, parent, var, frm, to, res, cmd, tip_key, tip_id):
        p = self.pal
        row = tk.Frame(parent, bg=p["bg"])
        row.pack(fill="x", pady=1)
        self._w_bg.append(row)
        lbl = tk.Label(row, text="", bg=p["bg"], fg=p["fg"], font=FONT_SMALL, width=22, anchor="w")
        lbl.pack(side="left")
        self._w_bg.append(lbl)
        self._add_tip(tip_id, lbl, tip_key)
        sc = tk.Scale(
            row, variable=var, from_=frm, to=to, resolution=res, orient="horizontal",
            showvalue=False, bg=p["bg"], troughcolor=p["surface"], activebackground=p["btn_active"],
            highlightthickness=0, bd=1, sliderlength=14, width=12, command=cmd,
        )
        sc.pack(side="right", fill="x", expand=True)
        self._w_scales.append(sc)
        return lbl

    def _make_range_row(self, parent, r_idx, l_key, t_key, v_min, v_max):
        p = self.pal
        row = tk.Frame(parent, bg=p["bg"])
        row.grid(row=r_idx, column=0, sticky="ew", pady=2)
        parent.grid_columnconfigure(0, weight=1)
        self._w_bg.append(row)

        lbl = tk.Label(row, text="", bg=p["bg"], fg=p["fg"], font=FONT_SMALL)
        lbl.pack(side="left")
        self._w_bg.append(lbl)
        self._add_tip(l_key, lbl, t_key)

        e2 = xp_entry(row, textvariable=v_max, width=7)
        e2.pack(side="right")
        dash = tk.Label(row, text="—", bg=p["bg"], fg=p["muted"], font=FONT_SMALL)
        dash.pack(side="right", padx=2)
        e1 = xp_entry(row, textvariable=v_min, width=7)
        e1.pack(side="right")
        e1.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        e2.bind("<KeyRelease>", lambda _e: self._schedule_reapply())
        self._w_entries.extend([e1, e2])
        self._w_bg.append(dash)
        self._w_muted.append(dash)
        return (lbl, l_key)

    def _set_mech_state(self, key: str, st: str):
        self.mech_states[key] = st
        self._paint_mech_row(key)
        self._schedule_reapply()

    def _paint_mech_row(self, key: str):
        p = self.pal
        st = self.mech_states[key]
        btns = self.mech_btns[key]
        colors = [
            (".", p["sel_bg"] if st == "." else p["btn_bg"], p["sel_fg"] if st == "." else p["fg"]),
            ("+", p["primary_bg"] if st == "+" else p["btn_bg"], "#FFFFFF" if st == "+" else p["fg"]),
            ("-", p["mech_exc"] if st == "-" else p["btn_bg"], "#FFFFFF" if st == "-" else p["fg"]),
        ]
        for b, (_s, bg, fg) in zip(btns, colors):
            b.configure(bg=bg, fg=fg, activebackground=bg, activeforeground=fg)

    # ------------------------------------------------------------------
    # TAB 2: КАРТЫ И ЧЕКПОИНТЫ
    # ------------------------------------------------------------------
    def _build_maps_tab(self):
        p = self.pal
        wrap = tk.Frame(self.tab_maps, bg=p["bg"], padx=10, pady=8)
        wrap.pack(fill="both", expand=True)
        self._w_bg.append(wrap)

        self.mp_search_box = tk.LabelFrame(wrap, text="", bg=p["bg"], fg=p["accent"], font=FONT_BOLD, padx=8, pady=6)
        self.mp_search_box.pack(fill="x", pady=(0, 8))
        self._w_bg.append(self.mp_search_box)
        self._w_accent.append(self.mp_search_box)

        top_s = tk.Frame(self.mp_search_box, bg=p["bg"])
        top_s.pack(fill="x")
        self._w_bg.append(top_s)
        self.mp_search_var = tk.StringVar()
        e_mp = xp_entry(top_s, textvariable=self.mp_search_var)
        e_mp.pack(side="left", fill="x", expand=True, padx=(0, 8))
        e_mp.bind("<KeyRelease>", self._on_map_search_key)
        self._w_entries.append(e_mp)
        self.cp_db_lbl = tk.Label(top_s, text="—", bg=p["bg"], fg=p["muted"], font=FONT_SMALL)
        self.cp_db_lbl.pack(side="right")
        self._w_bg.append(self.cp_db_lbl)
        self._w_muted.append(self.cp_db_lbl)

        self.mp_sug_box = tk.Listbox(
            self.mp_search_box, height=5, bg=p["surface"], fg=p["fg"],
            selectbackground=p["sel_bg"], selectforeground=p["sel_fg"],
            font=FONT_MAIN, relief="solid", bd=1,
        )
        self.mp_sug_box.bind("<<ListboxSelect>>", self._on_map_sug_select)

        # Карточка карты
        self.mp_card_box = tk.LabelFrame(wrap, text="", bg=p["panel"], fg=p["accent"], font=FONT_BOLD, padx=10, pady=8)
        self.mp_card_box.pack(fill="x", pady=(0, 8))
        self._w_panel.append(self.mp_card_box)
        self._w_accent.append(self.mp_card_box)

        hdr_row = tk.Frame(self.mp_card_box, bg=p["panel"])
        hdr_row.pack(fill="x")
        self._w_panel.append(hdr_row)
        self.md_title_lbl = tk.Label(hdr_row, text="—", bg=p["panel"], fg=p["fg"], font=("Tahoma", 11, "bold"))
        self.md_title_lbl.pack(side="left")
        self._w_panel.append(self.md_title_lbl)
        self.md_mapper_lbl = tk.Label(hdr_row, text="", bg=p["panel"], fg=p["accent_bright"], font=FONT_MAIN, cursor="hand2")
        self.md_mapper_lbl.pack(side="left", padx=(8, 0))
        self.md_mapper_lbl.bind("<Button-1>", self._open_mapper_web)

        self.md_page_btn = xp_button(hdr_row, text="", command=self._open_detail_page)
        self.md_page_btn.pack(side="right", padx=(4, 0))
        self.md_prev_btn = xp_button(hdr_row, text="", command=self._open_detail_preview)
        self.md_prev_btn.pack(side="right")
        self._w_btn.extend([self.md_page_btn, self.md_prev_btn])

        self.md_stats_frame = tk.Frame(self.mp_card_box, bg=p["panel"])
        self.md_stats_frame.pack(fill="x", pady=(8, 4))
        self._w_panel.append(self.md_stats_frame)
        self.md_team_canvas = tk.Canvas(self.mp_card_box, bg=p["panel"], height=34, highlightthickness=0)
        self.md_team_canvas.pack(fill="x")

        # Чекпоинты
        self.mp_cp_box = tk.LabelFrame(wrap, text="", bg=p["panel"], fg=p["accent"], font=FONT_BOLD, padx=10, pady=8)
        self.mp_cp_box.pack(fill="both", expand=True)
        self._w_panel.append(self.mp_cp_box)
        self._w_accent.append(self.mp_cp_box)

        cp_in_row = tk.Frame(self.mp_cp_box, bg=p["panel"])
        cp_in_row.pack(fill="x")
        self._w_panel.append(cp_in_row)
        self.cp_num_lbl = tk.Label(cp_in_row, text="", bg=p["panel"], fg=p["fg"], font=FONT_MAIN)
        self.cp_num_lbl.pack(side="left")
        self._w_panel.append(self.cp_num_lbl)
        self.cp_num_var = tk.StringVar(value="1")
        e_cpn = xp_entry(cp_in_row, textvariable=self.cp_num_var, width=6)
        e_cpn.pack(side="left", padx=(4, 14))
        e_cpn.bind("<KeyRelease>", lambda _e: self._render_cp_eta())
        self._w_entries.append(e_cpn)

        self.cp_timer_lbl = tk.Label(cp_in_row, text="", bg=p["panel"], fg=p["fg"], font=FONT_MAIN)
        self.cp_timer_lbl.pack(side="left")
        self._w_panel.append(self.cp_timer_lbl)
        self.cp_timer_var = tk.StringVar(value="")
        e_cpt = xp_entry(cp_in_row, textvariable=self.cp_timer_var, width=8)
        e_cpt.pack(side="left", padx=(4, 12))
        e_cpt.bind("<KeyRelease>", lambda _e: self._render_cp_eta())
        self._w_entries.append(e_cpt)

        self.cp_meta_lbl = tk.Label(cp_in_row, text="", bg=p["panel"], fg=p["muted"], font=FONT_SMALL)
        self.cp_meta_lbl.pack(side="right")
        self._w_panel.append(self.cp_meta_lbl)
        self._w_muted.append(self.cp_meta_lbl)

        self.cp_pills_frame = tk.Frame(self.mp_cp_box, bg=p["panel"])
        self.cp_pills_frame.pack(fill="x", pady=(6, 6))
        self._w_panel.append(self.cp_pills_frame)

        self.cp_eta_lbl = tk.Label(
            self.mp_cp_box, text="", bg=p["surface"], fg=p["fg"],
            font=FONT_MAIN, relief="solid", bd=1, anchor="w", justify="left", padx=8, pady=6,
        )
        self.cp_eta_lbl.pack(fill="x", pady=(0, 8))

        self.cp_seg_canvas = tk.Canvas(self.mp_cp_box, bg=p["surface"], highlightthickness=1, highlightbackground=p["in_border"])
        self.cp_seg_canvas.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # TAB 3: ГРАФИК И АКТИВНОСТЬ (НА TK.CANVAS)
    # ------------------------------------------------------------------
    def _build_graph_tab(self):
        p = self.pal
        wrap = tk.Frame(self.tab_graph, bg=p["bg"], padx=10, pady=6)
        wrap.pack(fill="both", expand=True)
        self._w_bg.append(wrap)

        # Верхняя панель игроков (до 5)
        self.g_top_box = tk.LabelFrame(wrap, text="", bg=p["bg"], fg=p["accent"], font=FONT_BOLD, padx=8, pady=6)
        self.g_top_box.pack(fill="x", pady=(0, 6))
        self._w_bg.append(self.g_top_box)
        self._w_accent.append(self.g_top_box)

        g_ctrl = tk.Frame(self.g_top_box, bg=p["bg"])
        g_ctrl.pack(fill="x")
        self._w_bg.append(g_ctrl)
        self.g_players_frame = tk.Frame(g_ctrl, bg=p["bg"])
        self.g_players_frame.pack(side="left", fill="x", expand=True)
        self._w_bg.append(self.g_players_frame)

        g_btns = tk.Frame(g_ctrl, bg=p["bg"])
        g_btns.pack(side="right", padx=(10, 0))
        self._w_bg.append(g_btns)
        self.g_from_btn = xp_button(g_btns, text="", command=self._graph_from_planner)
        self.g_from_btn.pack(side="left", padx=(0, 4))
        self.g_add_btn = xp_button(g_btns, text="", command=lambda: self._add_graph_nick(""))
        self.g_add_btn.pack(side="left", padx=(0, 6))
        self.g_build_btn = xp_button(g_btns, text="", primary=True, command=self.on_graph_build)
        self.g_build_btn.pack(side="left")
        self._w_btn.extend([self.g_from_btn, self.g_add_btn])
        self._w_primary_btn.append(self.g_build_btn)

        for gn in self.config_data.get("graph_nicks", [""])[:5]:
            self._add_graph_nick(gn)

        # Тулбар графика
        g_tb = tk.Frame(wrap, bg=p["panel"], relief="groove", bd=1, padx=6, pady=4)
        g_tb.pack(fill="x", pady=(0, 4))
        self._w_panel.append(g_tb)

        self.g_metric_btns: dict[str, tk.Button] = {}
        for m_key in ("pts", "peak", "skill", "maps"):
            b = xp_button(g_tb, text="", command=lambda k=m_key: self._set_graph_metric(k))
            b.pack(side="left", padx=2)
            self.g_metric_btns[m_key] = b

        g_sep = tk.Frame(g_tb, bg=p["border"], width=2)
        g_sep.pack(side="left", fill="y", padx=6)
        self._w_borders.append(g_sep)

        self.g_axis_btns: dict[str, tk.Button] = {}
        for a_key in ("dates", "day0"):
            b = xp_button(g_tb, text="", command=lambda k=a_key: self._set_graph_axis(k))
            b.pack(side="left", padx=2)
            self.g_axis_btns[a_key] = b

        self.g_tf_btns: dict[str, tk.Button] = {}
        for tf_key in ("all", "3y", "1y", "1m", "1w", "1d"):
            b = xp_button(g_tb, text="", command=lambda k=tf_key: self._set_graph_tf(k))
            b.pack(side="right", padx=1)
            self.g_tf_btns[tf_key] = b

        # Карточки сводки по игрокам
        self.g_summary_frame = tk.Frame(wrap, bg=p["bg"])
        self.g_summary_frame.pack(fill="x", pady=(0, 4))
        self._w_bg.append(self.g_summary_frame)

        # Главный Canvas графика
        self.graph_canvas = tk.Canvas(
            wrap, bg=p["surface"], height=270,
            highlightthickness=1, highlightbackground=p["in_border"], cursor="crosshair",
        )
        self.graph_canvas.pack(fill="both", expand=True, pady=(0, 4))
        self.graph_canvas.bind("<Configure>", lambda _e: self._draw_main_graph())
        self.graph_canvas.bind("<ButtonPress-1>", self._on_g_down)
        self.graph_canvas.bind("<B1-Motion>", self._on_g_drag)
        self.graph_canvas.bind("<ButtonRelease-1>", self._on_g_up)
        self.graph_canvas.bind("<Motion>", self._on_g_hover)
        self.graph_canvas.bind("<Leave>", lambda _e: self._hide_canvas_tip())
        self.graph_canvas.bind("<Double-1>", lambda _e: self._set_graph_tf("all"))
        self.graph_canvas.bind("<MouseWheel>", self._on_g_wheel)
        self.graph_canvas.bind("<Button-4>", self._on_g_wheel)
        self.graph_canvas.bind("<Button-5>", self._on_g_wheel)

        # Блок Активности
        self.act_box = tk.LabelFrame(wrap, text="", bg=p["panel"], fg=p["accent"], font=FONT_BOLD, padx=6, pady=4)
        self.act_box.pack(fill="x")
        self._w_panel.append(self.act_box)
        self._w_accent.append(self.act_box)

        act_top = tk.Frame(self.act_box, bg=p["panel"])
        act_top.pack(fill="x", pady=(0, 2))
        self._w_panel.append(act_top)
        self.act_stats_lbl = tk.Label(act_top, text="—", bg=p["panel"], fg=p["fg"], font=FONT_SMALL)
        self.act_stats_lbl.pack(side="left")
        self._w_panel.append(self.act_stats_lbl)

        self.act_tf_btns: dict[str, tk.Button] = {}
        for tf_key in ("all", "1y", "3m", "1m"):
            b = xp_button(act_top, text="", command=lambda k=tf_key: self._set_act_tf(k))
            b.pack(side="right", padx=1)
            self.act_tf_btns[tf_key] = b

        self.act_player_frame = tk.Frame(self.act_box, bg=p["panel"])
        self.act_player_frame.pack(fill="x", pady=(0, 2))
        self._w_panel.append(self.act_player_frame)

        self.act_canvas = tk.Canvas(
            self.act_box, bg=p["surface"], height=165,
            highlightthickness=1, highlightbackground=p["in_border"], cursor="crosshair",
        )
        self.act_canvas.pack(fill="x")
        self.act_canvas.bind("<Configure>", lambda _e: self._draw_activity_canvas())
        self.act_canvas.bind("<ButtonPress-1>", self._on_act_down)
        self.act_canvas.bind("<B1-Motion>", self._on_act_drag)
        self.act_canvas.bind("<ButtonRelease-1>", self._on_act_up)
        self.act_canvas.bind("<Motion>", self._on_act_hover)
        self.act_canvas.bind("<Leave>", lambda _e: self._hide_canvas_tip())
        self.act_canvas.bind("<MouseWheel>", self._on_act_wheel)
        self.act_canvas.bind("<Button-4>", self._on_act_wheel)
        self.act_canvas.bind("<Button-5>", self._on_act_wheel)

        self._paint_graph_toolbar()
        self._paint_act_toolbar()

    # ------------------------------------------------------------------
    # ЯЗЫК
    # ------------------------------------------------------------------
    def _toggle_lang(self):
        self.lang = "en" if self.lang == "ru" else "ru"
        self._save_config()
        self._apply_language()
        if self.displayed_rows:
            self._populate_table(self.displayed_rows)
        if self.selected_map_name:
            self._render_map_detail()
        if self.graph_players_data:
            self._prepare_activity_data(False)
            self._render_graph_summary()
            self._draw_main_graph()
            self._draw_activity_canvas()

    def _apply_language(self):
        self.title(self.tr("app_title"))
        self.main_nb.tab(0, text=self.tr("tab_main_route"))
        self.main_nb.tab(1, text=self.tr("tab_main_maps"))
        self.main_nb.tab(2, text=self.tr("tab_main_graph"))

        self.players_box.configure(text=self.tr("players_hdr"))
        self.nick_col_lbl.configure(text=f"{self.tr('nick_col')}  /  {self.tr('target_col')}")
        self.chk_no_tgt.configure(text=self.tr("inc_no_tgt"))
        self.sort_box.configure(text=self.tr("sort_hdr"))

        idx_l = 1 if self.lang == "ru" else 2
        self.sort_combo["values"] = [m[idx_l] for m in SORT_MODES]
        for k, ru_l, en_l, _ in SORT_MODES:
            if k == self.current_sort_key:
                self.sort_var.set(ru_l if idx_l == 1 else en_l)
                break

        self._refresh_slider_labels()
        self._refresh_duo_labels()
        for lbl, l_key in self.range_labels:
            lbl.configure(text=self.tr(l_key))

        self.chk_zero.configure(text=self.tr("hide_zero"))
        self.chk_solo.configure(text=self.tr("auto_solo"))
        self.sub_nb.tab(0, text=self.tr("tab_cats"))
        self.sub_nb.tab(1, text=self.tr("tab_mechs"))
        self.btn_cat_all.configure(text=self.tr("btn_all"))
        self.btn_cat_chill.configure(text=self.tr("btn_chill"))
        self.btn_cat_clr.configure(text=self.tr("btn_clear"))
        self.mech_hint_lbl.configure(text=self.tr("mech_hint"))
        self.btn_mech_rst.configure(text=self.tr("btn_clear"))

        for key, ru_l, en_l in MECHANICS_LIST:
            self.mech_labels[key].configure(text=ru_l if idx_l == 1 else en_l)

        self.search_btn.configure(text=self.tr("btn_search_loading" if self.is_busy else "btn_search"))
        self.catalog_btn.configure(text=self.tr("btn_catalog"))
        self.search_lbl.configure(text=self.tr("search_lbl"))
        self.chk_all.configure(text=self.tr("show_all"))

        for col in TABLE_COLUMNS:
            self.tree.heading(col, text=self.tr(f"col_{col}"))

        self.ctx_menu.entryconfigure(0, label=self.tr("ctx_copy"))
        self.ctx_menu.entryconfigure(1, label=self.tr("ctx_mapper"))
        self.ctx_menu.entryconfigure(2, label=self.tr("ctx_details"))
        self.ctx_menu.entryconfigure(3, label=self.tr("ctx_open"))

        self.btn_copy.configure(text=self.tr("btn_copy"))
        self.btn_details.configure(text=self.tr("btn_details"))
        self.btn_web.configure(text=self.tr("btn_web"))
        self.btn_export.configure(text=self.tr("btn_export"))

        # Tab 2
        self.mp_search_box.configure(text=self.tr("mp_search_hdr"))
        self.mp_card_box.configure(text=self.tr("mp_card_hdr"))
        self.mp_cp_box.configure(text=self.tr("mp_cp_hdr"))
        self.md_prev_btn.configure(text=self.tr("mp_preview"))
        self.md_page_btn.configure(text=self.tr("mp_page"))
        self.cp_num_lbl.configure(text=self.tr("mp_cp_num"))
        self.cp_timer_lbl.configure(text=self.tr("mp_cp_timer"))

        # Tab 3
        self.g_top_box.configure(text=self.tr("g_hdr"))
        self.g_from_btn.configure(text=self.tr("g_from_planner"))
        self.g_add_btn.configure(text=self.tr("g_add"))
        self.g_build_btn.configure(text=self.tr("g_build"))
        for k, b in self.g_metric_btns.items():
            b.configure(text=self.tr(f"gm_{k}"))
        for k, b in self.g_axis_btns.items():
            b.configure(text=self.tr(f"ga_{k}"))
        for k, b in self.g_tf_btns.items():
            b.configure(text=self.tr(f"tf_{k}"))
        for k, b in self.act_tf_btns.items():
            b.configure(text=self.tr(f"atf_{k}" if k != "all" else "tf_all"))
        self.act_box.configure(text=f"🗓 {self.tr('act_hint')}")

        for tid, tkey in [
            ("players_hdr", "players_tip"), ("inc_no_tgt", "inc_no_tgt_tip"),
            ("sort_hdr", "sort_tip"), ("skill_bias", "bias_tip"), ("w_time", "speed_tip"),
            ("alpha", "alpha_tip"), ("min_duo", "min_duo_tip"), ("max_duo", "max_duo_tip"),
            ("range_time", "range_time_tip"), ("range_skill", "range_skill_tip"),
            ("range_pts", "range_pts_tip"), ("mech_hint", "mech_tip"),
            ("theme_tip", "theme_tip"),
        ]:
            if tid in self.tips:
                self.tips[tid].text = self.tr(tkey)

        self._relayout_player_rows()
        self._update_cache_label()
        if not self.displayed_rows:
            self.players_summary_lbl.configure(text=self.tr("summary_empty"))
            self.route_summary_lbl.configure(text=self.tr("summary_hint"))
        self.status_lbl.configure(text=self.tr("status_ready"))

    # ------------------------------------------------------------------
    # ИГРОКИ (TAB 1)
    # ------------------------------------------------------------------
    def _add_player_row(self, nick: str = "", target: str = ""):
        if len(self.player_rows) >= MAX_PLAYERS:
            return
        p = self.pal
        nv, tv = tk.StringVar(value=nick), tk.StringVar(value=target)
        ne = xp_entry(self.players_list_frame, textvariable=nv)
        te = xp_entry(self.players_list_frame, textvariable=tv, width=9)
        self._w_entries.extend([ne, te])
        rd = {"nick_var": nv, "target_var": tv, "nick_e": ne, "target_e": te, "rem": None}
        if len(self.player_rows) > 0:
            rb = tk.Button(
                self.players_list_frame, text="✕", bg=p["del_bg"], fg=p["del_fg"],
                activebackground=p["del_bg"], activeforeground=p["del_fg"],
                relief="raised", bd=1, font=FONT_SMALL, width=2,
                command=lambda r=rd: self._remove_player_row(r),
            )
            self._w_del_btn.append(rb)
            rd["rem"] = rb
        self.player_rows.append(rd)
        self._relayout_player_rows()

    def _remove_player_row(self, rd: dict):
        if len(self.player_rows) <= 1:
            return
        for w in (rd["nick_e"], rd["target_e"], rd["rem"]):
            if w:
                if w in self._w_entries:
                    self._w_entries.remove(w)
                if w in self._w_del_btn:
                    self._w_del_btn.remove(w)
                w.destroy()
        self.player_rows.remove(rd)
        self._relayout_player_rows()
        self._schedule_reapply()

    def _relayout_player_rows(self):
        for i, rd in enumerate(self.player_rows):
            rd["nick_e"].grid(row=i, column=0, sticky="ew", padx=(0, 4), pady=2)
            rd["target_e"].grid(row=i, column=1, sticky="ew", padx=(0, 4), pady=2)
            if rd["rem"]:
                rd["rem"].grid(row=i, column=2, pady=2)
        if len(self.player_rows) >= MAX_PLAYERS:
            self.add_player_btn.configure(state="disabled", text=self.tr("max_10"))
        else:
            self.add_player_btn.configure(state="normal", text=f"{self.tr('add_friend')} ({len(self.player_rows)}/{MAX_PLAYERS})")

    # ------------------------------------------------------------------
    # СЛАЙДЕРЫ И ФИЛЬТРЫ (TAB 1)
    # ------------------------------------------------------------------
    def _on_sort_preset_changed(self, _e=None):
        lbl = self.sort_var.get()
        key = "balance"
        for k, ru_l, en_l, _ in SORT_MODES:
            if lbl == ru_l or lbl == en_l:
                key = k
                break
        self.current_sort_key = key
        preset = SORT_PRESETS.get(key)
        if preset is not None:
            self._updating_sliders = True
            self.skill_bias_var.set(preset[0])
            self.w_time_var.set(preset[1])
            self.alpha_var.set(preset[2])
            self._refresh_slider_labels()
            self._updating_sliders = False
        self._schedule_reapply()

    def _on_weight_slider(self):
        if self._updating_sliders:
            return
        self._refresh_slider_labels()
        self.current_sort_key = "custom"
        idx_l = 1 if self.lang == "ru" else 2
        self.sort_var.set(SORT_MODES[-1][idx_l])
        self._schedule_reapply()

    def _on_min_duo_slider(self, _v=None):
        v = int(self.min_duo_var.get())
        if v > int(self.max_duo_var.get()):
            self.max_duo_var.set(v)
        self._refresh_duo_labels()
        self._schedule_reapply()

    def _on_max_duo_slider(self, _v=None):
        v = int(self.max_duo_var.get())
        if v < int(self.min_duo_var.get()):
            self.min_duo_var.set(v)
        self._refresh_duo_labels()
        self._schedule_reapply()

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

    def _refresh_duo_labels(self):
        self.min_duo_lbl.configure(text=self.tr("min_duo_lbl", v=int(self.min_duo_var.get())))
        self.max_duo_lbl.configure(text=self.tr("max_duo_lbl", v=int(self.max_duo_var.get())))

    def _schedule_reapply(self):
        if self._reapply_job is not None:
            self.after_cancel(self._reapply_job)
        self._reapply_job = self.after(120, self._reapply_current_view)

    def _select_all_cats(self):
        for c, v in self.cat_vars.items():
            v.set(c != "Fun")
        self._schedule_reapply()

    def _select_chill_cats(self):
        for c, v in self.cat_vars.items():
            v.set(c not in ("Brutal", "Insane", "Fun"))
        self._schedule_reapply()

    def _clear_all_cats(self):
        for v in self.cat_vars.values():
            v.set(False)
        self._schedule_reapply()

    def _reset_mechs(self):
        for k in self.mech_states:
            self.mech_states[k] = "."
            self._paint_mech_row(k)
        self._schedule_reapply()

    # ------------------------------------------------------------------
    # ЗАГРУЗКА И КЭШ JSON
    # ------------------------------------------------------------------
    def _update_cache_label(self):
        self.db_badge_lbl.configure(text=f"{len(self.all_maps)} {'maps' if self.lang == 'en' else 'карт'}")
        if not self.rating_path.exists():
            self.cache_status_lbl.configure(text=self.tr("cache_missing"))
            return
        age = time.time() - self.rating_path.stat().st_mtime
        self.cache_status_lbl.configure(text=self.tr("cache_status", n=len(self.all_maps), age=self.format_age(age)))

    def _load_rating_from_disk(self) -> bool:
        if not self.rating_path.exists():
            return False
        try:
            with open(self.rating_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and data:
                self.all_maps = data
                self.map_by_name = {m["map"]: m for m in data}
                self._update_cache_label()
                return True
        except Exception:
            pass
        return False

    def _load_initial_rating(self):
        loaded = self._load_rating_from_disk()
        ttl_sec = max(1, int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))) * 3600
        need_dl = (not loaded) or ((time.time() - self.rating_path.stat().st_mtime) >= ttl_sec)
        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if need_dl and url:
            self.status_lbl.configure(text="Downloading maps_rating.json...")
            threading.Thread(target=self._download_rating_worker, args=(url, False), daemon=True).start()

    def on_manual_refresh_clicked(self):
        if time.time() - self.last_manual_refresh < MANUAL_REFRESH_COOLDOWN:
            return
        url = self.config_data.get("github_url", DEFAULT_GITHUB_URL).strip()
        if not url:
            return
        self.last_manual_refresh = time.time()
        self.refresh_btn.configure(state="disabled")
        self.status_lbl.configure(text="Updating maps_rating.json...")
        threading.Thread(target=self._download_rating_worker, args=(url, True), daemon=True).start()

    def _download_rating_worker(self, url: str, manual: bool):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlannerXP/2.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                parsed = json.loads(resp.read().decode("utf-8"))
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Invalid maps_rating.json")
            tmp = self.rating_path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(parsed, f, ensure_ascii=False)
            tmp.replace(self.rating_path)
            self.after(0, lambda: self._on_rating_downloaded(parsed, manual))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_rating_err(err, manual))

    def _on_rating_downloaded(self, parsed: list[dict], manual: bool):
        self.all_maps = parsed
        self.map_by_name = {m["map"]: m for m in parsed}
        self._update_cache_label()
        self.status_lbl.configure(text=self.tr("status_ready"))
        if manual or not self.displayed_rows:
            self._reapply_current_view()

    def _on_rating_err(self, err: str, manual: bool):
        self.status_lbl.configure(text=f"GitHub error: {err}")
        if manual:
            messagebox.showwarning("Error", err)

    def _tick_cooldown(self):
        el = time.time() - self.last_manual_refresh
        if self.last_manual_refresh > 0 and el < MANUAL_REFRESH_COOLDOWN:
            rem = int(MANUAL_REFRESH_COOLDOWN - el) + 1
            self.refresh_btn.configure(state="disabled", text=self.tr("btn_refresh_cd", s=rem))
        else:
            self.refresh_btn.configure(state="normal", text=self.tr("btn_refresh"))
        self.after(1000, self._tick_cooldown)

    def _ensure_checkpoints_loaded(self):
        if self.checkpoints_data is not None:
            return
        if self.cp_path.exists():
            try:
                with open(self.cp_path, "r", encoding="utf-8") as f:
                    self.checkpoints_data = json.load(f)
                self.cp_db_lbl.configure(text=f"{len(self.checkpoints_data)} maps with CPs")
                return
            except Exception:
                pass
        url = self.config_data.get("cp_url", DEFAULT_CP_URL).strip()
        if not url:
            return
        self.cp_db_lbl.configure(text="Loading...")
        threading.Thread(target=self._download_cp_worker, args=(url,), daemon=True).start()

    def _download_cp_worker(self, url: str):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlannerXP/2.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                parsed = json.loads(resp.read().decode("utf-8"))
            if isinstance(parsed, dict):
                tmp = self.cp_path.with_suffix(".tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, ensure_ascii=False)
                tmp.replace(self.cp_path)
                self.after(0, lambda: self._on_cp_loaded(parsed))
        except Exception as e:
            self.after(0, lambda err=str(e): self.cp_db_lbl.configure(text=f"CP err: {err[:30]}"))

    def _on_cp_loaded(self, parsed: dict):
        self.checkpoints_data = parsed
        self.cp_db_lbl.configure(text=f"{len(parsed)} maps with CPs")
        if self.selected_map_name:
            self._render_map_detail()

    def _open_settings_dialog(self):
        p = self.pal
        win = tk.Toplevel(self)
        win.title(self.tr("settings_title"))
        win.configure(bg=p["bg"])
        win.geometry("540x230")
        win.transient(self)
        win.grab_set()

        tk.Label(win, text=self.tr("settings_url"), bg=p["bg"], fg=p["fg"], font=FONT_MAIN, anchor="w").pack(fill="x", padx=14, pady=(12, 2))
        u_var = tk.StringVar(value=self.config_data.get("github_url", DEFAULT_GITHUB_URL))
        xp_entry(win, textvariable=u_var).pack(fill="x", padx=14, pady=(0, 8))

        tk.Label(win, text=self.tr("settings_cp_url"), bg=p["bg"], fg=p["fg"], font=FONT_MAIN, anchor="w").pack(fill="x", padx=14, pady=(0, 2))
        cp_var = tk.StringVar(value=self.config_data.get("cp_url", DEFAULT_CP_URL))
        xp_entry(win, textvariable=cp_var).pack(fill="x", padx=14, pady=(0, 8))

        tk.Label(win, text=self.tr("settings_ttl"), bg=p["bg"], fg=p["fg"], font=FONT_MAIN, anchor="w").pack(fill="x", padx=14, pady=(0, 2))
        ttl_h = int(self.config_data.get("ttl_hours", DEFAULT_TTL_HOURS))
        ttl_var = tk.StringVar(value=self.tr("ttl_168") if ttl_h >= 168 else self.tr("ttl_24"))
        ttk.Combobox(win, textvariable=ttl_var, values=[self.tr("ttl_24"), self.tr("ttl_168")], state="readonly", width=20, style="XP.TCombobox").pack(anchor="w", padx=14)

        def save():
            self.config_data["github_url"] = u_var.get().strip() or DEFAULT_GITHUB_URL
            self.config_data["cp_url"] = cp_var.get().strip() or DEFAULT_CP_URL
            self.config_data["ttl_hours"] = 168 if ("168" in ttl_var.get() or "7" in ttl_var.get()) else 24
            self._save_config()
            win.destroy()

        xp_button(win, text=self.tr("btn_save"), primary=True, command=save).pack(pady=12)

    # ------------------------------------------------------------------
    # ПРОФИЛИ DDNET (ПРЯМОЙ ЗАПРОС БЕЗ ПРОКСИ)
    # ------------------------------------------------------------------
    def _fetch_player_cached(self, nick: str) -> dict:
        now = time.time()
        cached = self.player_cache.get(nick)
        if cached and (now - cached["ts"] < PLAYER_CACHE_TTL):
            return cached

        encoded = urllib.parse.quote(nick, safe="")
        url = f"https://ddnet.org/players/?json2={encoded}"
        req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlannerXP/2.0"})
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

        pts = int(data.get("points", {}).get("points", 0) or 0)
        done = set()
        maps = []
        for cat_data in data.get("types", {}).values():
            for m_name, m_info in cat_data.get("maps", {}).items():
                fin = int(m_info.get("finishes", 0) or 0)
                if fin > 0:
                    done.add(m_name)
                    maps.append((
                        m_name,
                        int(m_info.get("points", 0) or 0),
                        int(m_info.get("first_finish", 0) or 0),
                        fin,
                    ))

        prof = {
            "ts": now,
            "nick": data.get("player", nick),
            "pts": pts,
            "done": done,
            "hours365": float(data.get("hours_played_past_365_days", 0) or 0),
            "activity": data.get("activity", []) or [],
            "maps": maps,
        }
        self.player_cache[nick] = prof
        return prof

    # ------------------------------------------------------------------
    # ПОДБОР МАРШРУТА И КАТАЛОГ (TAB 1)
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
        out, seen = [], set()
        for r in self.player_rows:
            nick = r["nick_var"].get().strip()
            t_str = r["target_var"].get().strip()
            if not nick or nick in seen:
                continue
            seen.add(nick)
            if not t_str:
                tgt = None
            else:
                try:
                    tgt = int(t_str)
                except ValueError:
                    raise ValueError(self.tr("err_target_int", n=nick))
            out.append((nick, tgt))
        return out

    def on_catalog_clicked(self):
        if not self.all_maps:
            messagebox.showwarning("Warning", self.tr("err_no_db"))
            return
        self.last_fetched_players = None
        self._reapply_current_view(force_catalog=True)

    def on_search_clicked(self):
        if self.is_busy:
            return
        if not self.all_maps:
            messagebox.showwarning("Warning", self.tr("err_no_db"))
            return
        try:
            p_in = self._collect_players_input()
        except ValueError as e:
            messagebox.showwarning("Warning", str(e))
            return
        if not p_in:
            messagebox.showwarning("Warning", self.tr("err_no_nick"))
            return
        if all(t is None for _, t in p_in):
            messagebox.showwarning("Warning", self.tr("err_no_target"))
            return

        self._save_config()
        self.is_busy = True
        self.search_btn.configure(state="disabled", text=self.tr("btn_search_loading"))
        threading.Thread(target=self._search_worker, args=(p_in,), daemon=True).start()

    def _search_worker(self, players_input):
        try:
            res = []
            tot = len(players_input)
            for idx, (nick, target) in enumerate(players_input, 1):
                self.after(0, lambda i=idx, t=tot, n=nick: self.status_lbl.configure(
                    text=self.tr("status_fetching", i=i, t=t, n=n)
                ))
                prof = self._fetch_player_cached(nick)
                res.append((nick, target, prof["pts"], prof["done"]))
            self.after(0, lambda: self._on_profiles_fetched(res))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_search_err(err))

    def _on_search_err(self, err: str):
        self.is_busy = False
        self.search_btn.configure(state="normal", text=self.tr("btn_search"))
        self.status_lbl.configure(text=err)
        messagebox.showerror("Error", err)

    def _on_profiles_fetched(self, results):
        self.is_busy = False
        self.search_btn.configure(state="normal", text=self.tr("btn_search"))
        self.last_fetched_players = results
        self._reapply_current_view(force_catalog=False)

    def _sort_candidates(self, candidates: list[dict]):
        key = self.current_sort_key
        bias = float(self.skill_bias_var.get())
        w_t = float(self.w_time_var.get())
        alpha = float(self.alpha_var.get())

        def eff_skill(m: dict) -> float:
            return (1.0 - alpha) * m["entry_skill_pts"] + alpha * m["median_skill_pts"]

        def cost(m: dict) -> float:
            return max(0.0, bias) * (eff_skill(m) / 1000.0) + w_t * (m["median_time_sec"] / 1800.0)

        if key == "pts_hour":
            candidates.sort(key=lambda m: (m["points"] / max(m["median_time_sec"] / 3600.0, 0.02), -m["median_skill_pts"]), reverse=True)
        elif key == "easy_fast":
            candidates.sort(key=lambda m: (cost(m), -m["points"]))
        elif key == "easy_med":
            candidates.sort(key=lambda m: (m["median_skill_pts"], m["entry_skill_pts"], -m["points"]))
        elif key == "easy_entry":
            candidates.sort(key=lambda m: (m["entry_skill_pts"], m["median_skill_pts"], -m["points"]))
        elif key == "hardest":
            candidates.sort(key=lambda m: (eff_skill(m), m["points"]), reverse=True)
        elif key == "fat":
            candidates.sort(key=lambda m: (-m["points"], m["median_skill_pts"]))
        elif key == "newest":
            candidates.sort(key=lambda m: (m.get("released", ""), -m["median_skill_pts"]), reverse=True)
        else:
            def score(m: dict) -> float:
                sn = eff_skill(m) / 1000.0
                tn = m["median_time_sec"] / 1800.0
                if bias >= 0:
                    return m["points"] / (0.2 + bias * sn + w_t * tn)
                return (m["points"] * (1.0 + abs(bias) * min(sn, 15.0))) / (0.2 + w_t * tn)
            candidates.sort(key=score, reverse=True)

    def _reapply_current_view(self, force_catalog: bool = False):
        self._reapply_job = None
        if not self.all_maps:
            return

        results = self.last_fetched_players
        combined_done: set[str] = set()
        max_needed = None

        if results is not None:
            parts = []
            max_needed = 0
            inc_no_tgt = self.inc_no_tgt_var.get()
            for nick, target, pts, done in results:
                if target is not None:
                    need = max(0, target - pts)
                    max_needed = max(max_needed, need)
                    parts.append(f"{nick}: {pts:,} → {target:,} (+{need:,})")
                    combined_done |= done
                else:
                    parts.append(f"{nick}: {pts:,} pts ({self.tr('help_tag')})")
                    if inc_no_tgt:
                        combined_done |= done
            self.players_summary_lbl.configure(text="   |   ".join(parts))
            if max_needed == 0:
                self.last_route_maps = []
                self.route_map_names = set()
                self._populate_table([])
                self.route_summary_lbl.configure(text=self.tr("goals_done"))
                return
        elif force_catalog or self.displayed_rows:
            self.players_summary_lbl.configure(text=self.tr("catalog_hdr"))
        else:
            return

        allowed_cats = {c.lower() for c, v in self.cat_vars.items() if v.get()}
        if results and len(results) >= 2 and self.auto_solo_var.get():
            allowed_cats.discard("solo")

        req_m = {k for k, s in self.mech_states.items() if s == "+"}
        exc_m = {k for k, s in self.mech_states.items() if s == "-"}
        min_d, max_d = float(self.min_duo_var.get()), float(self.max_duo_var.get())
        hide_zero = self.hide_zero_var.get()
        q = self.search_map_var.get().strip().lower()

        mt1 = self._parse_float_opt(self.min_time_var.get())
        mt2 = self._parse_float_opt(self.max_time_var.get())
        ms1 = self._parse_float_opt(self.min_skill_var.get())
        ms2 = self._parse_float_opt(self.max_skill_var.get())
        mp1 = self._parse_float_opt(self.min_pts_var.get())
        mp2 = self._parse_float_opt(self.max_pts_var.get())

        cands = []
        for m in self.all_maps:
            if m["map"] in combined_done:
                continue
            if hide_zero and m["points"] <= 0:
                continue
            if m["category"].lower() not in allowed_cats:
                continue
            if m["duo_percent"] < min_d or m["duo_percent"] > max_d:
                continue
            if mt1 is not None and mt1 > 0 and m["median_time_sec"] < mt1 * 60:
                continue
            if mt2 is not None and mt2 > 0 and m["median_time_sec"] > mt2 * 60:
                continue
            if ms1 is not None and m["median_skill_pts"] < ms1:
                continue
            if ms2 is not None and m["median_skill_pts"] > ms2:
                continue
            if mp1 is not None and m["points"] < mp1:
                continue
            if mp2 is not None and m["points"] > mp2:
                continue
            if q and (q not in m["map"].lower() and q not in (m.get("mapper") or "").lower()):
                continue
            mm = set(m.get("mechanics", []))
            if req_m and not req_m.issubset(mm):
                continue
            if exc_m and (exc_m & mm):
                continue
            cands.append(m)

        self._sort_candidates(cands)

        selected, r_names = [], set()
        if max_needed is not None:
            show_all = self.show_all_var.get()
            gained, total_sec, r_cnt, reached = 0, 0.0, 0, False
            for m in cands:
                if not show_all and reached:
                    break
                selected.append(m)
                if not reached:
                    r_names.add(m["map"])
                    gained += m["points"]
                    total_sec += m["median_time_sec"]
                    r_cnt += 1
                    if gained >= max_needed:
                        reached = True
            if reached:
                self.route_summary_lbl.configure(text=self.tr("route_done", c=r_cnt, g=f"{gained:,}", t=self.format_duration(total_sec), s=len(selected)))
            else:
                self.route_summary_lbl.configure(text=self.tr("route_partial", g=f"{gained:,}", need=f"{max_needed:,}", s=len(selected)))
        else:
            selected = cands
            r_names = {m["map"] for m in cands}
            self.route_summary_lbl.configure(text=self.tr("status_found", n=len(cands), p=0))

        self.last_route_maps = selected
        self.route_map_names = r_names
        self.col_sort_reverse.clear()
        self._populate_table(selected)
        self.status_lbl.configure(text=self.tr("status_found", n=len(cands), p=len(results) if results else 0))

    def _populate_table(self, rows: list[dict]):
        self.displayed_rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        idx_l = 1 if self.lang == "ru" else 2
        mech_dict = {k: (ru if idx_l == 1 else en) for k, ru, en in MECHANICS_LIST}

        for idx, m in enumerate(rows[:1000], 1):
            mechs = ", ".join(mech_dict.get(t, t) for t in m.get("mechanics", []))
            in_route = m["map"] in self.route_map_names
            tag = ("even" if idx % 2 == 0 else "odd") if in_route else "extra"
            rep = f"{m['replay_ratio']}×" if m.get("replay_ratio") else "—"
            self.tree.insert(
                "", "end", tags=(tag,),
                values=(
                    idx, m["map"], m["category"], format_stars(int(m["stars"])),
                    f"+{m['points']}", f"{m['entry_skill_pts']:,}", f"{m['median_skill_pts']:,}",
                    self.format_duration(m["median_time_sec"]), f"{m['duo_percent']}%",
                    rep, m.get("mapper") or "—", mechs,
                ),
            )

    def _sort_table_by_column(self, col: str):
        if not self.last_route_maps:
            return
        if col == "num":
            self.col_sort_reverse.clear()
            self._populate_table(self.last_route_maps)
            return
        rev = not self.col_sort_reverse.get(col, False)
        self.col_sort_reverse[col] = rev
        kf = {
            "map": lambda m: m["map"].lower(),
            "category": lambda m: m["category"].lower(),
            "stars": lambda m: m["stars"],
            "points": lambda m: m["points"],
            "entry": lambda m: m["entry_skill_pts"],
            "median": lambda m: m["median_skill_pts"],
            "time": lambda m: m["median_time_sec"],
            "duo": lambda m: m["duo_percent"],
            "replay": lambda m: m.get("replay_ratio") or 0,
            "mapper": lambda m: (m.get("mapper") or "").lower(),
            "mechanics": lambda m: len(m.get("mechanics", [])),
        }
        if col in kf:
            self._populate_table(sorted(self.displayed_rows, key=kf[col], reverse=rev))

    def _get_selected_map_name(self) -> str | None:
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return str(vals[1]) if vals else None

    def _copy_selected_map(self):
        name = self._get_selected_map_name()
        if not name:
            messagebox.showinfo("Info", self.tr("err_select_map"))
            return
        self.clipboard_clear()
        self.clipboard_append(name)
        self.status_lbl.configure(text=self.tr("status_copied", m=name))

    def _filter_by_selected_mapper(self):
        name = self._get_selected_map_name()
        if not name or name not in self.map_by_name:
            return
        mp = self.map_by_name[name].get("mapper") or ""
        if mp:
            self.search_map_var.set(mp)
            self._reapply_current_view()

    def _open_selected_in_details(self):
        name = self._get_selected_map_name()
        if not name:
            messagebox.showinfo("Info", self.tr("err_select_map"))
            return
        self.main_nb.select(1)
        self._select_map_detail(name)

    def _open_selected_on_web(self):
        name = self._get_selected_map_name()
        if not name:
            messagebox.showinfo("Info", self.tr("err_select_map"))
            return
        webbrowser.open(f"https://ddnet.org/maps/{urllib.parse.quote(name, safe='')}")

    def _on_tree_right_click(self, event):
        rid = self.tree.identify_row(event.y)
        if rid:
            self.tree.selection_set(rid)
            self.ctx_menu.tk_popup(event.x_root, event.y_root)

    def _export_route(self):
        if not self.displayed_rows:
            messagebox.showinfo("Info", self.tr("err_empty_export"))
            return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")], initialfile="ddnet_route.txt")
        if not fp:
            return
        with open(fp, "w", encoding="utf-8") as f:
            f.write(f"DDNet Route ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
            f.write(self.players_summary_lbl.cget("text") + "\n")
            f.write(self.route_summary_lbl.cget("text") + "\n" + "-" * 75 + "\n")
            for i, m in enumerate(self.displayed_rows, 1):
                f.write(
                    f"{i:>3}. {m['map']} [{m['category']}, {m['stars']}★] +{m['points']} pts | "
                    f"entry {m['entry_skill_pts']} / med {m['median_skill_pts']} | ~{self.format_duration(m['median_time_sec'])} | duo {m['duo_percent']}%\n"
                )
        self.status_lbl.configure(text=self.tr("saved_ok", p=fp))

    # ------------------------------------------------------------------
    # TAB 2: КАРТЫ И ЧЕКПОИНТЫ
    # ------------------------------------------------------------------
    def _on_main_tab_changed(self, _e=None):
        idx = self.main_nb.index(self.main_nb.select())
        if idx == 1:
            self._ensure_checkpoints_loaded()
        elif idx == 2:
            if not any(r["var"].get().strip() for r in self.graph_nick_rows):
                pl = [r["nick_var"].get().strip() for r in self.player_rows if r["nick_var"].get().strip()][:5]
                if pl:
                    self._set_graph_nicks(pl)

    def _on_map_search_key(self, _e=None):
        q = self.mp_search_var.get().strip().lower()
        self.mp_sug_box.delete(0, tk.END)
        if not q or not self.all_maps:
            self.mp_sug_box.pack_forget()
            return
        hits = [m for m in self.all_maps if q in m["map"].lower() or q in (m.get("mapper") or "").lower()][:20]
        if not hits:
            self.mp_sug_box.pack_forget()
            return
        for m in hits:
            self.mp_sug_box.insert(tk.END, f"{m['map']}  [{m['category']}]  ({m.get('mapper') or '—'})")
        self.mp_sug_box.pack(fill="x", pady=(4, 0))

    def _on_map_sug_select(self, _e=None):
        sel = self.mp_sug_box.curselection()
        if not sel:
            return
        line = self.mp_sug_box.get(sel[0])
        m_name = line.split("  [")[0]
        self.mp_sug_box.pack_forget()
        self._select_map_detail(m_name)

    def _select_map_detail(self, map_name: str):
        if map_name not in self.map_by_name:
            return
        self.selected_map_name = map_name
        self.mp_search_var.set(map_name)
        self._ensure_checkpoints_loaded()
        self._render_map_detail()

    def _open_mapper_web(self, _e=None):
        if self.selected_map_name and self.selected_map_name in self.map_by_name:
            mp = self.map_by_name[self.selected_map_name].get("mapper") or ""
            if mp:
                webbrowser.open(f"https://ddnet.org/mappers/{urllib.parse.quote(mp, safe='')}")

    def _open_detail_preview(self):
        if self.selected_map_name:
            webbrowser.open(f"https://ddnet.org/mappreview/?map={urllib.parse.quote(self.selected_map_name, safe='')}")

    def _open_detail_page(self):
        if self.selected_map_name:
            webbrowser.open(f"https://ddnet.org/maps/{urllib.parse.quote(self.selected_map_name, safe='')}")

    def _render_map_detail(self):
        m = self.map_by_name.get(self.selected_map_name)
        if not m:
            return
        p = self.pal
        en = self.lang == "en"
        self.md_title_lbl.configure(text=f"{m['map']}  [{m['category']} {format_stars(int(m['stars']))} • +{m['points']} pts]")
        mp = m.get("mapper") or ""
        self.md_mapper_lbl.configure(text=f"{'by' if en else 'автор:'} {mp}" if mp else "")

        for w in self.md_stats_frame.winfo_children():
            w.destroy()
        trng = m.get("time_range")
        tr_str = f"{self.format_duration(trng[0])} – {self.format_duration(trng[1])}" if trng else "—"
        rep_str = f"{m['replay_ratio']}× ({m.get('total_finishes', 0):,} / {m['unique_finishers']:,})" if m.get("replay_ratio") else f"{m['unique_finishers']:,}"

        cards = [
            ("Entry / Median Skill" if en else "Порог / Медиана скилла", f"{m['entry_skill_pts']:,} / {m['median_skill_pts']:,}", f"{'Released' if en else 'Релиз'}: {m.get('released', '—')}"),
            ("1st Finish (p25–p75)" if en else "Время 1-го финиша", self.format_duration(m["median_time_sec"]), tr_str),
            ("Replayability" if en else "Реиграбельность", rep_str, "Total / Unique" if en else "Всего / Уник."),
        ]
        for col_i, (h, v, sub) in enumerate(cards):
            self.md_stats_frame.grid_columnconfigure(col_i, weight=1)
            f = tk.Frame(self.md_stats_frame, bg=p["surface"], relief="solid", bd=1, padx=8, pady=5)
            f.grid(row=0, column=col_i, sticky="ew", padx=(0 if col_i == 0 else 4, 0))
            tk.Label(f, text=h, bg=p["surface"], fg=p["muted"], font=FONT_SMALL, anchor="w").pack(fill="x")
            tk.Label(f, text=v, bg=p["surface"], fg=p["accent"], font=("Tahoma", 10, "bold"), anchor="w").pack(fill="x")
            tk.Label(f, text=sub, bg=p["surface"], fg=p["muted"], font=FONT_SMALL, anchor="w").pack(fill="x")

        # Шкала размеров команд
        c = self.md_team_canvas
        c.delete("all")
        c.update_idletasks()
        W = max(300, c.winfo_width())
        ts = m.get("team_sizes") or [m["duo_percent"], 0, 0]
        share = m.get("team_share", 0)
        if sum(ts) > 0:
            txt = f"{'Team sizes' if en else 'Размеры команд'}: 2p={ts[0]}% • 3p={ts[1]}% • 4+p={ts[2]}%  ({'in /team' if en else 'доля /team'}: {share}%)"
            c.create_text(2, 8, text=txt, anchor="w", font=FONT_SMALL, fill=p["fg"])
            bw = W - 8
            x0 = 4
            for pct, col in zip(ts, p["graph_colors"][:3]):
                seg_w = int(bw * (pct / 100.0))
                if seg_w > 0:
                    c.create_rectangle(x0, 18, x0 + seg_w, 30, fill=col, outline="")
                    x0 += seg_w
            c.create_rectangle(4, 18, 4 + bw, 30, outline=p["in_border"])
        else:
            c.create_text(2, 16, text="No /team finishes (Solo or /team 0)" if en else "Нет записей в /team (Solo или /team 0)", anchor="w", font=FONT_SMALL, fill=p["muted"])

        # Чекпоинты
        for w in self.cp_pills_frame.winfo_children():
            w.destroy()
        self.cp_seg_canvas.delete("all")

        if not self.checkpoints_data or self.selected_map_name not in self.checkpoints_data:
            self.cp_meta_lbl.configure(text="No CP stats" if en else "Нет данных по чекам")
            self.cp_eta_lbl.configure(text="—")
            return

        info = self.checkpoints_data[self.selected_map_name]
        cp_keys = sorted(int(k) for k in info["cps"].keys())
        self.cp_meta_lbl.configure(text=f"{'CPs' if en else 'Чеков'}: {len(cp_keys)} (max #{info['max_cp']})")
        try:
            cur = int(self.cp_num_var.get())
        except ValueError:
            cur = cp_keys[0]
        if cur not in cp_keys and cp_keys:
            self.cp_num_var.set(str(cp_keys[0]))

        for k in cp_keys:
            b = xp_button(self.cp_pills_frame, text=f"{'CP' if en else 'Чек'} {k}", command=lambda num=k: self._pick_cp(num))
            b.pack(side="left", padx=2, pady=1)

        self._render_cp_eta()
        self._render_cp_segments(info, cp_keys)

    def _pick_cp(self, num: int):
        self.cp_num_var.set(str(num))
        self._render_cp_eta()

    def _render_cp_eta(self):
        if not self.selected_map_name or not self.checkpoints_data or self.selected_map_name not in self.checkpoints_data:
            return
        info = self.checkpoints_data[self.selected_map_name]
        en = self.lang == "en"
        cp_str = self.cp_num_var.get().strip()
        stat = info["cps"].get(cp_str)
        if not stat:
            self.cp_eta_lbl.configure(text=f"No stats for CP #{cp_str}" if en else f"Нет данных для чека №{cp_str}")
            return
        cp25, cp50, cp75 = stat["cp"]
        r25, r50, r75 = stat["rem"]
        t_min = self._parse_float_opt(self.cp_timer_var.get())
        if t_min is None or t_min <= 0:
            self.cp_eta_lbl.configure(
                text=(f"To CP {cp_str}: med {self.format_duration(cp50)} (p25–p75: {self.format_duration(cp25)}–{self.format_duration(cp75)}, n={stat['n']})\n"
                      f"Remaining: med {self.format_duration(r50)} (p25–p75: {self.format_duration(r25)}–{self.format_duration(r75)})")
                if en else
                (f"До чека {cp_str}: медиана {self.format_duration(cp50)} (p25–p75: {self.format_duration(cp25)}–{self.format_duration(cp75)}, n={stat['n']})\n"
                 f"Остаток после чека: медиана {self.format_duration(r50)} (p25–p75: {self.format_duration(r25)}–{self.format_duration(r75)})")
            )
            return

        u_sec = t_min * 60.0
        pace = max(0.25, min(4.0, u_sec / max(cp50, 1)))
        adj = 0.25 + 0.75 * pace
        e_fast = r25 * (0.4 + 0.6 * pace)
        e_real = r50 * adj
        e_slow = r75 * adj
        pct = min(99, max(1, round((cp50 / max(cp50 + r50, 1)) * 100)))
        self.cp_eta_lbl.configure(
            text=(f"Pace: {pace:.2f}× | Progress: ~{pct}%\n"
                  f"🟢 Smoothly: ~{self.format_duration(e_fast)} (total ~{self.format_duration(u_sec + e_fast)})   |   "
                  f"🔵 Realistic: ~{self.format_duration(e_real)} (total ~{self.format_duration(u_sec + e_real)})   |   "
                  f"🟠 Stuck: ~{self.format_duration(e_slow)}")
            if en else
            (f"Темп до чека {cp_str}: {pace:.2f}× | Прогресс: ~{pct}%\n"
             f"🟢 Бодро: ~{self.format_duration(e_fast)} (итого ~{self.format_duration(u_sec + e_fast)})   |   "
             f"🔵 Реалистично: ~{self.format_duration(e_real)} (итого ~{self.format_duration(u_sec + e_real)})   |   "
             f"🟠 Затупы: ~{self.format_duration(e_slow)}")
        )

    def _render_cp_segments(self, info: dict, cp_keys: list[int]):
        p = self.pal
        c = self.cp_seg_canvas
        c.delete("all")
        c.update_idletasks()
        W = max(400, c.winfo_width())
        en = self.lang == "en"
        segs = []
        prev = 0
        for k in cp_keys:
            s = info["cps"][str(k)]
            lbl = (f"Start → CP {k}" if en else f"Старт → Чек {k}") if prev == 0 else (f"CP {k-1} → CP {k}" if en else f"Чек {k-1} → {k}")
            segs.append((lbl, max(1, s["cp"][1] - prev), s["cp"][1]))
            prev = s["cp"][1]
        last = info["cps"][str(cp_keys[-1])]
        segs.append((f"CP {cp_keys[-1]} → Fin" if en else f"Чек {cp_keys[-1]} → Фин.", max(1, last["rem"][1]), last["cp"][1] + last["rem"][1]))

        max_d = max(x[1] for x in segs) or 1
        y = 10
        bar_x0, bar_x1 = 115, max(200, W - 135)
        for lbl, dur, cum in segs:
            ratio = dur / max_d
            col = p["cp_red"] if ratio > 0.75 else (p["cp_orange"] if ratio > 0.45 else p["cp_blue"])
            c.create_text(8, y + 7, text=lbl, anchor="w", font=FONT_SMALL, fill=p["fg"])
            c.create_rectangle(bar_x0, y, bar_x1, y + 14, fill=p["bg"], outline=p["border"])
            bw = max(6, int((bar_x1 - bar_x0) * ratio))
            c.create_rectangle(bar_x0, y, bar_x0 + bw, y + 14, fill=col, outline="")
            c.create_text(W - 8, y + 7, text=f"+{self.format_duration(dur)} (∑ {self.format_duration(cum)})", anchor="e", font=FONT_SMALL, fill=p["muted"])
            y += 22

    # ------------------------------------------------------------------
    # TAB 3: ГРАФИК ПРОГРЕССА И АКТИВНОСТИ
    # ------------------------------------------------------------------
    def _set_graph_nicks(self, nicks: list[str]):
        for r in self.graph_nick_rows:
            if r["entry"] in self._w_entries:
                self._w_entries.remove(r["entry"])
            if r["del"] and r["del"] in self._w_del_btn:
                self._w_del_btn.remove(r["del"])
            r["frame"].destroy()
        self.graph_nick_rows.clear()
        for n in nicks[:5]:
            self._add_graph_nick(n)

    def _add_graph_nick(self, nick: str = ""):
        if len(self.graph_nick_rows) >= 5:
            return
        p = self.pal
        idx = len(self.graph_nick_rows)
        col = p["graph_colors"][idx % len(p["graph_colors"])]
        f = tk.Frame(self.g_players_frame, bg=p["bg"])
        f.pack(side="left", padx=(0, 6))
        self._w_bg.append(f)

        dot = tk.Label(f, text="●", bg=p["bg"], fg=col, font=FONT_BOLD)
        dot.pack(side="left")
        v = tk.StringVar(value=nick)
        e = xp_entry(f, textvariable=v, width=13)
        e.pack(side="left", padx=2)
        e.bind("<Return>", lambda _e: self.on_graph_build())
        self._w_entries.append(e)

        del_btn = None
        rd = {"frame": f, "dot": dot, "entry": e, "del": None, "var": v}
        if idx > 0:
            del_btn = tk.Button(
                f, text="✕", bg=p["del_bg"], fg=p["del_fg"],
                activebackground=p["del_bg"], activeforeground=p["del_fg"],
                bd=1, font=FONT_SMALL, command=lambda r=rd: self._remove_graph_nick(r),
            )
            del_btn.pack(side="left")
            self._w_del_btn.append(del_btn)
            rd["del"] = del_btn

        self.graph_nick_rows.append(rd)
        self.g_add_btn.configure(state="disabled" if len(self.graph_nick_rows) >= 5 else "normal")

    def _remove_graph_nick(self, rd: dict):
        if len(self.graph_nick_rows) <= 1:
            return
        if rd["entry"] in self._w_entries:
            self._w_entries.remove(rd["entry"])
        if rd["del"] and rd["del"] in self._w_del_btn:
            self._w_del_btn.remove(rd["del"])
        if rd["frame"] in self._w_bg:
            self._w_bg.remove(rd["frame"])
        rd["frame"].destroy()
        self.graph_nick_rows.remove(rd)
        for i, r in enumerate(self.graph_nick_rows):
            r["dot"].configure(fg=self.pal["graph_colors"][i % len(self.pal["graph_colors"])])
        self.g_add_btn.configure(state="normal")

    def _graph_from_planner(self):
        nicks = [r["nick_var"].get().strip() for r in self.player_rows if r["nick_var"].get().strip()][:5]
        if not nicks:
            return
        self._set_graph_nicks(nicks)
        self.on_graph_build()

    def on_graph_build(self):
        if self.is_busy:
            return
        nicks, seen = [], set()
        for r in self.graph_nick_rows:
            n = r["var"].get().strip()
            if n and n not in seen:
                seen.add(n)
                nicks.append(n)
        if not nicks:
            messagebox.showinfo("Info", self.tr("err_no_nick"))
            return
        self._save_config()
        self.is_busy = True
        self.g_build_btn.configure(state="disabled")
        threading.Thread(target=self._graph_worker, args=(nicks,), daemon=True).start()

    def _graph_worker(self, nicks: list[str]):
        try:
            loaded = []
            for i, n in enumerate(nicks, 1):
                self.after(0, lambda idx=i, t=len(nicks), nm=n: self.status_lbl.configure(
                    text=self.tr("status_fetching", i=idx, t=t, n=nm)
                ))
                prof = self._fetch_player_cached(n)
                if not prof["maps"]:
                    raise ValueError(f"No map history for '{n}'.")
                loaded.append(prof)
            self.after(0, lambda: self._on_graph_loaded(loaded))
        except Exception as e:
            self.after(0, lambda err=str(e): self._on_graph_err(err))

    def _on_graph_err(self, err: str):
        self.is_busy = False
        self.g_build_btn.configure(state="normal")
        self.status_lbl.configure(text=err)
        messagebox.showerror("Error", err)

    def _on_graph_loaded(self, loaded: list[dict]):
        self.is_busy = False
        self.g_build_btn.configure(state="normal")
        self.status_lbl.configure(text=self.tr("status_ready"))
        self.graph_players_data = loaded
        self.act_player_idx = 0
        self._prepare_activity_data(True)
        self._rebuild_graph_series(True)

    def _paint_graph_toolbar(self):
        p = self.pal
        for k, b in self.g_metric_btns.items():
            act = k == self.graph_metric
            b.configure(bg=p["sel_bg"] if act else p["btn_bg"], fg=p["sel_fg"] if act else p["fg"], activebackground=p["sel_bg"] if act else p["btn_active"])
        for k, b in self.g_axis_btns.items():
            act = k == self.graph_axis
            b.configure(bg=p["sel_bg"] if act else p["btn_bg"], fg=p["sel_fg"] if act else p["fg"], activebackground=p["sel_bg"] if act else p["btn_active"])
        for k, b in self.g_tf_btns.items():
            act = k == self.graph_tf
            b.configure(bg=p["sel_bg"] if act else p["btn_bg"], fg=p["sel_fg"] if act else p["fg"], activebackground=p["sel_bg"] if act else p["btn_active"])

    def _paint_act_toolbar(self):
        p = self.pal
        for k, b in self.act_tf_btns.items():
            act = k == self.act_tf
            b.configure(bg=p["sel_bg"] if act else p["btn_bg"], fg=p["sel_fg"] if act else p["fg"], activebackground=p["sel_bg"] if act else p["btn_active"])

    def _set_graph_metric(self, m: str):
        self.graph_metric = m
        self._paint_graph_toolbar()
        if self.graph_players_data:
            self._rebuild_graph_series(False)

    def _set_graph_axis(self, a: str):
        self.graph_axis = a
        self._paint_graph_toolbar()
        if self.graph_players_data:
            self._rebuild_graph_series(True)

    def _set_graph_tf(self, tf: str):
        self.graph_tf = tf
        self._paint_graph_toolbar()
        if self.graph_full_bounds:
            mn, mx = self.graph_full_bounds
            wins = {"1d": 86400, "1w": 7 * 86400, "1m": 30 * 86400, "1y": 365 * 86400, "3y": 3 * 365 * 86400}
            w = wins.get(tf)
            self.graph_view_bounds = (mn, mx) if (not w or (mx - mn) <= w) else (mx - w, mx)
            self._draw_main_graph()

    def _build_series_for_player(self, prof: dict) -> list[dict]:
        valid = sorted((x for x in prof["maps"] if x[2] > 0), key=lambda x: x[2])
        if not valid:
            return []
        first_ts = valid[0][2]
        cum_pts, map_cnt = 0, 0
        rec_skills, top5 = [], []
        pts = []
        for m_name, m_pts, ts, _runs in valid:
            cum_pts += m_pts
            map_cnt += 1
            meta = self.map_by_name.get(m_name)
            if meta and meta["points"] > 0:
                rec_skills.append(meta["median_skill_pts"])
                if len(rec_skills) > 12:
                    rec_skills.pop(0)
                top5.append(meta["median_skill_pts"])
                top5.sort(reverse=True)
                del top5[5:]
            roll = round(sum(rec_skills) / len(rec_skills)) if rec_skills else 0
            peak = round(sum(top5) / len(top5)) if top5 else 0
            xv = (ts - first_ts) if self.graph_axis == "day0" else ts
            yv = roll if self.graph_metric == "skill" else (peak if self.graph_metric == "peak" else (map_cnt if self.graph_metric == "maps" else cum_pts))
            if pts and pts[-1]["x"] == xv:
                last = pts[-1]
                last.update(y=yv, pts=cum_pts, skill=roll, peak=peak, map_cnt=map_cnt)
                last["maps"].append((m_name, m_pts))
            else:
                pts.append({"x": xv, "y": yv, "ts": ts, "day_sec": ts - first_ts, "pts": cum_pts, "skill": roll, "peak": peak, "map_cnt": map_cnt, "maps": [(m_name, m_pts)]})
        return pts

    def _rebuild_graph_series(self, reset_bounds: bool):
        g_cols = self.pal["graph_colors"]
        self.graph_series_cache = []
        for i, p in enumerate(self.graph_players_data):
            pts = self._build_series_for_player(p)
            if pts:
                self.graph_series_cache.append({"nick": p["nick"], "color": g_cols[i % len(g_cols)], "pts": pts})
        if reset_bounds or not self.graph_full_bounds:
            xs = [pt["x"] for s in self.graph_series_cache for pt in s["pts"]]
            if xs:
                mn, mx = min(xs), max(xs)
                if mn == mx:
                    mx = mn + 60
                self.graph_full_bounds = (mn, mx)
            else:
                self.graph_full_bounds = (0, 60)
            self._set_graph_tf(self.graph_tf)
        self._render_graph_summary()
        self._draw_main_graph()
        self._draw_activity_canvas()

    def _render_graph_summary(self):
        for w in self.g_summary_frame.winfo_children():
            w.destroy()
        if not self.graph_players_data:
            return
        pal = self.pal
        en = self.lang == "en"
        now_sec = time.time()
        today_mid = int(now_sec // 86400) * 86400

        for idx, p in enumerate(self.graph_players_data):
            col = pal["graph_colors"][idx % len(pal["graph_colors"])]
            p_act = {it["date"]: float(it.get("hours_played", 0) or 0) for it in p.get("activity", []) if it.get("date")}
            dated = sorted((x for x in p["maps"] if x[2] > 0), key=lambda x: x[2])
            first_dt = datetime.fromtimestamp(dated[0][2], tz=timezone.utc).strftime("%Y-%m-%d") if dated else "—"
            last_ts = dated[-1][2] if dated else 0
            days_since = int((now_sec - last_ts) // 86400) if last_ts else 9999

            hard_name, hard_val, hard_ts = "—", -1, 0
            tot_runs = 0
            for m_name, _pts, ts, runs in p["maps"]:
                tot_runs += runs
                meta = self.map_by_name.get(m_name)
                if meta and meta["points"] > 0 and meta["median_skill_pts"] > hard_val:
                    hard_val, hard_name, hard_ts = meta["median_skill_pts"], m_name, ts
            hard_ago = f"{max(0, int((now_sec - hard_ts) // 86400))}{'d ago' if en else 'дн назад'}" if hard_ts else ""

            h30, hp30 = 0.0, 0.0
            for d_str, hrs in p_act.items():
                try:
                    dts = datetime.strptime(d_str, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
                except ValueError:
                    continue
                age = (today_mid - dts) / 86400.0
                if 0 <= age < 30:
                    h30 += hrs
                elif 30 <= age < 60:
                    hp30 += hrs
            nm30 = sum(1 for x in dated if (now_sec - x[2]) < 30 * 86400)

            if h30 < 1 and days_since > 30:
                form = f"💤 {'Inactive' if en else 'Не играет'} ({days_since}{'d' if en else 'д'})"
                fc = pal["muted"]
            elif h30 >= max(8.0, hp30 * 1.25) or nm30 >= 8:
                form = "🔥 Progressing" if en else "🔥 Прогрессирует"
                fc = pal["form_prog"]
            elif h30 >= 4 or nm30 >= 2:
                form = "⚡ Active" if en else "⚡ Активно играет"
                fc = pal["form_active"]
            else:
                form = "📉 Slowing down" if en else "📉 Идёт на спад"
                fc = pal["form_slow"]

            rep = (tot_runs / len(p["maps"])) if p["maps"] else 1.0
            row = tk.Frame(self.g_summary_frame, bg=pal["panel"], relief="solid", bd=1, padx=8, pady=3)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=f"● {p['nick']}", bg=pal["panel"], fg=col, font=FONT_BOLD, width=18, anchor="w").pack(side="left")
            tk.Label(row, text=form, bg=pal["panel"], fg=fc, font=FONT_BOLD, width=22, anchor="w").pack(side="left")
            tk.Label(
                row,
                text=f"{p['pts']:,} pts • 30{'d' if en else 'д'}: {round(h30)}{'h' if en else 'ч'} (+{nm30})  |  "
                     f"{'Hardest' if en else 'Топ карта'}: {hard_name} ({hard_val:,} {hard_ago})  |  "
                     f"{'Replay' if en else 'Реигр'}: {rep:.2f}×  |  {'Since' if en else 'С'} {first_dt}",
                bg=pal["panel"], fg=pal["fg"], font=FONT_SMALL, anchor="w",
            ).pack(side="left", fill="x", expand=True)

    def _draw_main_graph(self):
        p = self.pal
        c = self.graph_canvas
        c.delete("all")
        if not self.graph_series_cache or not self.graph_view_bounds:
            return
        c.update_idletasks()
        W, H = max(320, c.winfo_width()), max(180, c.winfo_height())
        pad_l, pad_r, pad_t, pad_b = 58, 18, 16, 28
        pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
        min_x, max_x = self.graph_view_bounds
        max_x = max(min_x + 1, max_x)
        span_x = max_x - min_x

        min_y, max_y = float("inf"), float("-inf")
        for s in self.graph_series_cache:
            prev = None
            for pt in s["pts"]:
                if pt["x"] < min_x:
                    prev = pt
                    continue
                if pt["x"] > max_x:
                    break
                min_y = min(min_y, pt["y"])
                max_y = max(max_y, pt["y"])
            if prev and prev["x"] <= min_x:
                min_y = min(min_y, prev["y"])
                max_y = max(max_y, prev["y"])
        if min_y == float("inf"):
            min_y, max_y = 0, 100
        if min_y < max_y * 0.12:
            min_y = 0
        if max_y <= min_y:
            max_y = min_y + 10
        py = (max_y - min_y) * 0.08
        min_y = max(0, int(min_y - py))
        max_y = int(max_y + py) + 1

        def to_x(x):
            return pad_l + ((x - min_x) / span_x) * pw

        def to_y(y):
            return pad_t + ph - ((y - min_y) / (max_y - min_y)) * ph

        # Сетка
        for i in range(6):
            val = round(min_y + ((max_y - min_y) / 5.0) * i)
            y = to_y(val)
            c.create_line(pad_l, y, W - pad_r, y, fill=p["grid"])
            lbl = f"{val/1000:.1f}k" if val >= 1000 else str(val)
            c.create_text(pad_l - 6, y, text=lbl, anchor="e", font=FONT_SMALL, fill=p["muted"])

        en = self.lang == "en"
        for i in range(6):
            xv = min_x + (span_x / 5.0) * i
            px = to_x(xv)
            c.create_line(px, pad_t, px, H - pad_b, fill=p["grid"])
            if self.graph_axis == "day0":
                xl = f"{round(xv/3600)}{'h' if en else 'ч'}" if span_x <= 3 * 86400 else f"{'D' if en else 'Д'}{round(xv/86400)}"
            else:
                dt = datetime.fromtimestamp(xv, tz=timezone.utc)
                xl = dt.strftime("%m-%d %H:%M") if span_x <= 3 * 86400 else (dt.strftime("%m-%d") if span_x <= 90 * 86400 else dt.strftime("%Y-%m"))
            c.create_text(px, H - pad_b + 6, text=xl, anchor="n", font=FONT_SMALL, fill=p["muted"])

        c.create_rectangle(pad_l, pad_t, W - pad_r, H - pad_b, outline=p["border"])

        full_max_x = self.graph_full_bounds[1] if self.graph_full_bounds else max_x
        for s in self.graph_series_cache:
            vis, last_b, first_a = [], None, None
            for pt in s["pts"]:
                if pt["x"] < min_x:
                    last_b = pt
                elif pt["x"] > max_x:
                    if not first_a:
                        first_a = pt
                    break
                else:
                    vis.append(pt)
            draw_pts = []
            if last_b:
                draw_pts.append(last_b)
            draw_pts.extend(vis)
            if first_a:
                draw_pts.append(first_a)

            last_real = s["pts"][-1]
            tail_x = min(max_x, full_max_x)
            if self.graph_axis != "day0" and last_real["x"] < tail_x and tail_x >= min_x and draw_pts:
                draw_pts.append({**last_real, "x": tail_x, "is_tail": True})
            if len(draw_pts) < 2:
                if len(draw_pts) == 1 and min_x <= draw_pts[0]["x"] <= max_x:
                    cx, cy = to_x(draw_pts[0]["x"]), to_y(draw_pts[0]["y"])
                    c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=s["color"], outline=s["color"])
                continue

            coords = []
            for pt in draw_pts:
                cx = max(pad_l, min(W - pad_r, to_x(pt["x"])))
                cy = max(pad_t, min(H - pad_b, to_y(pt["y"])))
                coords.extend((cx, cy))
            c.create_line(*coords, fill=s["color"], width=2.2)

            if len(vis) <= 55:
                for pt in vis:
                    cx, cy = to_x(pt["x"]), to_y(pt["y"])
                    c.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5, fill=s["color"], outline=s["color"])

        self._graph_meta = (pad_l, pad_r, pad_t, pad_b, W, H, min_x, max_x, span_x, to_x, to_y, full_max_x)

    def _on_g_down(self, event):
        if self.graph_view_bounds:
            self._g_drag = (event.x, self.graph_view_bounds)
            self._hide_canvas_tip()

    def _on_g_drag(self, event):
        if not self._g_drag or not self._graph_meta or not self.graph_full_bounds:
            return
        start_x, (b0, b1) = self._g_drag
        pad_l, pad_r, _, _, W, _, *_ = self._graph_meta
        pw = max(100, W - pad_l - pad_r)
        span = b1 - b0
        dx = -((event.x - start_x) / pw) * span
        f0, f1 = self.graph_full_bounds
        n0, n1 = b0 + dx, b1 + dx
        if n0 < f0:
            n0, n1 = f0, f0 + span
        if n1 > f1:
            n1 = f1
            n0 = max(f0, f1 - span)
        self.graph_view_bounds = (n0, n1)
        self.graph_tf = ""
        self._paint_graph_toolbar()
        self._draw_main_graph()

    def _on_g_up(self, _e):
        self._g_drag = None

    def _on_g_wheel(self, event):
        if not self._graph_meta or not self.graph_view_bounds or not self.graph_full_bounds:
            return
        pad_l, pad_r, _, _, W, _, *_ = self._graph_meta
        pw = max(100, W - pad_l - pad_r)
        frac = max(0.0, min(1.0, (event.x - pad_l) / pw))
        b0, b1 = self.graph_view_bounds
        f0, f1 = self.graph_full_bounds
        cur = b1 - b0
        zoom_in = getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4
        new_span = max(60, min(f1 - f0, cur * (0.76 if zoom_in else 1.30)))
        anchor = b0 + frac * cur
        n0 = anchor - frac * new_span
        n1 = n0 + new_span
        if n0 < f0:
            n0, n1 = f0, f0 + new_span
        if n1 > f1:
            n1 = f1
            n0 = max(f0, f1 - new_span)
        self.graph_view_bounds = (n0, n1)
        self.graph_tf = ""
        self._paint_graph_toolbar()
        self._draw_main_graph()

    def _on_g_hover(self, event):
        if self._g_drag or not self._graph_meta or not self.graph_series_cache:
            return
        pad_l, pad_r, pad_t, pad_b, W, H, min_x, max_x, span_x, to_x, to_y, full_max_x = self._graph_meta
        if not (pad_l <= event.x <= W - pad_r and pad_t <= event.y <= H - pad_b):
            self._hide_canvas_tip()
            return
        p = self.pal
        self.graph_canvas.delete("hover_ov")
        self.graph_canvas.create_line(event.x, pad_t, event.x, H - pad_b, fill=p["muted"], dash=(3, 3), tags="hover_ov")

        target_x = min_x + ((event.x - pad_l) / max(1, W - pad_l - pad_r)) * span_x
        en = self.lang == "en"
        lines = []
        for s in self.graph_series_cache:
            last_r = s["pts"][-1]
            if self.graph_axis != "day0" and target_x > last_r["x"] and target_x <= full_max_x:
                best, dot_x, on_tail = last_r, target_x, True
            else:
                best = min(s["pts"], key=lambda pt: abs(pt["x"] - target_x))
                dot_x, on_tail = best["x"], False
            if min_x <= dot_x <= max_x:
                cx, cy = to_x(dot_x), to_y(best["y"])
                self.graph_canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=s["color"], outline=p["fg"], tags="hover_ov")

            val = (f"{best['skill']:,} {'avg med' if en else 'ср. мед.'}" if self.graph_metric == "skill"
                   else f"{best['peak']:,} {'top-5 med' if en else 'топ-5 мед.'}" if self.graph_metric == "peak"
                   else f"{best['map_cnt']:,} {'maps' if en else 'карт'}" if self.graph_metric == "maps"
                   else f"{best['pts']:,} pts")
            dt_s = datetime.fromtimestamp(best["ts"], tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
            dl = f"{'Day' if en else 'День'} {best['day_sec']//86400} ({dt_s})" if self.graph_axis == "day0" else dt_s
            tail_s = f" [{'last finish' if en else 'посл. финиш'}]" if on_tail else ""
            lines.append(f"{s['nick']}: {val} ({dl}{tail_s})")
            if len(self.graph_series_cache) == 1 and not on_tail and best["maps"]:
                top = sorted(best["maps"], key=lambda x: x[1], reverse=True)[:3]
                lines.extend(f"  +{x[1]} {x[0]}" for x in top)

        self._show_canvas_tip("\n".join(lines), event.x_root + 14, event.y_root + 14)

    # ------------------------------------------------------------------
    # АКТИВНОСТЬ (МЕСЯЦЫ -> 7-РЯДНАЯ СЕТКА КУБИКОВ)
    # ------------------------------------------------------------------
    def _prepare_activity_data(self, reset_tf: bool):
        for w in self.act_player_frame.winfo_children():
            w.destroy()
        if not self.graph_players_data:
            return
        if self.act_player_idx >= len(self.graph_players_data):
            self.act_player_idx = 0

        pal = self.pal
        if len(self.graph_players_data) > 1:
            for idx, pl in enumerate(self.graph_players_data):
                act_ok = bool(pl.get("activity"))
                b = xp_button(
                    self.act_player_frame, text=pl["nick"],
                    command=lambda i=idx: self._pick_act_player(i),
                )
                if idx == self.act_player_idx:
                    b.configure(bg=pal["sel_bg"], fg=pal["sel_fg"], activebackground=pal["sel_bg"])
                if not act_ok:
                    b.configure(state="disabled")
                b.pack(side="left", padx=(0, 4))

        p = self.graph_players_data[self.act_player_idx]
        self.act_daily_map = {}
        for it in p.get("activity", []):
            d = it.get("date")
            if d:
                self.act_daily_map[d] = self.act_daily_map.get(d, 0.0) + float(it.get("hours_played", 0) or 0)

        self.act_fin_day, self.act_fin_mon = {}, {}
        for _nm, pts, ts, _r in p.get("maps", []):
            if ts <= 0:
                continue
            d_s = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            ym = d_s[:7]
            c0, p0 = self.act_fin_day.get(d_s, (0, 0))
            self.act_fin_day[d_s] = (c0 + 1, p0 + pts)
            mc0, mp0 = self.act_fin_mon.get(ym, (0, 0))
            self.act_fin_mon[ym] = (mc0 + 1, mp0 + pts)

        if not self.act_daily_map:
            self.act_stats_lbl.configure(text="—")
            self.act_full_bounds = None
            return

        min_ts, max_ts = float("inf"), float("-inf")
        tot_h, act_d = 0.0, 0
        wd_h = [0.0] * 7
        for d_s, hrs in self.act_daily_map.items():
            try:
                ts = int(datetime.strptime(d_s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
            except ValueError:
                continue
            min_ts, max_ts = min(min_ts, ts), max(max_ts, ts)
            tot_h += hrs
            if hrs > 0:
                act_d += 1
                wd_h[datetime.fromtimestamp(ts, tz=timezone.utc).weekday()] += hrs

        today_ts = int(time.time() // 86400) * 86400
        max_ts = max(max_ts, today_ts)
        max_strk, run = 0, 0
        ts = int(min_ts)
        while ts <= today_ts:
            ds = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            if self.act_daily_map.get(ds, 0) > 0:
                run += 1
                max_strk = max(max_strk, run)
            else:
                run = 0
            ts += 86400

        cur_strk, chk = 0, today_ts
        if self.act_daily_map.get(datetime.fromtimestamp(chk, tz=timezone.utc).strftime("%Y-%m-%d"), 0) <= 0:
            chk -= 86400
        while chk >= min_ts:
            ds = datetime.fromtimestamp(chk, tz=timezone.utc).strftime("%Y-%m-%d")
            if self.act_daily_map.get(ds, 0) > 0:
                cur_strk += 1
                chk -= 86400
            else:
                break

        en = self.lang == "en"
        wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] if en else ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        best_wd = max(range(7), key=lambda i: wd_h[i])
        self.act_stats_lbl.configure(
            text=(f"{p['nick']} — Total: {round(tot_h):,}h ({act_d}d) • Max streak: {max_strk}d • Cur: {cur_strk}d • Top: {wd_names[best_wd]} ({round(wd_h[best_wd])}h)"
                  if en else
                  f"{p['nick']} — Всего: {round(tot_h):,}ч ({act_d} актив. дн.) • Макс. стрик: {max_strk}д • Текущий: {cur_strk}д • Топ: {wd_names[best_wd]} ({round(wd_h[best_wd])}ч)")
        )

        self.act_full_bounds = (int(min_ts), max(int(min_ts) + 29 * 86400, int(max_ts)))
        if reset_tf:
            self._set_act_tf("1y")

    def _pick_act_player(self, idx: int):
        self.act_player_idx = idx
        self._prepare_activity_data(True)
        self._draw_activity_canvas()

    def _set_act_tf(self, tf: str):
        self.act_tf = tf
        self._paint_act_toolbar()
        if not self.act_full_bounds:
            return
        mn, mx = self.act_full_bounds
        wins = {"1m": 30 * 86400, "3m": 90 * 86400, "1y": 365 * 86400}
        w = wins.get(tf)
        self.act_view_bounds = (mn, mx) if (not w or (mx - mn) <= w) else (mx - w, mx)
        self._draw_activity_canvas()

    def _day_color(self, hrs: float) -> str:
        if hrs <= 0:
            return self.pal["act_zero"]
        if hrs < 1.0:
            return "#E5B83B"
        if hrs < 4.0:
            return "#34B86E"
        return "#D64545"

    def _draw_activity_canvas(self):
        p = self.pal
        c = self.act_canvas
        c.delete("all")
        self.act_hitboxes = []
        if not self.act_view_bounds or not self.act_daily_map:
            return
        c.update_idletasks()
        W, H = max(320, c.winfo_width()), max(140, c.winfo_height())
        en = self.lang == "en"
        start_d = (int(self.act_view_bounds[0]) // 86400) * 86400
        end_d = (int(self.act_view_bounds[1]) // 86400) * 86400
        span_days = (end_d - start_d) // 86400 + 1

        if span_days <= 310:
            pad_l, pad_r, pad_t, pad_b = 34, 10, 20, 8
            pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
            dow0 = datetime.fromtimestamp(start_d, tz=timezone.utc).weekday()
            grid_start = start_d - dow0 * 86400
            tot_grid = (end_d - grid_start) // 86400 + 1
            cols = max(1, (tot_grid + 6) // 7)
            step_x = pw / cols
            step_y = ph / 7.0
            gx = max(2, min(5, int(step_x * 0.12)))
            gy = max(2, min(4, int(step_y * 0.16)))
            cw, ch = max(3, step_x - gx), max(4, step_y - gy)

            wd_n = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] if en else ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
            for r in (0, 2, 4, 6):
                c.create_text(pad_l - 5, pad_t + r * step_y + ch / 2, text=wd_n[r], anchor="e", font=FONT_SMALL, fill=p["muted"])

            last_lbl_x, last_ym = -999, ""
            for col in range(cols):
                x = pad_l + col * step_x
                for row in range(7):
                    ts = grid_start + (col * 7 + row) * 86400
                    if start_d <= ts <= end_d:
                        ym = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m")
                        if ym != last_ym and x - last_lbl_x >= 46:
                            c.create_text(x, pad_t - 4, text=ym, anchor="sw", font=FONT_SMALL, fill=p["accent"])
                            last_lbl_x, last_ym = x, ym
                        break
                for row in range(7):
                    ts = grid_start + (col * 7 + row) * 86400
                    if not (start_d <= ts <= end_d):
                        continue
                    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                    ds = dt.strftime("%Y-%m-%d")
                    hrs = self.act_daily_map.get(ds, 0.0)
                    col_f = self._day_color(hrs)
                    y = pad_t + row * step_y
                    c.create_rectangle(x, y, x + cw, y + ch, fill=col_f, outline=p["border"] if hrs <= 0 else "")
                    if cw >= 46:
                        txt_c = p["muted"] if hrs <= 0 else ("#000000" if hrs < 4 else "#FFFFFF")
                        lbl = f"{dt.day} · {hrs:.1f}{'h' if en else 'ч'}" if hrs > 0 else str(dt.day)
                        c.create_text(x + cw / 2, y + ch / 2, text=lbl, font=FONT_SMALL, fill=txt_c)
                    self.act_hitboxes.append({"x": x, "y": y, "w": cw, "h": ch, "kind": "day", "label": ds, "hrs": hrs})
            return

        # Месячные столбики
        pad_l, pad_r, pad_t, pad_b = 40, 14, 16, 24
        pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
        by_m: dict[str, dict] = {}
        ts = start_d
        while ts <= end_d:
            ds = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            ym = ds[:7]
            b = by_m.setdefault(ym, {"hrs": 0.0, "act": 0, "tot": 0, "s": ts, "e": ts})
            h = self.act_daily_map.get(ds, 0.0)
            b["hrs"] += h
            b["tot"] += 1
            b["e"] = ts
            if h > 0:
                b["act"] += 1
            ts += 86400
        bars = list(by_m.items())
        if not bars:
            return
        max_h = max(max(b["hrs"] for _, b in bars), 10.0)
        for i in range(4):
            v = round((max_h / 3.0) * i)
            y = pad_t + ph - (v / max_h) * ph
            c.create_line(pad_l, y, W - pad_r, y, fill=p["grid"])
            c.create_text(pad_l - 5, y, text=f"{v}{'h' if en else 'ч'}", anchor="e", font=FONT_SMALL, fill=p["muted"])

        step = pw / len(bars)
        bw = max(3, step * 0.72)
        every = max(1, (len(bars) + 11) // 12)
        for i, (ym, b) in enumerate(bars):
            avg = b["hrs"] / max(1, b["tot"])
            col = p["act_zero"] if b["hrs"] <= 0 else ("#E5B83B" if avg < 0.4 else ("#34B86E" if avg < 1.8 else "#D64545"))
            x = pad_l + i * step + (step - bw) / 2
            bh = 8 if b["hrs"] <= 0 else max(8, (b["hrs"] / max_h) * ph)
            y = pad_t + ph - bh
            c.create_rectangle(x, y, x + bw, pad_t + ph, fill=col, outline=p["border"] if b["hrs"] <= 0 else "")
            if b["hrs"] >= 1 and bw >= 20:
                c.create_text(x + bw / 2, y - 2, text=f"{b['hrs']:.0f}", anchor="s", font=FONT_SMALL, fill=p["fg"])
            if i % every == 0:
                c.create_text(x + bw / 2, H - pad_b + 4, text=ym[2:], anchor="n", font=FONT_SMALL, fill=p["muted"])
            self.act_hitboxes.append({"x": pad_l + i * step, "y": pad_t, "w": step, "h": ph, "kind": "month", "label": ym, **b})

    def _on_act_down(self, event):
        if self.act_view_bounds:
            self._act_drag = (event.x, self.act_view_bounds, False)

    def _on_act_drag(self, event):
        if not self._act_drag or not self.act_full_bounds:
            return
        sx, (b0, b1), moved = self._act_drag
        if abs(event.x - sx) > 4:
            moved = True
        self._act_drag = (sx, (b0, b1), moved)
        W = max(200, self.act_canvas.winfo_width() - 50)
        span = b1 - b0
        dx = -((event.x - sx) / W) * span
        f0, f1 = self.act_full_bounds
        n0, n1 = b0 + dx, b1 + dx
        if n0 < f0:
            n0, n1 = f0, f0 + span
        if n1 > f1:
            n1 = f1
            n0 = max(f0, f1 - span)
        self.act_view_bounds = (int(n0), int(n1))
        self.act_tf = ""
        self._paint_act_toolbar()
        self._draw_activity_canvas()
        self._hide_canvas_tip()

    def _on_act_up(self, event):
        drag = self._act_drag
        self._act_drag = None
        if drag and not drag[2]:
            for hb in self.act_hitboxes:
                if hb["x"] <= event.x <= hb["x"] + hb["w"] and hb["y"] <= event.y <= hb["y"] + hb["h"]:
                    if hb["kind"] == "month":
                        self.act_view_bounds = (hb["s"], max(hb["s"] + 27 * 86400, hb["e"]))
                        self.act_tf = ""
                        self._paint_act_toolbar()
                        self._draw_activity_canvas()
                    break

    def _on_act_wheel(self, event):
        if not self.act_view_bounds or not self.act_full_bounds:
            return
        pw = max(100, self.act_canvas.winfo_width() - 55)
        frac = max(0.0, min(1.0, (event.x - 40) / pw))
        b0, b1 = self.act_view_bounds
        f0, f1 = self.act_full_bounds
        cur = b1 - b0
        zoom_in = getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4
        new_span = max(14 * 86400, min(f1 - f0, cur * (0.72 if zoom_in else 1.35)))
        anchor = b0 + frac * cur
        n0 = anchor - frac * new_span
        n1 = n0 + new_span
        if n0 < f0:
            n0, n1 = f0, f0 + new_span
        if n1 > f1:
            n1 = f1
            n0 = max(f0, f1 - new_span)
        self.act_view_bounds = (int(n0), int(n1))
        self.act_tf = ""
        self._paint_act_toolbar()
        self._draw_activity_canvas()

    def _on_act_hover(self, event):
        if self._act_drag:
            return
        hit = next((hb for hb in self.act_hitboxes if hb["x"] <= event.x <= hb["x"] + hb["w"] and hb["y"] <= event.y <= hb["y"] + hb["h"]), None)
        if not hit:
            self._hide_canvas_tip()
            return
        en = self.lang == "en"
        if hit["kind"] == "day":
            fin = self.act_fin_day.get(hit["label"])
            f_txt = f"\n🏁 +{fin[0]} {'maps' if en else 'карт'} (+{fin[1]} pts)" if fin else ""
            txt = f"{hit['label']}: {hit['hrs']:.1f} {'h played' if en else 'ч сыграно'}{f_txt}"
        else:
            fin = self.act_fin_mon.get(hit["label"])
            f_txt = f"\n🏁 +{fin[0]} {'maps' if en else 'карт'} (+{fin[1]} pts)" if fin else ""
            txt = f"{hit['label']}: {hit['hrs']:.1f} {'h' if en else 'ч'} ({hit['act']}/{hit['tot']} {'days' if en else 'дн.'}){f_txt}"
        self._show_canvas_tip(txt, event.x_root + 14, event.y_root + 14)

    def _show_canvas_tip(self, text: str, x: int, y: int):
        self._hide_canvas_tip()
        self._canvas_tip_win = _create_xp_tip(self, text, x, y)

    def _hide_canvas_tip(self):
        if self._canvas_tip_win is not None:
            try:
                self._canvas_tip_win.destroy()
            except tk.TclError:
                pass
            self._canvas_tip_win = None


if __name__ == "__main__":
    app = DDNetPlannerXPApp()
    app.mainloop()
