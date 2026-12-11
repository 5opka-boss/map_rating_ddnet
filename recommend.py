import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_GITHUB_URL = (
    "https://raw.githubusercontent.com/5opka-boss/map_rating_ddnet/main/maps_rating.json"
)
RATING_FILENAME = "maps_rating.json"
CONFIG_FILENAME = "ddnet_planner_config.json"
DEFAULT_TTL_HOURS = 24
PLAYER_CACHE_TTL = 300
MAX_PLAYERS = 10

ALL_CATEGORIES = [
    "Novice", "Moderate", "Brutal", "Insane", "Dummy",
    "DDmaX.Easy", "DDmaX.Next", "DDmaX.Pro", "DDmaX.Nut",
    "Oldschool", "Solo", "Race", "Event", "Fun",
]

ALL_MECHANICS = [
    "rifle", "grenade", "shotgun", "jetpack", "walljump", "dragger",
    "dfreeze", "ehook", "tele_laser", "tele_gun", "tele_grenade",
    "ninja", "plasma", "solo_part", "oldlaser", "crazy_shotgun", "tune",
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
    ("custom", "Свой баланс (ручные веса)", "Custom balance (manual weights)", None),
]

TEXTS = {
    "ru": {
        "title": "=== DDNet Route & Difficulty Planner (CLI) ===",
        "db_loading": "Проверяем базу карт...",
        "db_downloading": "Скачиваем свежий maps_rating.json с GitHub...",
        "db_ready": "База карт загружена: {n} карт.",
        "db_fail_fallback": "Не удалось обновить базу ({err}), используем локальный кэш.",
        "db_fail_fatal": "Не удалось загрузить базу карт: {err}",
        "saved_players": "\nСохранённые игроки: {p}",
        "use_saved": "Использовать этих игроков? (Enter = да, n = ввести заново): ",
        "add_players_hint": "\nВведи от 1 до 10 игроков (пустой Enter на нике — закончить ввод):",
        "ask_nick": "Игрок #{n} — ник в DDNet: ",
        "ask_target": "  Цель (pts) для '{nick}' (Enter = без цели, просто помощь): ",
        "err_int": "Ошибка: введи целое число!",
        "err_no_nick": "Нужен хотя бы один игрок!",
        "err_no_target": "Укажи цель хотя бы одному игроку!",
        "ask_inc_no_tgt": "Учитывать пройденные карты друзей без цели? (Enter = да, n = нет): ",
        "ask_sort_hdr": "\nРежимы сортировки:",
        "ask_sort": "Выбери режим (1–12, Enter = 1): ",
        "ask_bias": "  Упор скилла от -1.0 (сложнее) до +2.0 (легче) [Enter = 1.0]: ",
        "ask_w_time": "  Важность скорости от 0.0 до 2.0 [Enter = 1.0]: ",
        "ask_alpha": "  Ориентир скилла 0..100% (0=порог, 100=медиана) [Enter = 60]: ",
        "cats_avail": "\nДоступные категории: {c}",
        "ask_cats": "Какие категории ИСКЛЮЧИТЬ? (через запятую, 'chill'=убрать Brutal/Insane, Enter=ничего): ",
        "ask_auto_solo": "Авто-исключить Solo (раз игроков >= 2)? (Enter = да, n = нет): ",
        "ask_hide_zero": "Скрыть карты на 0 pts (Fun)? (Enter = да, n = нет): ",
        "mechs_avail": "\nДоступные механики: {m}",
        "ask_req_mechs": "Какие механики ОБЯЗАТЕЛЬНЫ (+) через запятую? (Enter = пропустить): ",
        "ask_exc_mechs": "Какие механики ИСКЛЮЧИТЬ (-) через запятую? (Enter = пропустить): ",
        "range_hint": "\nФильтры диапазонов (формат: от-до, например 50-100, 50- или -100; Enter = пропустить):",
        "ask_duo": "  Дуо % (0..100): ",
        "ask_time": "  Время прохождения в минутах: ",
        "ask_skill": "  Медианный скилл (pts): ",
        "ask_pts": "  Очки за карту (pts): ",
        "ask_show_all": "Показать ВСЕ подходящие карты вместо остановки на цели? (y / Enter=нет): ",
        "fetching": "\nЗагружаем профиль {i}/{t}: '{nick}'...",
        "fetch_err": "Ошибка загрузки '{nick}': {err}",
        "not_found": "Игрок '{nick}' не найден на ddnet.org!",
        "goals_done": "\nВсе заданные цели по поинтам уже выполнены!",
        "summary_route": "Маршрут до цели: {c} карт (+{g} pts, суммарно ~{t}). Показано строк: {s}",
        "summary_partial": "Подходящие карты закончились: можно добрать +{g} из +{need} pts ({s} карт).",
        "col_hdr": "{num:<3} | {map:<24} | {cat:<10} | {st:<3} | {pts:<5} | {ent:<7} | {med:<7} | {tm:<7} | {duo:<5} | {rel:<10} | {mech}",
        "c_num": "№", "c_map": "Карта", "c_cat": "Категория", "c_st": "★", "c_pts": "Очки",
        "c_ent": "Порог", "c_med": "Медиана", "c_tm": "Время", "c_duo": "Дуо%", "c_rel": "Релиз", "c_mech": "Механики",
        "post_menu": "\nДействия: [1] Изменить фильтры/сортировку  [2] Экспорт в .txt  [3] Сменить игроков  [4] Обновить базу карт  [0] Выход: ",
        "exported": "Маршрут сохранён в файл: {p}",
        "help_tag": "помощь",
        "dur_s": "{s}с", "dur_m": "{m}м", "dur_hm": "{h}ч{m:02d}м",
    },
    "en": {
        "title": "=== DDNet Route & Difficulty Planner (CLI) ===",
        "db_loading": "Checking maps database...",
        "db_downloading": "Downloading fresh maps_rating.json from GitHub...",
        "db_ready": "Map database loaded: {n} maps.",
        "db_fail_fallback": "Failed to update DB ({err}), using local cache.",
        "db_fail_fatal": "Failed to load map database: {err}",
        "saved_players": "\nSaved players: {p}",
        "use_saved": "Use these players? (Enter = yes, n = enter new): ",
        "add_players_hint": "\nEnter 1 to 10 players (empty Enter on nick to finish):",
        "ask_nick": "Player #{n} — DDNet nick: ",
        "ask_target": "  Target (pts) for '{nick}' (Enter = no target, helper): ",
        "err_int": "Error: enter an integer!",
        "err_no_nick": "At least one player is required!",
        "err_no_target": "At least one player must have a point target!",
        "ask_inc_no_tgt": "Exclude maps beaten by friends without target? (Enter = yes, n = no): ",
        "ask_sort_hdr": "\nSort modes:",
        "ask_sort": "Choose mode (1–12, Enter = 1): ",
        "ask_bias": "  Skill bias from -1.0 (harder) to +2.0 (easier) [Enter = 1.0]: ",
        "ask_w_time": "  Speed importance from 0.0 to 2.0 [Enter = 1.0]: ",
        "ask_alpha": "  Skill reference 0..100% (0=entry, 100=median) [Enter = 60]: ",
        "cats_avail": "\nAvailable categories: {c}",
        "ask_cats": "Categories to EXCLUDE (comma-separated, 'chill'=exclude Brutal/Insane, Enter=none): ",
        "ask_auto_solo": "Auto-exclude Solo when players >= 2? (Enter = yes, n = no): ",
        "ask_hide_zero": "Hide 0-pt maps (Fun)? (Enter = yes, n = no): ",
        "mechs_avail": "\nAvailable mechanics: {m}",
        "ask_req_mechs": "REQUIRED mechanics (+) comma-separated (Enter = skip): ",
        "ask_exc_mechs": "EXCLUDED mechanics (-) comma-separated (Enter = skip): ",
        "range_hint": "\nRange filters (format: min-max, e.g. 50-100, 50- or -100; Enter = skip):",
        "ask_duo": "  Duo % (0..100): ",
        "ask_time": "  Completion time (minutes): ",
        "ask_skill": "  Median skill (pts): ",
        "ask_pts": "  Map points (pts): ",
        "ask_show_all": "Show ALL matching maps beyond target? (y / Enter=no): ",
        "fetching": "\nFetching profile {i}/{t}: '{nick}'...",
        "fetch_err": "Error fetching '{nick}': {err}",
        "not_found": "Player '{nick}' not found on ddnet.org!",
        "goals_done": "\nAll specified point targets are already reached!",
        "summary_route": "Route to target: {c} maps (+{g} pts, total ~{t}). Rows shown: {s}",
        "summary_partial": "Ran out of matching maps: max +{g} of +{need} pts ({s} maps).",
        "col_hdr": "{num:<3} | {map:<24} | {cat:<10} | {st:<3} | {pts:<5} | {ent:<7} | {med:<7} | {tm:<7} | {duo:<5} | {rel:<10} | {mech}",
        "c_num": "#", "c_map": "Map", "c_cat": "Category", "c_st": "★", "c_pts": "Pts",
        "c_ent": "Entry", "c_med": "Median", "c_tm": "Time", "c_duo": "Duo%", "c_rel": "Released", "c_mech": "Mechanics",
        "post_menu": "\nActions: [1] Change filters/sort  [2] Export .txt  [3] Change players  [4] Update map DB  [0] Exit: ",
        "exported": "Route saved to: {p}",
        "help_tag": "helper",
        "dur_s": "{s}s", "dur_m": "{m}m", "dur_hm": "{h}h{m:02d}m",
    },
}


