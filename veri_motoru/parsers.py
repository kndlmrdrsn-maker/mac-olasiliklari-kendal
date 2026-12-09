"""Kaynak biçimlerini doğrular ve ortak kayıt tiplerine dönüştürür."""
import csv
import io
import json
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, time, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sources import GERMAN_ALIASES


def slug(name):
    text = unicodedata.normalize("NFKD", name.casefold().replace("ı", "i"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[\W_]+", " ", text, flags=re.UNICODE).strip()


def identity(*parts):
    return sha256("\x1f".join(str(x) for x in parts).encode()).hexdigest()[:24]


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: metin eksik")
    return value.strip()


def integer(value, label, hi=200):
    if type(value) is not int or not 0 <= value <= hi:
        raise ValueError(f"{label}: geçersiz sayı {value!r}")
    return value


def score(value):
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("Skor biçimi geçersiz")
    return [integer(x, "skor", hi=99) for x in value]


def aware_time(value):
    if not value:
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if dt.utcoffset() is not None else None


def kickoff(day, hour, zone):
    if not hour:
        return None
    dt = datetime.combine(date.fromisoformat(day), time.fromisoformat(hour))
    if not zone:
        return None
    try:
        tz = ZoneInfo(zone)
    except ZoneInfoNotFoundError:
        # Windows'ta IANA veritabanı yoksa yalnızca kaynak saati saklanır.
        return None
    first, second = dt.replace(tzinfo=tz, fold=0), dt.replace(tzinfo=tz, fold=1)
    if first.utcoffset() != second.utcoffset():
        return None
    return aware_time(first.isoformat())


def team(name, context, provider_id=None, wikidata=None):
    name = text(name, "takım")
    code = slug(name)
    if not code:
        raise ValueError("Takım anahtarı boş")
    if context in ("de1", "de2", "dfb"):
        code = GERMAN_ALIASES.get(code, code)
    if context.startswith("intl") or context == "euro":
        code = {"turkiye": "turkey", "türkiye": "turkey", "czechia": "czech republic"}.get(code, code)
        context = "national-women" if context == "intl-women" else "national-men"
    elif context in ("de1", "de2", "dfb"):
        context = "de"
    elif context.startswith("tr"):
        context = "tr"
    return {"id": identity(context, code), "name": name, "key": code,
            "provider_id": str(provider_id) if provider_id is not None else None, "wikidata": wikidata}


def match(feed, day, home, away, *, stage=None, hour=None, utc=None, ht=None, ft90=None, final=None,
          status=None, native=None, tournament=None, info=None):
    day = date.fromisoformat(day).isoformat()
    if hour:
        hour = time.fromisoformat(hour).isoformat(timespec="minutes")
    if isinstance(home, str):
        home = team(home, feed.league)
    if isinstance(away, str):
        away = team(away, feed.league)
    if home["id"] == away["id"]:
        raise ValueError("Ev ve deplasman takım kimliği aynı")
    ht, ft90, final = map(score, (ht, ft90, final))
    final = final or ft90
    if ht is not None and final is None and status not in ("unconfirmed", "live_reported"):
        raise ValueError("Maç durumu ile devre skoru çelişiyor")
    if ht is not None and (ft90 or final) is not None and any(a > b for a, b in zip(ht, ft90 or final)):
        raise ValueError("Devre skoru maç sonu skorunu aşıyor")
    if ft90 is not None and final is not None and any(a > b for a, b in zip(ft90, final)):
        raise ValueError("90 dakika skoru nihai skoru aşıyor")
    if native is None:
        # Güncellenebilen fikstürlerde tarih değişse de aynı maç kimliğini koru.
        native = identity(feed.league, feed.season, tournament or "", home["key"], away["key"],
                          stage or (day if feed.season == "all" else ""))
    return {
        "id": feed.provider + ":" + str(native), "kind": "match", "league": feed.league,
        "season": feed.season, "tournament": tournament, "round": stage, "date": day,
        "time": hour, "kickoff_utc": utc or kickoff(day, hour, feed.zone),
        "status": status or ("finished" if final is not None else "scheduled"),
        "home": home, "away": away, "score_1h": ht, "score_90": ft90, "score_final": final,
        "score_2h": [f - h for f, h in zip(ft90, ht)] if ht is not None and ft90 is not None else None,
        "goals": None, "source_published_at": None, "details": info or {},
    }


def football_json(body, feed):
    data = json.loads(body)
    text(data["name"], "lig adı")
    rows = []
    for row in data["matches"]:
        results = row.get("score") or {}
        if isinstance(results, list):
            # Kaynak 0-0 gibi bazı sonuçları düz [ev, deplasman] dizisiyle yayımlar.
            results = {"ft": score(results)}
        elif not isinstance(results, dict):
            raise ValueError("OpenFootball skor şeması değişmiş")
        final = results.get("et") or results.get("ft")
        rows.append(match(feed, row["date"], row["team1"], row["team2"], stage=row.get("round"),
                          hour=row.get("time"), ht=results.get("ht"), ft90=results.get("ft"), final=final,
                          status=row.get("status") if row.get("status") in ("postponed", "cancelled") else None,
                          info={"penalties": results["p"]} if "p" in results else None))
    return rows


MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()
HEADER = re.compile(r"^\[?(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\.?\s+([A-Za-z]{3})\s+(\d{1,2})(?:\s+(\d{4}))?\]?$")
SCORE = r"(\d+)-(\d+)(?:\s+\((\d+)-(\d+)\))?"
OLD = re.compile(r"^(.+?)\s+v\s+(.+?)\s+" + SCORE + r"(.*)$")
NEW = re.compile(r"^(.+?)\s+" + SCORE + r"\s+(.+)$")
FIXTURE = re.compile(r"^(.+?)\s+v\s+(.+)$")
TIME = re.compile(r"^(\d{1,2})[:.](\d{2})\s+(.*)$")
GOAL_MINUTE = re.compile(r"\b(\d{1,3})(?:\s*\+\s*(\d{1,2}))?[’']")


def fixture_day(parts, season):
    weekday, month, day, year = parts
    month = MONTHS[month]
    first = int(season[:4])
    years = [int(year)] if year else [first, first + 1]
    for candidate in years:
        try:
            d = date(candidate, month, int(day))
            if DAYS[d.weekday()] == weekday:
                return d.isoformat()
        except ValueError:
            continue
    raise ValueError("Fikstür tarihi ve hafta günü çelişiyor")


def parse_goal_block(block, match_row):
    ft = match_row["score_90"]
    if ft is None:
        return None
    parts = block.strip().strip("()").split(";", 1)
    if len(parts) == 1:
        if ft[0] == 0:
            parts = ["", parts[0]]
        elif ft[1] == 0:
            parts += [""]
        else:
            return None
    goals = [{"side": side, "minute": int(base), "added": int(added) if added else None}
             for side, part in zip(("H", "A"), parts) for base, added in GOAL_MINUTE.findall(part)]
    counts = Counter(g["side"] for g in goals)
    if [counts["H"], counts["A"]] != ft or any(g["minute"] > 130 for g in goals):
        return None
    first = Counter(g["side"] for g in goals if g["minute"] <= 45)
    if match_row["score_1h"] is not None and [first["H"], first["A"]] != match_row["score_1h"]:
        return None
    return sorted(goals, key=lambda g: (g["minute"], g["added"] or 0))


def football_txt(body, feed):
    lines = body.decode("utf-8-sig").splitlines()
    if not any(x.startswith("=") for x in lines[:8]):
        raise ValueError("Football.TXT başlığı yok")
    rows = []
    day = stage = None
    goal_block = []
    for raw in lines:
        line = raw.strip().replace("’", "'")
        if not line or line.startswith(("#", "=")):
            continue
        if goal_block or line.startswith("("):
            goal_block.append(line)
            if sum(x.count("(") - x.count(")") for x in goal_block) <= 0:
                if rows:
                    rows[-1]["goals"] = parse_goal_block(" ".join(goal_block), rows[-1])
                goal_block = []
            continue
        if line.startswith("▪"):
            stage = line[1:].strip()
            continue
        if header := HEADER.fullmatch(line):
            day = fixture_day(header.groups(), feed.season)
            continue
        hour = None
        if t := TIME.fullmatch(line):
            hour = f"{int(t[1]):02d}:{t[2]}"
            line = t[3]
        note = None
        if flag := re.search(r"\s+\[([^\]]+)\]\s*$", line):
            note = flag[1]
            line = line[:flag.start()].rstrip()
        ht = normal = final = status = None
        if old := OLD.fullmatch(line):
            home, away, h, a, x, y, trailing = old.groups()
            normal = final = [int(h), int(a)]
            ht = [int(x), int(y)] if x is not None else None
            if trailing.strip():
                note = " ".join(filter(None, (note, trailing.strip())))
                normal = None  # Ek skor notasyonunun anlamı doğrulanmadan 90 dk skoru çıkarılmaz.
                if re.search(r"\bpen", trailing, re.I):
                    # "4-3 pen." tek başına seri sonucuyla oynanan skorun hangisi olduğunu açıklamaz.
                    final = None
                    status = "finished_score_ambiguous"
        elif fix := FIXTURE.fullmatch(line):
            home, away = fix.groups()
        elif new := NEW.fullmatch(line):
            home, h, a, x, y, away = new.groups()
            normal = final = [int(h), int(a)]
            ht = [int(x), int(y)] if x is not None else None
        else:
            continue
        if not day:
            raise ValueError("Maç satırında tarih bağlamı yok")
        if note and re.search(r"award|cancel|annul|forfeit|walkover", note, re.I):
            status = "awarded"
        # Sezon arşivinde grup/hafta etiketi olmayan satırlarda aynı eşleşme farklı tarihlerde olabilir.
        native = None if stage else identity(feed.key, day, slug(home), slug(away))
        if ht is not None and final is not None and any(x > y for x, y in zip(ht, final)):
            rows.append({"id": feed.provider + ":quarantine:" + identity(feed.key, day, home, away, stage),
                         "kind": "quarantine", "league": feed.league, "date": day, "round": stage,
                         "reason": "halftime_exceeds_final", "raw_line": raw, "source_published_at": None})
            continue
        row = match(feed, day, home, away, stage=stage, hour=hour, ht=ht, ft90=normal,
                    final=final, status=status, native=native, info={"source_note": note} if note else None)
        rows.append(row)
    if goal_block:
        raise ValueError("Kapanmamış gol bloğu")
    return rows


def openliga(body, feed):
    data = json.loads(body)
    result = []
    for item in data:
        if item["leagueShortcut"] != feed.scope or str(item["leagueSeason"]) != feed.season[:4]:
            raise ValueError("OpenLigaDB beklenmeyen lig veya sezon")
        local = datetime.fromisoformat(item["matchDateTime"])
        teams = [team(x["teamName"], feed.league, x["teamId"], x.get("wikidataId"))
                 for x in (item["team1"], item["team2"])]
        scores = {r["resultTypeKind"]: score([r["pointsTeam1"], r["pointsTeam2"]])
                  for r in item["matchResults"] if r.get("resultTypeKind")}
        regulation = scores.get("After90Minutes")
        final = scores.get("AfterExtraTime") or regulation
        finished = item["matchIsFinished"]
        if type(finished) is not bool:
            raise ValueError("OpenLigaDB maç durumu geçersiz")
        goals = [{"side": "H" if g.get("scoringTeamId") == item["team1"]["teamId"] else
                  "A" if g.get("scoringTeamId") == item["team2"]["teamId"] else None,
                  "minute": integer(g["matchMinute"], "gol dakikası"), "added": None,
                  "player": g.get("goalGetterName"), "is_added_time_reported": g.get("isOvertime"),
                  "penalty": g.get("isPenalty"), "own_goal": g.get("isOwnGoal")}
                 for g in item["goals"] if g.get("matchMinute") is not None]
        info = {"last_update_raw": item.get("lastUpdateDateTime"),
                "stadium": item.get("location"), "round_number": item["group"].get("groupOrderID"),
                "reported_scores": scores}
        if not finished and (item["goals"] or scores):
            status = "live_reported"
        else:
            status = ("finished" if final is not None else "finished_score_ambiguous") if finished else "scheduled"
        row = match(feed, local.date().isoformat(), *teams, stage=item["group"]["groupName"],
                    hour=local.time().isoformat(timespec="minutes"), utc=aware_time(item.get("matchDateTimeUTC")),
                    ht=scores.get("HalfTime") if finished else None, ft90=regulation if finished else None,
                    final=final if finished else None, status=status, native=integer(item["matchID"], "maç ID", 10**9),
                    info=info)
        if goals:
            expected = row["score_90"] or row["score_final"]
            counts = Counter(g["side"] for g in goals)
            row["details"]["goal_list_complete"] = (
                expected is not None and [counts["H"], counts["A"]] == expected and not counts[None]
            )
            row["goals"] = goals
        row["source_published_at"] = aware_time(item.get("lastUpdateDateTime"))
        result.append(row)
    return result


def csv_rows(body, required):
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""))
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("CSV başlığı değişmiş")
    for row in reader:
        if None in row or any(row.get(field) is None for field in required):
            raise ValueError(f"CSV satırında eksik/sapmış alan, satır {reader.line_num}")
        yield row


