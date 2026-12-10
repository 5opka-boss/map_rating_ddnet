import json
import sys
import urllib.error
import urllib.parse
import urllib.request

RATING_FILE = "maps_rating.json"

ALL_CATEGORIES = (
    "Novice, Moderate, Brutal, Insane, Dummy, DDmaX.Easy, "
    "DDmaX.Next, DDmaX.Pro, DDmaX.Nut, Oldschool, Solo, Race, Event"
)
ALL_MECHANICS = (
    "rifle, grenade, shotgun, jetpack, walljump, dragger, dfreeze, "
    "ehook, tele_laser, tele_gun, tele_grenade, ninja, plasma, solo_part, oldlaser"
)


def fetch_player_data(nick: str):
    encoded_nick = urllib.parse.quote(nick, safe="")
    url = f"https://ddnet.org/players/?json2={encoded_nick}"
    req = urllib.request.Request(url, headers={"User-Agent": "DDNetPlanner/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, set()
        raise RuntimeError(f"HTTP ошибка {e.code}") from e

    if not data or "points" not in data:
        return None, set()

    pts = int(data.get("points", {}).get("points", 0))
    done = set()
    for cat_data in data.get("types", {}).values():
        for m_name, m_info in cat_data.get("maps", {}).items():
            if m_info.get("finishes", 0) > 0:
                done.add(m_name)
    return pts, done


def format_time_short(sec: float) -> str:
    mins = int(round(sec / 60))
    if mins >= 60:
        return f"{mins // 60}ч {mins % 60:02d}м"
    return f"{mins} мин"


def main():
    print("=== Подборщик карт DDNet по реальной сложности (1 или 2 игрока) ===")
    nick1 = input("Введи свой ник в DDNet: ").strip()
    if not nick1:
        print("Ник не введён! Выход...")
        return

    nick2 = input("Введи ник друга (или нажми Enter, если ищешь только для себя): ").strip()

    target1 = None
    target2 = None

    if not nick2:
        while True:
            try:
                target1 = int(input(f"{nick1} сколько поинтов цель? (например, 10000): ").strip())
                break
            except ValueError:
                print("Ошибка: введи целое число!")
    else:
        while True:
            try:
                common_target = int(input("Какая основная цифра поинтов для цели? (например, 10000): ").strip())
                break
            except ValueError:
                print("Ошибка: введи целое число!")

        both_ans = input(f"Обоим {common_target}? (y/n): ").strip().lower()
        if both_ans in ("y", "yes", "д", "да"):
            target1 = common_target
            target2 = common_target
        else:
            while True:
                t1_in = input(f"{nick1} сколько поинтов цель? (число или n, если цель не ему): ").strip().lower()
                if t1_in in ("n", "no", "н", "нет", ""):
                    target1 = None
                    break
                try:
                    target1 = int(t1_in)
                    break
                except ValueError:
                    print("Ошибка: введи целое число или n!")

            while True:
                t2_in = input(f"{nick2} сколько поинтов цель? (число или n, если цель не ему): ").strip().lower()
                if t2_in in ("n", "no", "н", "нет", ""):
                    target2 = None
                    break
                try:
                    target2 = int(t2_in)
                    break
                except ValueError:
                    print("Ошибка: введи целое число или n!")

        if target1 is None and target2 is None:
            print("Не задана цель ни одному игроку! Выход...")
            return

    print("\nКак сортировать карты?")
    print("1 — От самых лёгких (по медиане скилла)")
    print("2 — Максимальный профит (больше поинтов за меньший пот)")
    print("3 — От самых лёгких (по порогу входа entry_skill_pts)")
    sort_mode = input("Выбери режим (1, 2 или 3, по умолчанию 2): ").strip()
    if sort_mode not in ("1", "2", "3"):
        sort_mode = "2"

    print(f"\nДоступные категории: {ALL_CATEGORIES}")
    exclude_input = input("Какие категории ИСКЛЮЧИТЬ? Через запятую (или Enter): ").strip()
    excluded_categories = {c.strip().lower() for c in exclude_input.split(",") if c.strip()}

    if nick2:
        excluded_categories.add("solo")

    print(f"\nДоступные механики: {ALL_MECHANICS}")
    exclude_mech_in = input("Какие механики ИСКЛЮЧИТЬ? Через запятую (или Enter): ").strip()
    excluded_mechs = {m.strip().lower() for m in exclude_mech_in.split(",") if m.strip()}

    duo_input = input("\nМинимальный % прохождений вдвоём/с дамми (Enter чтобы пропустить): ").strip()
    try:
        min_duo_percent = float(duo_input) if duo_input else 0.0
    except ValueError:
        min_duo_percent = 0.0

    print(f"\n[1/2] Загружаем профиль '{nick1}'...")
    try:
        pts1, done1 = fetch_player_data(nick1)
    except Exception as e:
        print(f"Ошибка загрузки: {e}")
        return

    if pts1 is None:
        print(f"Игрок '{nick1}' не найден!")
        return
    print(f" -> {nick1}: {pts1} pts | Пройдено карт: {len(done1)}")

    pts2, done2 = 0, set()
    if nick2:
        print(f"Загружаем профиль друга '{nick2}'...")
        try:
            pts2, done2 = fetch_player_data(nick2)
        except Exception as e:
            print(f"Ошибка загрузки друга: {e}")
            return
        if pts2 is None:
            print(f"Игрок '{nick2}' не найден!")
            return
        print(f" -> {nick2}: {pts2} pts | Пройдено карт: {len(done2)}")

    needed1 = max(0, target1 - pts1) if target1 is not None else 0
    needed2 = max(0, target2 - pts2) if (nick2 and target2 is not None) else 0
    max_needed = max(needed1, needed2)

    if max_needed == 0:
        print("\nВсе заданные цели по поинтам уже выполнены!")
        return

    print("\nСколько нужно добрать:")
    if target1 is not None:
        print(f" -> {nick1}: +{needed1} pts (до {target1})")
    if nick2 and target2 is not None:
        print(f" -> {nick2}: +{needed2} pts (до {target2})")
    print()

    print("[2/2] Подбираем непройденные карты из рейтинга...")
    try:
        with open(RATING_FILE, "r", encoding="utf-8") as f:
            all_maps = json.load(f)
    except FileNotFoundError:
        print(f"Файл {RATING_FILE} не найден!")
        return

    combined_done = done1 | done2
    candidates = []
    for m in all_maps:
        if m["map"] in combined_done or m["points"] <= 0:
            continue
        if m["category"].lower() in excluded_categories:
            continue
        if m["duo_percent"] < min_duo_percent:
            continue
        if excluded_mechs and (excluded_mechs & set(m.get("mechanics", []))):
            continue
        candidates.append(m)

    if sort_mode == "1":
        candidates.sort(key=lambda x: (x["median_skill_pts"], -x["points"]))
    elif sort_mode == "3":
        candidates.sort(key=lambda x: (x["entry_skill_pts"], x["median_skill_pts"], -x["points"]))
    else:
        candidates.sort(key=lambda x: x["points"] / (x["median_skill_pts"] + 100), reverse=True)

    gained = 0
    total_sec = 0.0
    header = f"{'№':<3} | {'Карта':<25} | {'Категория':<11} | {'Очки':<5} | {'Порог':<7} | {'Медиана':<8} | {'Время':<10} | {'Дуо %'}"
    print(header)
    print("-" * len(header))

    for idx, m in enumerate(candidates, 1):
        t_str = format_time_short(m["median_time_sec"])
        print(
            f"{idx:<3} | {m['map'][:25]:<25} | {m['category'][:11]:<11} | +{m['points']:<4} | "
            f"{m['entry_skill_pts']:<7} | {m['median_skill_pts']:<8} | {t_str:<10} | {m['duo_percent']}%"
        )
        gained += m["points"]
        total_sec += m["median_time_sec"]
        if gained >= max_needed:
            print("-" * len(header))
            if nick2:
                print(f"Итого: {idx} общих карт (+{gained} pts каждому, суммарно ~{format_time_short(total_sec)}).")
                print(f"Будет у {nick1}: {pts1 + gained} pts | Будет у {nick2}: {pts2 + gained} pts!")
            else:
                print(f"Итого: {idx} карт (+{gained} pts, суммарно ~{format_time_short(total_sec)}) -> будет {pts1 + gained} pts!")
            break
    else:
        print("-" * len(header))
        print(f"Подходящие карты закончились. Максимум можно добрать +{gained} pts.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nПрервано пользователем.")
        sys.exit(0)
    input("\nНажми Enter для выхода...")