class DDNetCLI:
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent
        self.rating_path = self.base_dir / RATING_FILENAME
        self.config_path = self.base_dir / CONFIG_FILENAME
        self.config = self._load_config()
        self.lang = self.config.get("lang", "ru")
        if self.lang not in ("ru", "en"):
            self.lang = "ru"
        self.player_cache: dict[str, tuple[float, int, set[str]]] = {}
        self.all_maps: list[dict] = []

    def tr(self, key: str, **kwargs) -> str:
        t = TEXTS[self.lang].get(key, key)
        return t.format(**kwargs) if kwargs else t

    def format_duration(self, sec: float) -> str:
        s = max(0, int(round(sec)))
        if s < 60:
            return self.tr("dur_s", s=s)
        h, rem = divmod(s, 3600)
        m, _ = divmod(rem, 60)
        if h > 0:
            return self.tr("dur_hm", h=h, m=m)
        return self.tr("dur_m", m=m)

    def _load_config(self) -> dict:
        default = {
            "lang": "ru",
            "players": [],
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
        self.config["lang"] = self.lang
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def load_maps(self, force: bool = False) -> bool:
        print(self.tr("db_loading"))
        ttl_sec = max(1, int(self.config.get("ttl_hours", DEFAULT_TTL_HOURS))) * 3600
        exists = self.rating_path.exists()
        need_dl = force or (not exists) or ((time.time() - self.rating_path.stat().st_mtime) >= ttl_sec)

        if need_dl:
            url = self.config.get("github_url", DEFAULT_GITHUB_URL).strip()
            print(self.tr("db_downloading"))
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlannerCLI/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    raw = resp.read().decode("utf-8")
                parsed = json.loads(raw)
                if not isinstance(parsed, list) or not parsed:
                    raise ValueError("Empty JSON")
                tmp = self.rating_path.with_suffix(".tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, ensure_ascii=False)
                tmp.replace(self.rating_path)
                self.all_maps = parsed
                print(self.tr("db_ready", n=len(self.all_maps)))
                return True
            except Exception as e:
                if exists:
                    print(self.tr("db_fail_fallback", err=e))
                else:
                    print(self.tr("db_fail_fatal", err=e))
                    return False

        try:
            with open(self.rating_path, "r", encoding="utf-8") as f:
                self.all_maps = json.load(f)
            print(self.tr("db_ready", n=len(self.all_maps)))
            return True
        except Exception as e:
            print(self.tr("db_fail_fatal", err=e))
            return False

    def fetch_player(self, nick: str) -> tuple[int | None, set[str]]:
        now = time.time()
        cached = self.player_cache.get(nick)
        if cached and (now - cached[0] < PLAYER_CACHE_TTL):
            return cached[1], cached[2]

        encoded = urllib.parse.quote(nick, safe="")
        url = f"https://ddnet.org/players/?json2={encoded}"
        req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlannerCLI/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, set()
            raise RuntimeError(f"HTTP {e.code}") from e

        if not data or "points" not in data:
            return None, set()

        pts = int(data.get("points", {}).get("points", 0))
        done = set()
        for cat_data in data.get("types", {}).values():
            for m_name, m_info in cat_data.get("maps", {}).items():
                if m_info.get("finishes", 0) > 0:
                    done.add(m_name)

        self.player_cache[nick] = (now, pts, done)
        return pts, done

    def choose_language(self):
        ans = input(f"Language / Язык ([1] Русский, [2] English, Enter = {self.lang.upper()}): ").strip()
        if ans == "1":
            self.lang = "ru"
        elif ans == "2":
            self.lang = "en"
        self._save_config()

    def ask_players(self) -> list[tuple[str, int | None]]:
        saved = [p for p in self.config.get("players", []) if p.get("nick", "").strip()]
        if saved:
            preview = ", ".join(
                f"{p['nick']} ({p['target'] or self.tr('help_tag')})" for p in saved
            )
            print(self.tr("saved_players", p=preview))
            ans = input(self.tr("use_saved")).strip().lower()
            if ans in ("", "y", "yes", "д", "да"):
                res = []
                for p in saved:
                    t_str = str(p.get("target", "")).strip()
                    res.append((p["nick"].strip(), int(t_str) if t_str.isdigit() else None))
                if any(t is not None for _, t in res):
                    return res

        while True:
            print(self.tr("add_players_hint"))
            players = []
            seen = set()
            for idx in range(1, MAX_PLAYERS + 1):
                nick = input(self.tr("ask_nick", n=idx)).strip()
                if not nick:
                    break
                if nick in seen:
                    continue
                seen.add(nick)
                while True:
                    t_in = input(self.tr("ask_target", nick=nick)).strip()
                    if not t_in or t_in.lower() in ("n", "no", "н", "нет", "-"):
                        target = None
                        break
                    try:
                        target = int(t_in)
                        break
                    except ValueError:
                        print(self.tr("err_int"))
                players.append((nick, target))

            if not players:
                print(self.tr("err_no_nick"))
                continue
            if all(t is None for _, t in players):
                print(self.tr("err_no_target"))
                continue

            self.config["players"] = [
                {"nick": n, "target": "" if t is None else str(t)} for n, t in players
            ]
            self._save_config()
            return players

    @staticmethod
    def parse_range(raw: str) -> tuple[float | None, float | None]:
        s = raw.strip().replace(",", ".")
        if not s:
            return None, None
        if s.startswith("-"):
            try:
                return None, float(s[1:].strip())
            except ValueError:
                return None, None
        if s.endswith("-"):
            try:
                return float(s[:-1].strip()), None
            except ValueError:
                return None, None
        if "-" in s:
            parts = s.split("-", 1)
            try:
                lo = float(parts[0].strip()) if parts[0].strip() else None
                hi = float(parts[1].strip()) if parts[1].strip() else None
                return lo, hi
            except ValueError:
                return None, None
        parts = s.split()
        try:
            if len(parts) >= 2:
                return float(parts[0]), float(parts[1])
            return float(parts[0]), None
        except ValueError:
            return None, None

    def ask_filters_and_sort(self, num_players: int, has_helpers: bool) -> dict:
        include_no_tgt = True
        if has_helpers:
            ans = input(self.tr("ask_inc_no_tgt")).strip().lower()
            include_no_tgt = ans not in ("n", "no", "н", "нет")

        print(self.tr("ask_sort_hdr"))
        lbl_idx = 1 if self.lang == "ru" else 2
        for i, (_, ru_l, en_l, _) in enumerate(SORT_MODES, 1):
            print(f"  {i:>2}. {ru_l if lbl_idx == 1 else en_l}")
        s_in = input(self.tr("ask_sort")).strip()
        try:
            s_idx = int(s_in) - 1 if s_in else 0
            if not (0 <= s_idx < len(SORT_MODES)):
                s_idx = 0
        except ValueError:
            s_idx = 0

        sort_key, _, _, preset = SORT_MODES[s_idx]
        if sort_key == "custom":
            def ask_f(prompt, default, lo, hi):
                raw = input(prompt).strip().replace(",", ".")
                if not raw:
                    return default
                try:
                    return max(lo, min(hi, float(raw)))
                except ValueError:
                    return default

            bias = ask_f(self.tr("ask_bias"), 1.0, -1.0, 2.0)
            w_time = ask_f(self.tr("ask_w_time"), 1.0, 0.0, 2.0)
            alpha = ask_f(self.tr("ask_alpha"), 60.0, 0.0, 100.0) / 100.0
        elif preset is not None:
            bias, w_time, alpha = preset
        else:
            bias, w_time, alpha = 1.0, 1.0, 0.6

        print(self.tr("cats_avail", c=", ".join(ALL_CATEGORIES)))
        exc_raw = input(self.tr("ask_cats")).strip()
        if exc_raw.lower() == "chill":
            excluded_cats = {"brutal", "insane", "fun"}
        else:
            excluded_cats = {c.strip().lower() for c in exc_raw.split(",") if c.strip()}

        if num_players >= 2:
            ans_solo = input(self.tr("ask_auto_solo")).strip().lower()
            if ans_solo not in ("n", "no", "н", "нет"):
                excluded_cats.add("solo")

        ans_zero = input(self.tr("ask_hide_zero")).strip().lower()
        hide_zero = ans_zero not in ("n", "no", "н", "нет")

        print(self.tr("mechs_avail", m=", ".join(ALL_MECHANICS)))
        req_raw = input(self.tr("ask_req_mechs")).strip()
        exc_m_raw = input(self.tr("ask_exc_mechs")).strip()
        req_mechs = {m.strip().lower() for m in req_raw.split(",") if m.strip()}
        exc_mechs = {m.strip().lower() for m in exc_m_raw.split(",") if m.strip()}

        print(self.tr("range_hint"))
        min_duo, max_duo = self.parse_range(input(self.tr("ask_duo")))
        min_time, max_time = self.parse_range(input(self.tr("ask_time")))
        min_skill, max_skill = self.parse_range(input(self.tr("ask_skill")))
        min_pts, max_pts = self.parse_range(input(self.tr("ask_pts")))

        ans_all = input(self.tr("ask_show_all")).strip().lower()
        show_all = ans_all in ("y", "yes", "д", "да")

        return {
            "include_no_tgt": include_no_tgt,
            "sort_key": sort_key,
            "bias": bias,
            "w_time": w_time,
            "alpha": alpha,
            "excluded_cats": excluded_cats,
            "hide_zero": hide_zero,
            "req_mechs": req_mechs,
            "exc_mechs": exc_mechs,
            "min_duo": min_duo,
            "max_duo": max_duo,
            "min_time_sec": min_time * 60.0 if min_time and min_time > 0 else None,
            "max_time_sec": max_time * 60.0 if max_time and max_time > 0 else None,
            "min_skill": min_skill,
            "max_skill": max_skill,
            "min_pts": min_pts,
            "max_pts": max_pts,
            "show_all": show_all,
        }

    def sort_candidates(self, candidates: list[dict], cfg: dict):
        key = cfg["sort_key"]
        bias = cfg["bias"]
        w_t = cfg["w_time"]
        alpha = cfg["alpha"]

        def eff_skill(m: dict) -> float:
            return (1.0 - alpha) * m["entry_skill_pts"] + alpha * m["median_skill_pts"]

        def combined_cost(m: dict) -> float:
            return max(0.0, bias) * (eff_skill(m) / 1000.0) + w_t * (m["median_time_sec"] / 1800.0)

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

    def build_and_print_route(self, fetched_players: list[tuple[str, int | None, int, set[str]]], cfg: dict):
        max_needed = 0
        combined_done = set()
        summary_lines = []

        for nick, target, pts, done in fetched_players:
            if target is not None:
                need = max(0, target - pts)
                if need > max_needed:
                    max_needed = need
                summary_lines.append(f" -> {nick}: {pts:,} pts -> {target:,} (+{need:,})")
                combined_done |= done
            else:
                summary_lines.append(f" -> {nick}: {pts:,} pts ({self.tr('help_tag')})")
                if cfg["include_no_tgt"]:
                    combined_done |= done

        print()
        for line in summary_lines:
            print(line)

        if max_needed == 0:
            print(self.tr("goals_done"))
            return [], ""

        candidates = []
        for m in self.all_maps:
            if m["map"] in combined_done:
                continue
            if cfg["hide_zero"] and m["points"] <= 0:
                continue
            if m["category"].lower() in cfg["excluded_cats"]:
                continue
            if cfg["min_duo"] is not None and m["duo_percent"] < cfg["min_duo"]:
                continue
            if cfg["max_duo"] is not None and m["duo_percent"] > cfg["max_duo"]:
                continue
            if cfg["min_time_sec"] is not None and m["median_time_sec"] < cfg["min_time_sec"]:
                continue
            if cfg["max_time_sec"] is not None and m["median_time_sec"] > cfg["max_time_sec"]:
                continue
            if cfg["min_skill"] is not None and m["median_skill_pts"] < cfg["min_skill"]:
                continue
            if cfg["max_skill"] is not None and m["median_skill_pts"] > cfg["max_skill"]:
                continue
            if cfg["min_pts"] is not None and m["points"] < cfg["min_pts"]:
                continue
            if cfg["max_pts"] is not None and m["points"] > cfg["max_pts"]:
                continue

            m_mechs = set(m.get("mechanics", []))
            if cfg["req_mechs"] and not cfg["req_mechs"].issubset(m_mechs):
                continue
            if cfg["exc_mechs"] and (cfg["exc_mechs"] & m_mechs):
                continue
            candidates.append(m)

        self.sort_candidates(candidates, cfg)

        selected = []
        gained = 0
        total_sec = 0.0
        target_reached = False
        route_count = 0

        for m in candidates:
            if not cfg["show_all"] and target_reached:
                break
            selected.append(m)
            if not target_reached:
                gained += m["points"]
                total_sec += m["median_time_sec"]
                route_count += 1
                if gained >= max_needed:
                    target_reached = True

        print()
        hdr = self.tr("col_hdr").format(
            num=self.tr("c_num"), map=self.tr("c_map"), cat=self.tr("c_cat"),
            st=self.tr("c_st"), pts=self.tr("c_pts"), ent=self.tr("c_ent"),
            med=self.tr("c_med"), tm=self.tr("c_tm"), duo=self.tr("c_duo"),
            rel=self.tr("c_rel"), mech=self.tr("c_mech"),
        )
        print(hdr)
        print("-" * max(len(hdr), 115))

        for idx, m in enumerate(selected, 1):
            mechs_str = ",".join(m.get("mechanics", []))[:22]
            mark = " " if idx <= route_count else "*"
            print(
                f"{idx:<2}{mark}| {m['map'][:24]:<24} | {m['category'][:10]:<10} | "
                f"{m['stars']}★ | +{m['points']:<4} | {m['entry_skill_pts']:<7} | "
                f"{m['median_skill_pts']:<7} | {self.format_duration(m['median_time_sec']):<7} | "
                f"{m['duo_percent']:<4}% | {m.get('released', '')[:10]:<10} | {mechs_str}"
            )

        print("-" * max(len(hdr), 115))
        if target_reached:
            summary_txt = self.tr(
                "summary_route", c=route_count, g=gained,
                t=self.format_duration(total_sec), s=len(selected)
            )
        else:
            summary_txt = self.tr("summary_partial", g=gained, need=max_needed, s=len(selected))
        print(summary_txt)
        return selected, summary_txt

    def export_txt(self, rows: list[dict], summary_txt: str):
        out_path = self.base_dir / "ddnet_route.txt"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(f"DDNet Route ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
            f.write(summary_txt + "\n")
            f.write("-" * 80 + "\n")
            for idx, m in enumerate(rows, 1):
                f.write(
                    f"{idx:>3}. {m['map']} [{m['category']}, {m['stars']}★] "
                    f"+{m['points']} pts | entry {m['entry_skill_pts']} / med {m['median_skill_pts']} | "
                    f"~{self.format_duration(m['median_time_sec'])} | duo {m['duo_percent']}%\n"
                )
        print(self.tr("exported", p=out_path))

    def run(self):
        print(self.tr("title"))
        self.choose_language()
        if not self.load_maps():
            input("\nEnter...")
            return

        while True:
            players_in = self.ask_players()
            fetched = []
            failed = False
            total = len(players_in)
            for i, (nick, target) in enumerate(players_in, 1):
                print(self.tr("fetching", i=i, t=total, nick=nick))
                try:
                    pts, done = self.fetch_player(nick)
                except Exception as e:
                    print(self.tr("fetch_err", nick=nick, err=e))
                    failed = True
                    break
                if pts is None:
                    print(self.tr("not_found", nick=nick))
                    failed = True
                    break
                fetched.append((nick, target, pts, done))

            if failed:
                continue

            has_helpers = any(t is None for _, t, _, _ in fetched)
            while True:
                cfg = self.ask_filters_and_sort(len(fetched), has_helpers)
                rows, summary_txt = self.build_and_print_route(fetched, cfg)

                while True:
                    act = input(self.tr("post_menu")).strip()
                    if act == "1":
                        break
                    elif act == "2":
                        if rows:
                            self.export_txt(rows, summary_txt)
                    elif act == "3":
                        break
                    elif act == "4":
                        self.load_maps(force=True)
                    elif act == "0" or act == "":
                        return
                if act == "3":
                    break


if __name__ == "__main__":
    try:
        DDNetCLI().run()
    except KeyboardInterrupt:
        print("\nBye!")
