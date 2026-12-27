"""Live-Parser fuer die komplette PDC Darts-WM 2027 von dartn.de (alle Sessions, Spiele & Satz-Legs).

Laedt `https://www.dartn.de/Dart-WM` (mit lokalem JSON-Cache in `data/01_raw/wm_2027_dartn_cache.json`)
und extrahiert:
- Alle Sessions seit dem 11. Dezember 2026 (Datum, Nachmittag/Abend, Runde)
- Alle beendeten Spiele inkl. exakter Satz-fuer-Satz Leg-Ergebnisse z. B. `(3:1, 3:2, 2:3, 3:2, 3:0)`
- Das naechste / aktuell laufende Live-Spiel (erste angesetzte Partie ohne Endergebnis)
"""

from __future__ import annotations

import html as htmllib
import json
import re
import urllib.request
from datetime import datetime
from typing import Any

from darts_stats.config import RAW_DIR, ensure_directories

DARTN_WM_URL = "https://www.dartn.de/Dart-WM"
WM_CACHE_FILE = RAW_DIR / "wm_2027_dartn_cache.json"

MONTH_MAP = {
    "Januar": "01",
    "Februar": "02",
    "Maerz": "03",
    "März": "03",
    "April": "04",
    "Mai": "05",
    "Juni": "06",
    "Juli": "07",
    "August": "08",
    "September": "09",
    "Oktober": "10",
    "November": "11",
    "Dezember": "12",
}

ROUND_META = {
    "1. Runde": (5, 1),
    "2. Runde": (5, 2),
    "3. Runde": (7, 3),
    "Achtelfinale": (7, 4),
    "Viertelfinale": (9, 5),
    "Halbfinale": (11, 6),
    "Finale": (13, 7),
}


def _clean_player_name(raw_name: str) -> tuple[str, int | None]:
    """Entfernt optionale Setzlisten-Nummer '(16)' und gibt (Name, Seed) zurueck."""
    seed_m = re.search(r"\((\d+)\)", raw_name)
    seed = int(seed_m.group(1)) if seed_m else None
    name = re.sub(r"\(\d+\)", "", raw_name)
    name = re.sub(r"^(Nachmittags-Session|Abend-Session)\s*:\s*", "", name, flags=re.IGNORECASE)
    name = re.sub(r"\s+", " ", name).strip(" -–—:")
    return name, seed