def international(body, feed):
    keys = {"date", "home_team", "away_team", "home_score", "away_score", "tournament", "city", "country", "neutral"}
    result = []
    for item in csv_rows(body, keys):
        home, away = item["home_team"], item["away_team"]
        info = {"city": item["city"], "country": item["country"], "neutral": item["neutral"].upper() == "TRUE",
                "score_basis": "reported_final_may_include_extra_time"}
        native = identity(feed.league, item["date"], slug(home), slug(away),
                          slug(item["tournament"]), slug(item["city"]))
        result.append(match(feed, item["date"], home, away, tournament=text(item["tournament"], "turnuva"),
                            final=[int(item["home_score"]), int(item["away_score"])], native=native, info=info))
    return result


def international_goals(body, feed):
    keys = {"date", "home_team", "away_team", "team", "scorer", "minute", "own_goal", "penalty"}
    groups = {}
    for item in csv_rows(body, keys):
        day = date.fromisoformat(item["date"]).isoformat()
        h, a = team(item["home_team"], feed.league), team(item["away_team"], feed.league)
        key = (day, h["key"], a["key"])
        if key not in groups:
            groups[key] = {
                "id": feed.provider + ":goals:" + identity(*key), "kind": "match_goals", "league": feed.league,
                "date": day, "home": h, "away": a, "goals": [], "source_published_at": None,
            }
        minute = item["minute"].strip()
        goal = {"team": team(item["team"], feed.league), "player": item["scorer"],
                "minute": integer(int(minute), "gol dakikası") if minute.isdecimal() else None,
                "added": None, "own_goal": item["own_goal"].upper() == "TRUE",
                "penalty": item["penalty"].upper() == "TRUE", "assist": item.get("assist")}
        if goal not in groups[key]["goals"]:
            groups[key]["goals"].append(goal)
    return list(groups.values())


