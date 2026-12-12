import array
import glob
import json
import os
import sqlite3
import sys
import time

OUTPUT_JSON = "maps_rating.json"
OUTPUT_CHECKPOINTS_JSON = "maps_checkpoints.json"

SMURF_MAX_RAW_PTS = 500
SMURF_FAST_PERCENTILE = 0.10
CARRY_PRO_NORM_PTS = 5000
CARRY_NOOB_NORM_PTS = 300
CARRY_TEAM_WEIGHT = 0.2
MIN_CP_SAMPLES = 20

FLAG_LOW_PTS = 1 << 0
FLAG_CARRIED = 1 << 1

MECHANIC_COLUMNS = [
    ("WEAPON_RIFLE", "rifle"),
    ("WEAPON_GRENADE", "grenade"),
    ("WEAPON_SHOTGUN", "shotgun"),
    ("JETPACK_START", "jetpack"),
    ("WALLJUMP", "walljump"),
    ("DRAGGER", "dragger"),
    ("TELE_LASER", "tele_laser"),
    ("TELE_GUN", "tele_gun"),
    ("TELE_GRENADE", "tele_grenade"),
    ("DFREEZE", "dfreeze"),
    ("EHOOK_START", "ehook"),
    ("POWERUP_NINJA", "ninja"),
    ("SOLO_START", "solo_part"),
    ("OLDLASER", "oldlaser"),
    ("CRAZY_SHOTGUN", "crazy_shotgun"),
    ("TUNE", "tune"),
    ("PLASMAF", "plasma"),
    ("PLASMAE", "plasma"),
    ("PLASMAU", "plasma"),
]


def find_sqlite_db() -> str:
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        return sys.argv[1]
    candidates = sorted(
        glob.glob("*.sqlite") + glob.glob("*.sqlite3") + glob.glob("*.db")
    )
    if not candidates:
        raise FileNotFoundError("В текущей папке не найден .sqlite/.db файл!")
    return candidates[0]


def fast_median(sorted_vals) -> float:
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return float(sorted_vals[mid])
    return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0