def parse_dartn_wm_html(raw_html: str) -> dict[str, Any]:
    """Parst alle WM-2027-Sessions, beendeten Spiele (mit Satz-Legs) und anstehenden/Live-Spiele."""
    # HTML-Block auf Text-Zeilen reduzieren, Zeilenumbrueche innerhalb von Klammern zusammenfuehren
    clean = re.sub(r"<(script|style).*?</\1>", "", raw_html, flags=re.DOTALL | re.IGNORECASE)
    # Block-Tags als Zeilenumbruch behalten
    clean = re.sub(r"</?(p|div|li|tr|br|h[1-6])[^>]*>", "\n", clean, flags=re.IGNORECASE)
    raw_lines = [re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", ln))).strip() for ln in clean.splitlines()]
    raw_lines = [ln for ln in raw_lines if ln]

    # Abgebrochene Zeilen sauber zusammenfuehren:
    # 1) Abgebrochene Satz-Klammern wie `(1:3, 3:1,` + `3:0)`
    # 2) Satz-Klammer auf naechster Zeile: `Martin Schindler 3-1 Mario Vandenbogaerde` + `(2:3, ...)`
    # 3) Nachname + Satz-Klammer auf naechster Zeile: `Ricardo Pietreczko 3-0 Daniel` + `Klose (3:2, ...)`
    # 4) Abgebrochener Vorname: `Maik` + `Kuivenhoven 2-3 Adam Sevada (...)`
    # 5) `– Sudden-Death-Leg` auf naechster Zeile
    lines: list[str] = []
    for ln in raw_lines:
        if lines and (
            (lines[-1].count("(") > lines[-1].count(")") and re.match(r"^[\d:,\s\)\-–—A-Za-z]+$", ln))
            or (re.match(r"^\(\d+:\d+", ln) and re.search(r"\d+-\d+", lines[-1]))
            or (re.match(r"^[A-ZÄÖÜa-zäöüß\-']+\s+\(\d+:\d+", ln) and re.search(r"\d+-\d+", lines[-1]) and "(" not in lines[-1])
            or (
                len(lines[-1].split()) == 1
                and lines[-1][0].isupper()
                and not lines[-1].endswith(":")
                and re.search(r"\d+-\d+", ln)
            )
            or ln.startswith("Sudden-Death")
        ):
            lines[-1] = f"{lines[-1]} {ln}"
        else:
            lines.append(ln)

    date_re = re.compile(
        r"(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag),\s*(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)\s*(2026|2027)"
    )
    round_re = re.compile(r"^(1\. Runde|2\. Runde|3\. Runde|Achtelfinale|Viertelfinale|Halbfinale|Finale)\s*:?")
    # Beendetes Match inkl. optionalem "– Sudden-Death-Leg" Suffix
    finished_re = re.compile(
        r"^(.+?)\s+(\d+)-(\d+)\s+(.+?)\s*\(([\d:,\s]+)\)?(?:\s*[–—-]\s*.*)?$"
    )
    # Angesetztes / laufendes Match ohne Endergebnis: "Callan Rydz – Rob Cross"
    upcoming_re = re.compile(r"^([A-Za-zÄÖÜäöüß'\.\-\s\(\)0-9]+?)\s+[–—]\s+([A-Za-zÄÖÜäöüß'\.\-\s\(\)0-9]+?)$")

    sessions: list[dict[str, Any]] = []
    current_round = "1. Runde"
    current_date_iso = "2026-12-11"
    current_date_label = "11.12.2026"
    current_session: dict[str, Any] | None = None
    in_schedule = False

    for ln in lines:
        if "Freitag, 11. Dezember 2026" in ln:
            in_schedule = True
        if not in_schedule:
            continue
        if ln.startswith(("Startzeiten:", "Modus 2027:", "Preisgeldverteilung", "TV-Übertragung", "Archiv")):
            break

        # Runde erkennen
        rm = round_re.match(ln)
        if rm:
            current_round = rm.group(1)
            continue

        # Datum erkennen
        dm = date_re.search(ln)
        if dm:
            day = int(dm.group(1))
            month_num = MONTH_MAP.get(dm.group(2), "12")
            year = dm.group(3)
            current_date_iso = f"{year}-{month_num}-{day:02d}"
            current_date_label = f"{day:02d}.{month_num}.{year}"
            continue

        # Session-Start erkennen (manchmal steht das erste Spiel in derselben Zeile!)
        sess_type: str | None = None
        remainder = ln
        if "Nachmittags-Session" in ln:
            sess_type = "Nachmittag"
            remainder = re.sub(r".*?Nachmittags-Session\s*:?\s*", "", ln)
        elif "Abend-Session" in ln:
            sess_type = "Abend"
            remainder = re.sub(r".*?Abend-Session\s*:?\s*", "", ln)

        if sess_type:
            sess_id = f"WM27-{current_date_iso}-{'AFT' if sess_type == 'Nachmittag' else 'EVE'}"
            current_session = {
                "session_id": sess_id,
                "date": current_date_iso,
                "session_name": f"{current_date_label} – {sess_type} ({current_round})",
                "round": current_round,
                "matches": [],
                "upcoming": [],
            }
            sessions.append(current_session)
            if not remainder or len(remainder) < 5:
                continue
            ln = remainder

        if current_session is None:
            continue

        # Beendetes Spiel matchen
        fm = finished_re.match(ln)
        if fm:
            p1_name, p1_seed = _clean_player_name(fm.group(1))
            s1, s2 = int(fm.group(2)), int(fm.group(3))
            p2_name, p2_seed = _clean_player_name(fm.group(4))
            leg_pairs_raw = re.findall(r"(\d+):(\d+)", fm.group(5))
            set_leg_scores = [[int(a), int(b)] for a, b in leg_pairs_raw]
            best_of, stage_order = ROUND_META.get(current_round, (5, 1))
            total_legs = sum(a + b for a, b in set_leg_scores)
            set_deciders = sum(1 for a, b in set_leg_scores if (a >= 2 and b >= 2))
            deciding_set_tiebreak = False
            is_sudden_death = False
            if set_leg_scores and (s1 + s2 == best_of):
                last_a, last_b = set_leg_scores[-1]
                if max(last_a, last_b) >= 4:
                    deciding_set_tiebreak = True
                if max(last_a, last_b) >= 6 and min(last_a, last_b) >= 5:
                    is_sudden_death = True
            if "Sudden-Death" in ln:
                is_sudden_death = True
                deciding_set_tiebreak = True

            current_session["matches"].append(
                {
                    "match_id": f"{current_session['session_id']}-M{len(current_session['matches']) + 1}",
                    "player1": p1_name,
                    "player1_seed": p1_seed,
                    "player2": p2_name,
                    "player2_seed": p2_seed,
                    "sets_p1": s1,
                    "sets_p2": s2,
                    "best_of_sets": best_of,
                    "stage_order": stage_order,
                    "round": current_round,
                    "set_leg_scores": set_leg_scores,
                    "total_legs": total_legs,
                    "set_deciders": set_deciders,
                    "deciding_set_tiebreak": deciding_set_tiebreak,
                    "is_sudden_death": is_sudden_death,
                }
            )
            continue

        # Angesetztes / aktuell laufendes Spiel matchen
        if "–" in ln or "—" in ln:
            if any(skip in ln for skip in ["Achtelfinale", "Viertelfinale", "Halbfinale", "Finale", "Uhr", "Session", "Shortleg"]):
                continue
            um = upcoming_re.match(ln)
            if um:
                p1_name, p1_seed = _clean_player_name(um.group(1))
                p2_name, p2_seed = _clean_player_name(um.group(2))
                if len(p1_name) >= 3 and len(p2_name) >= 3 and "Sieger" not in p1_name and "Sieger" not in p2_name:
                    best_of, stage_order = ROUND_META.get(current_round, (7, 3))
                    current_session["upcoming"].append(
                        {
                            "player1": p1_name,
                            "player1_seed": p1_seed,
                            "player2": p2_name,
                            "player2_seed": p2_seed,
                            "best_of_sets": best_of,
                            "stage_order": stage_order,
                            "round": current_round,
                            "session_id": current_session["session_id"],
                            "session_name": current_session["session_name"],
                        }
                    )

    # Leere Sessions entfernen
    sessions = [s for s in sessions if s["matches"] or s["upcoming"]]

    # Aktuelles Live-Spiel / naechste Partie automatisch aus dem ersten ungespielten Spiel bestimmen
    next_live: dict[str, Any] | None = None
    for s in sessions:
        if s["upcoming"]:
            up = s["upcoming"][0]
            next_live = {
                "match_id": f"LIVE-{up['session_id']}-{up['player1'][:3].upper()}-{up['player2'][:3].upper()}",
                "session_id": up["session_id"],
                "session_label": up["session_name"],
                "round": up["round"],
                "stage_order": up["stage_order"],
                "best_of_sets": up["best_of_sets"],
                "player1_name": up["player1"],
                "player1_rank": up["player1_seed"] or 50,
                "player2_name": up["player2"],
                "player2_rank": up["player2_seed"] or 50,
                "player1_avg": 95.0,
                "player2_avg": 94.0,
                "p1_score_now": 501,
                "p2_score_now": 501,
                "is_live": True,
                "total_180s": 0,
                "ton_plus_checkouts": 0,
                "clutch_ton_checkouts": 0,
                "nine_darters": 0,
                "dual_double_leg_pct": 45.0,
                "third_dart_checkout_pct": 28.0,
                "both_had_match_darts": False,
                "active_match_darts": False,
                "last_3_legs_avg": 95.0,
                "legs": [],
            }
            break

    return {
        "tournament": "2027 PDC World Darts Championship",
        "source": DARTN_WM_URL,
        "last_updated": datetime.now().isoformat(timespec="seconds"),
        "live_match": next_live,
        "sessions": sessions,
    }


def fetch_and_cache_wm_2027(force_refresh: bool = False) -> dict[str, Any]:
    """Laedt die echten WM-2027-Daten live von dartn.de und cached sie lokal."""
    ensure_directories()
    if not force_refresh and WM_CACHE_FILE.exists():
        with WM_CACHE_FILE.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    req = urllib.request.Request(
        DARTN_WM_URL,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DartsAnalyticsStudio/1.0"},
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        raw_html = resp.read().decode("utf-8", "ignore")

    parsed = parse_dartn_wm_html(raw_html)
    with WM_CACHE_FILE.open("w", encoding="utf-8") as fh:
        json.dump(parsed, fh, ensure_ascii=False, indent=2)
    return parsed