def stats_matches(body, feed):
    return [match(feed, x["match_date"], x["home_team"]["home_team_name"], x["away_team"]["away_team_name"],
                  hour=x.get("kick_off"), final=[x["home_score"], x["away_score"]],
                  tournament=x["competition"]["competition_name"], stage=x["competition_stage"]["name"],
                  native=x["match_id"], info={"last_updated_raw": x.get("last_updated"),
                                              "score_basis": "reported_final_may_include_extra_time"})
            for x in json.loads(body)]


def stats_events(body, feed):
    events = json.loads(body)
    ids = set()
    counts = {}
    players = {}
    starters = {}
    goals = []

    def bump(mapping, key, count=1):
        mapping[key] = mapping.get(key, 0) + count

    for ev in events:
        event_id = text(ev["id"], "StatsBomb olay kimliği")
        if event_id in ids:
            raise ValueError("Yinelenen StatsBomb olay kimliği")
        ids.add(event_id)
        period = integer(ev["period"], "maç bölümü", 5)
        if period == 5:
            continue  # Seri penaltılar takım/oyuncu oyun istatistiğine dahil edilmez.
        minute = integer(ev["minute"], "dakika")
        action = text(ev["type"]["name"], "olay tipi")
        club = text(ev["team"]["name"], "olay takımı")
        totals = counts.setdefault(club, {})
        player = ev.get("player")
        if player:
            player = players.setdefault(str(player["id"]), {"name": player["name"], "team": club, "actions": {}})
            bump(player["actions"], action)
        if action == "Starting XI":
            starters[club] = ev["tactics"]
        elif action == "Shot":
            shot = ev["shot"]
            xg = shot.get("statsbomb_xg")
            bump(totals, "shots")
            if type(xg) in (int, float) and 0 <= xg <= 1:
                bump(totals, "xg", xg)
                if player:
                    bump(player, "xg", xg)
            outcome = shot["outcome"]["name"]
            if outcome in ("Goal", "Saved", "Saved to Post"):
                bump(totals, "shots_on_target")
            if outcome == "Goal":
                goals.append({"team": club, "minute": minute, "second": ev["second"], "period": period})
        elif action == "Pass" and ev.get("pass", {}).get("type", {}).get("name") == "Corner":
            bump(totals, "corners_taken")
        elif action == "Foul Committed":
            bump(totals, "fouls")
        elif action == "Offside" or (action == "Pass" and ev.get("pass", {}).get("outcome", {}).get("name") == "Pass Offside"):
            bump(totals, "offsides")
        card = ev.get("foul_committed", {}).get("card") or ev.get("bad_behaviour", {}).get("card")
        if card:
            bump(totals, card["name"])
    return [{
        "id": "statsbomb:events:" + feed.scope, "kind": "event_summary", "league": feed.league,
        "match_ref": "statsbomb:" + feed.scope, "event_count": len(events), "statistics": counts,
        "starting_elevens": starters, "player_performance": players, "shot_goals": goals,
        "source_published_at": None,
    }]