def percentile_sorted(sorted_vals, p: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    return round(float(sorted_vals[int((n - 1) * p)]), 1)


def finalize_map_checkpoints(cp_arrs, rem_arrs) -> dict | None:
    cps_out = {}
    max_cp = 0
    for cp_num in range(1, 26):
        c_arr = cp_arrs[cp_num]
        n = len(c_arr)
        if n < MIN_CP_SAMPLES:
            continue
        sc = sorted(c_arr)
        sr = sorted(rem_arrs[cp_num])
        cps_out[str(cp_num)] = {
            "n": n,
            "cp": [
                percentile_sorted(sc, 0.25),
                percentile_sorted(sc, 0.50),
                percentile_sorted(sc, 0.75),
            ],
            "rem": [
                percentile_sorted(sr, 0.25),
                percentile_sorted(sr, 0.50),
                percentile_sorted(sr, 0.75),
            ],
        }
        max_cp = cp_num
    if not cps_out:
        return None
    return {"max_cp": max_cp, "cps": cps_out}


def main():
    start_total = time.time()
    db_path = find_sqlite_db()
    print(f"[Init] Используем базу данных: {db_path}")

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA cache_size = -128000;")
    conn.execute("PRAGMA temp_store = FILE;")
    conn.execute("PRAGMA query_only = ON;")

    # ------------------------------------------------------------------
    # [1/6] Загрузка карт, авторов (Mapper), дат релиза и механик
    # ------------------------------------------------------------------
    print("[1/6] Загружаем карты, мапперов и механики из mapinfo...")
    cur = conn.cursor()
    cur.execute("SELECT Map, Server, Points, Stars, Mapper, Timestamp FROM maps")

    maps_meta = {}
    map_to_id = {}
    release_events = []
    current_max_points = 0

    for idx, (m_name, server, points, stars, mapper, ts_val) in enumerate(cur.fetchall()):
        pts = max(0, int(points or 0))
        ts_str = str(ts_val) if ts_val else "0000-00-00 00:00:00"
        map_to_id[m_name] = idx
        current_max_points += pts
        release_events.append((ts_str, pts))

        maps_meta[idx] = {
            "name": m_name,
            "server": server,
            "points": pts,
            "stars": int(stars or 0),
            "mapper": str(mapper or "").strip(),
            "released": ts_str[:10] if ts_str != "0000-00-00 00:00:00" else "",
            "mechanics": [],
            "times": array.array("f"),
            "skills": array.array("I"),
            "flags": array.array("B"),
            "total_finishes": 0,
            "team_finishes": 0.0,
            "duo_finishes": 0.0,
            "trio_finishes": 0.0,
            "squad_finishes": 0.0,
            "team_members_raw": 0,
        }

    release_events.sort(key=lambda x: x[0])
    num_releases = len(release_events)
    min_pool_floor = max(2500, int(current_max_points * 0.12))
    print(f" -> Карт загружено: {len(maps_meta):,} | Всего поинтов: {current_max_points:,}")

    cols_sql = ", ".join(col for col, _ in MECHANIC_COLUMNS)
    try:
        cur.execute(f"SELECT Map, {cols_sql} FROM mapinfo")
        loaded_info = 0
        for row in cur.fetchall():
            m_id = map_to_id.get(row[0])
            if m_id is None:
                continue
            tags = set()
            for col_idx, (_, tag) in enumerate(MECHANIC_COLUMNS, start=1):
                if (row[col_idx] or 0) > 0:
                    tags.add(tag)
            maps_meta[m_id]["mechanics"] = sorted(tags)
            loaded_info += 1
        print(f" -> Механики загружены для {loaded_info:,} карт")
    except sqlite3.OperationalError as e:
        print(f" -> Предупреждение mapinfo: {e}")

    cur.close()

    # ------------------------------------------------------------------
    # [2/6] Сортировка первых финишей (race + COUNT(*)) и команд (teamrace)
    # ------------------------------------------------------------------
    print("[2/6] Сортируем первые финиши (race) и командные финиши (teamrace)...")
    t0 = time.time()

    cur_race = conn.cursor()
    cur_race.execute("""
        SELECT Name, Map, MIN(Timestamp) AS first_ts, Time, COUNT(*) AS runs
        FROM race
        GROUP BY Name, Map
        ORDER BY first_ts ASC
    """)

    cur_team = conn.cursor()
    cur_team.execute("""
        SELECT Map, MIN(Timestamp) AS ts, GROUP_CONCAT(Name, char(31))
        FROM teamrace
        GROUP BY Map, ID
        ORDER BY ts ASC
    """)

    # ------------------------------------------------------------------
    # [3/6] Хронологический merge-проход
    # ------------------------------------------------------------------
    print("[3/6] Считаем исторический скилл, инфляцию и размеры команд...")

    player_to_id = {}
    player_points = array.array("I")
    next_player_id = 0
    carried_set = set()

    pool_idx = 0
    avail_points = 0

    def advance_pool(ts_str: str):
        nonlocal pool_idx, avail_points
        while pool_idx < num_releases and release_events[pool_idx][0] <= ts_str:
            avail_points += release_events[pool_idx][1]
            pool_idx += 1

    def get_or_create_player(name: str) -> int:
        nonlocal next_player_id
        p_id = player_to_id.get(name)
        if p_id is None:
            p_id = next_player_id
            player_to_id[name] = p_id
            player_points.append(0)
            next_player_id += 1
        return p_id

    def normalize_skill(raw_pts: int) -> int:
        if raw_pts <= 0 or current_max_points <= 0:
            return 0
        eff_pool = max(avail_points, raw_pts, min_pool_floor)
        return int(round(raw_pts * (current_max_points / eff_pool)))

    BATCH_SIZE = 150_000
    race_buf = cur_race.fetchmany(BATCH_SIZE)
    race_idx = 0
    team_buf = cur_team.fetchmany(BATCH_SIZE)
    team_idx = 0

    processed_race = 0
    processed_teams = 0
    carry_teams_detected = 0

    while race_idx < len(race_buf) or team_idx < len(team_buf):
        take_team = False
        if team_idx < len(team_buf):
            if race_idx >= len(race_buf):
                take_team = True
            else:
                t_ts = str(team_buf[team_idx][1] or "0000-00-00 00:00:00")
                r_ts = str(race_buf[race_idx][2] or "0000-00-00 00:00:00")
                if t_ts <= r_ts:
                    take_team = True

        if take_team:
            m_name, ts_val, names_concat = team_buf[team_idx]
            team_idx += 1
            if team_idx >= len(team_buf):
                team_buf = cur_team.fetchmany(BATCH_SIZE)
                team_idx = 0

            processed_teams += 1
            m_id = map_to_id.get(m_name)
            if m_id is None or not names_concat:
                continue

            ts_str = str(ts_val) if ts_val else "0000-00-00 00:00:00"
            advance_pool(ts_str)

            names = names_concat.split("\x1f")
            team_size = len(names)

            team_pids = []
            team_norm_skills = []
            max_skill = 0
            has_low_skill = False

            for n in names:
                pid = get_or_create_player(n)
                ns = normalize_skill(player_points[pid])
                team_pids.append(pid)
                team_norm_skills.append(ns)
                if ns > max_skill:
                    max_skill = ns
                if ns < CARRY_NOOB_NORM_PTS:
                    has_low_skill = True

            is_carry = (team_size >= 2) and (max_skill >= CARRY_PRO_NORM_PTS) and has_low_skill
            weight = CARRY_TEAM_WEIGHT if is_carry else 1.0

            if is_carry:
                carry_teams_detected += 1
                for pid, ns in zip(team_pids, team_norm_skills):
                    if ns < CARRY_NOOB_NORM_PTS:
                        carried_set.add((m_id << 28) | pid)

            meta = maps_meta[m_id]
            meta["team_members_raw"] += team_size
            meta["team_finishes"] += weight
            if team_size == 2:
                meta["duo_finishes"] += weight
            elif team_size == 3:
                meta["trio_finishes"] += weight
            elif team_size >= 4:
                meta["squad_finishes"] += weight

        else:
            name, m_name, ts_val, finish_time, runs_count = race_buf[race_idx]
            race_idx += 1
            if race_idx >= len(race_buf):
                race_buf = cur_race.fetchmany(BATCH_SIZE)
                race_idx = 0

            processed_race += 1
            if processed_race % 1_000_000 == 0:
                print(
                    f" -> Финишей: {processed_race:,} | Команд: {processed_teams:,} | "
                    f"Игроков: {next_player_id:,} | {time.time() - t0:.1f} сек"
                )

            m_id = map_to_id.get(m_name)
            if m_id is None:
                continue

            ts_str = str(ts_val) if ts_val else "0000-00-00 00:00:00"
            advance_pool(ts_str)

            p_id = get_or_create_player(name)
            raw_skill = player_points[p_id]
            norm_skill = normalize_skill(raw_skill)

            flag = 0
            if raw_skill < SMURF_MAX_RAW_PTS:
                flag |= FLAG_LOW_PTS

            carry_key = (m_id << 28) | p_id
            if carry_key in carried_set:
                carried_set.discard(carry_key)
                flag |= FLAG_CARRIED

            meta = maps_meta[m_id]
            meta["total_finishes"] += int(runs_count or 1)
            meta["times"].append(float(finish_time or 0.0))
            meta["skills"].append(norm_skill)
            meta["flags"].append(flag)

            player_points[p_id] = raw_skill + meta["points"]

    cur_race.close()
    cur_team.close()

    print(
        f" -> Поток завершён: {processed_race:,} уник. финишей, {processed_teams:,} команд "
        f"(выявлено паровозиков: {carry_teams_detected:,}) за {time.time() - t0:.1f} сек"
    )

    del player_to_id
    del player_points
    del carried_set
    del map_to_id

    # ------------------------------------------------------------------
    # [4/6] Фильтрация твинков и сохранение maps_rating.json
    # ------------------------------------------------------------------
    print("[4/6] Считаем метрики и сохраняем maps_rating.json...")
    result = []
    total_smurfs_filtered = 0
    total_carries_filtered = 0

    for m_id in list(maps_meta.keys()):
        data = maps_meta.pop(m_id)
        times = data["times"]
        skills = data["skills"]
        flags = data["flags"]

        finishes_count = len(times)
        if finishes_count < 10:
            continue

        sorted_times = sorted(times)
        median_time = round(fast_median(sorted_times), 1)
        time_p25 = percentile_sorted(sorted_times, 0.25)
        time_p75 = percentile_sorted(sorted_times, 0.75)
        time_p10 = sorted_times[int(finishes_count * SMURF_FAST_PERCENTILE)]
        del sorted_times

        sorted_raw_skills = sorted(skills)
        raw_median = fast_median(sorted_raw_skills)
        del sorted_raw_skills
        outlier_floor = max(0, int(raw_median * 0.25) - 250)

        clean_skills = array.array("I")
        for i in range(finishes_count):
            f = flags[i]
            if f & FLAG_CARRIED:
                total_carries_filtered += 1
                continue
            if (f & FLAG_LOW_PTS) and times[i] <= time_p10:
                total_smurfs_filtered += 1
                continue
            if skills[i] < outlier_floor:
                total_smurfs_filtered += 1
                continue
            clean_skills.append(skills[i])

        del times, flags

        sorted_skills = sorted(clean_skills) if len(clean_skills) >= 5 else sorted(skills)
        del clean_skills, skills

        n_clean = len(sorted_skills)
        entry_skill = int(sorted_skills[int(n_clean * 0.15)])
        median_skill = int(round(fast_median(sorted_skills)))
        del sorted_skills

        team_fin = data["team_finishes"]
        if team_fin > 0:
            duo_ratio = round(data["duo_finishes"] / team_fin * 100.0, 1)
            trio_ratio = round(data["trio_finishes"] / team_fin * 100.0, 1)
            squad_ratio = round(data["squad_finishes"] / team_fin * 100.0, 1)
        else:
            duo_ratio = trio_ratio = squad_ratio = 0.0

        tot_fin = max(finishes_count, data["total_finishes"])
        replay_ratio = round(tot_fin / finishes_count, 2)
        team_share = round(min(100.0, data["team_members_raw"] / tot_fin * 100.0), 1)

        result.append({
            "map": data["name"],
            "category": data["server"],
            "stars": data["stars"],
            "points": data["points"],
            "mapper": data["mapper"],
            "unique_finishers": finishes_count,
            "total_finishes": tot_fin,
            "replay_ratio": replay_ratio,
            "median_time_sec": median_time,
            "time_range": [time_p25, time_p75],
            "entry_skill_pts": entry_skill,
            "median_skill_pts": median_skill,
            "duo_percent": duo_ratio,
            "team_sizes": [duo_ratio, trio_ratio, squad_ratio],
            "team_share": team_share,
            "mechanics": data["mechanics"],
            "released": data["released"],
        })

    result.sort(key=lambda x: (x["entry_skill_pts"], x["median_skill_pts"]))

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(
        f" -> {OUTPUT_JSON} сохранён ({len(result)} карт). "
        f"Твинков: {total_smurfs_filtered:,} | Паровозиков: {total_carries_filtered:,}"
    )

    # ------------------------------------------------------------------
    # [5/6] Статистика чекпоинтов (cp1..cp25)
    # ------------------------------------------------------------------
    print("[5/6] Считаем статистику чекпоинтов (cp1..cp25)...")
    t_cp = time.time()
    valid_map_names = {x["map"] for x in result}
    del result

    cp_cols = ", ".join(f"cp{i}" for i in range(1, 26))
    cur_cp = conn.cursor()
    cur_cp.execute(f"""
        SELECT Map, MIN(Timestamp), Time, {cp_cols}
        FROM race
        GROUP BY Map, Name
        ORDER BY Map ASC
    """)

    checkpoints_result = {}
    current_map = None
    cp_arrs = None
    rem_arrs = None
    cp_processed = 0

    while True:
        rows = cur_cp.fetchmany(100_000)
        if not rows:
            break
        for row in rows:
            cp_processed += 1
            if cp_processed % 1_000_000 == 0:
                print(f" -> Чекпоинты: {cp_processed:,} уник. финишей ({time.time() - t_cp:.1f} сек)")

            m_name = row[0]
            if m_name not in valid_map_names:
                continue

            if m_name != current_map:
                if current_map is not None and cp_arrs is not None:
                    entry = finalize_map_checkpoints(cp_arrs, rem_arrs)
                    if entry is not None:
                        checkpoints_result[current_map] = entry
                current_map = m_name
                cp_arrs = [array.array("f") for _ in range(26)]
                rem_arrs = [array.array("f") for _ in range(26)]

            f_time = row[2]
            if f_time is None or f_time <= 0.0:
                continue
            f_time = float(f_time)

            for cp_num, cp_val in enumerate(row[3:], start=1):
                if cp_val and 0.0 < cp_val < f_time:
                    cp_arrs[cp_num].append(cp_val)
                    rem_arrs[cp_num].append(f_time - cp_val)

    if current_map is not None and cp_arrs is not None:
        entry = finalize_map_checkpoints(cp_arrs, rem_arrs)
        if entry is not None:
            checkpoints_result[current_map] = entry

    cur_cp.close()
    conn.close()

    # ------------------------------------------------------------------
    # [6/6] Сохранение maps_checkpoints.json
    # ------------------------------------------------------------------
    print(f"[6/6] Сохраняем {OUTPUT_CHECKPOINTS_JSON} ({len(checkpoints_result)} карт)...")
    with open(OUTPUT_CHECKPOINTS_JSON, "w", encoding="utf-8") as f:
        json.dump(checkpoints_result, f, ensure_ascii=False, separators=(",", ":"))

    print(f"\nГОТОВО! Общее время: {time.time() - start_total:.1f} сек.")


if __name__ == "__main__":
    main()