def stats_lineups(body, feed):
    sides = json.loads(body)
    if len(sides) != 2 or not all(x["team_name"] and isinstance(x["lineup"], list) and x["lineup"] for x in sides):
        raise ValueError("StatsBomb kadro şeması değişmiş")
    return [{"id": "statsbomb:lineups:" + feed.scope, "kind": "lineups", "league": feed.league,
             "match_ref": "statsbomb:" + feed.scope, "lineups": sides, "source_published_at": None}]


PARSERS = {
    "football_json": football_json, "football_txt": football_txt, "openliga": openliga,
    "international": international, "international_goals": international_goals,
    "stats_matches": stats_matches, "stats_events": stats_events, "stats_lineups": stats_lineups,
}


def parse(body, feed):
    rows = PARSERS[feed.parser](body, feed)
    count = len(rows)
    if feed.parser == "stats_events":
        count = rows[0]["event_count"]
    elif feed.parser == "stats_lineups":
        count = len(rows[0]["lineups"])
    elif feed.parser == "international_goals":
        count = sum(len(row["goals"]) for row in rows)
    if count < feed.min_rows:
        raise ValueError(f"Beklenmedik küçük veri kümesi ({count} < {feed.min_rows})")
    unique = {}
    conflicts = {}
    duplicates = 0
    for row in rows:
        if row["id"] in conflicts:
            conflicts[row["id"]].append(row)
            continue
        previous = unique.get(row["id"])
        if previous is None:
            unique[row["id"]] = row
        elif previous == row:
            duplicates += 1
        elif feed.parser == "international":
            conflicts[row["id"]] = [unique.pop(row["id"]), row]
        else:
            raise ValueError(f"Aynı kimlik için farklı kayıt: {row['id']}")
    for record_id, variants in conflicts.items():
        quarantine_id = record_id + ":quarantine"
        unique[quarantine_id] = {"id": quarantine_id, "kind": "quarantine", "league": feed.league,
                                 "date": variants[0]["date"], "reason": "conflicting_duplicate",
                                 "variants": variants, "source_published_at": None}
    quarantined = sum(row["kind"] == "quarantine" for row in unique.values())
    if quarantined > max(2, int(count * 0.005)):
        raise ValueError(f"Karantina oranı beklenenden yüksek: {quarantined}/{count}")
    return unique, {"records": len(unique), "input_count": count,
                    "identical_duplicates": duplicates, "quarantined": quarantined}
