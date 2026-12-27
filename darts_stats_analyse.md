# Darts Advanced Analytics – Datenquellen, Metrik-Konzepte & VS-Code-Architektur

Diese Analyse zeigt, wie du über klassische Darts-Statistiken (3-Dart-Average, rohe Doppelquote, First 9) hinausgehst, welche **Datengranularität** du für deine Ideen wirklich brauchst, woher du die Daten bekommst und wie du das Projekt sauber in **VS Code** aufsetzt.

---

## 1. Das Fundament: Die 4 Granularitätsstufen von Darts-Daten

Der wichtigste Engpass bei fortgeschrittenen Darts-Statistiken ist nicht die Mathematik, sondern die **Auflösung (Granularität)** der Daten. Je tiefer die Stufe, desto spannender die Metriken – aber desto schwerer sind die Daten für Profi-Matches zu bekommen.

| Stufe | Bezeichnung | Was ist enthalten? | Verfügbarkeit (PDC / Profis) |
| :--- | :--- | :--- | :--- |
| **Stufe 1** | **Match-Level** | Spieler, Gegner, Ergebnis, Turnier, Match-Average, 180s, Doppelquote (Treffer/Versuche) | **Sehr gut** (kostenlose Open Datasets, Mastercaller, Flashscore) |
| **Stufe 2** | **Leg- & Visit-Level** | Jede 3-Dart-Aufnahme chronologisch: Score, Restscore, Gegner-Restscore, Checkout-Versuche pro Aufnahme | **Mittel** (DartConnect Match-Logs, Open-Data-Extrakte, kommerzielle Feeds) |
| **Stufe 3** | **Dart-by-Dart** | Jeder einzelne Dart (`T20`, `S20`, `S5`, `D16`, `Miss`) inkl. Reihenfolge (Dart 1, 2, 3) | **Schwierig** (B2B-APIs wie Darts Orakel / Sportradar, teils DartConnect-Live-Payloads) |
| **Stufe 4** | **Spatial / Koordinaten** | Exakte Einschlagposition `(x, y)` in Millimetern auf dem Board inkl. Zielsegment | **Für TV-Profis faktisch nicht öffentlich**; verfügbar über eigene Autoscoring-Hardware (Autodarts, Scolia) oder Computer Vision |

---

## 2. Machbarkeits-Mapping deiner Stat-Ideen (+ Bonus-Ideen)

### A. Deine konkreten Ideen im Check

| Stat-Idee | Benötigte Datenstufe | Machbarkeit & Methodik-Hinweise |
| :--- | :--- | :--- |
| **1. Gegner Over-/Underperformance gegen Spieler A** | **Stufe 1** (Match-Level) | **Sofort umsetzbar!** Quotient = $\frac{\text{Match-Average Gegner gegen A}}{\text{Rolling-12M-Average Gegner}}$. *Wichtig:* Nach Leg-Anzahl gewichten und ggf. nach TV vs. Floor trennen, sonst verzerren kurze Best-of-11-Floor-Matches das Bild. |
| **2. Functional Doppelquote** | **Stufe 2** (mit Doppel-Flag) / **Stufe 3** | Misst: *In wie viel % der Aufnahmen, in denen mindestens 1 Dart aufs Doppel geworfen wurde, wurde das Leg in derselben Aufnahme gecheckt?* Auf Stufe 2 sehr gut näherbar (bei Rest $\le 40$ oder $50$ bzw. über das `double_attempts > 0`-Flag), auf Stufe 3 exakt. |
| **3. Checkout-Quote unter Druck** | **Stufe 2** (Visit) / **Stufe 3** (Dart) | Druck lässt sich modular über den **Gegner-Restscore** definieren (z. B. Bucket A: Gegner $\le 40$/$50$, Bucket B: Gegner $< 100$, Bucket C: Gegner $\le 170$, Bucket D: Gegner $> 170$ / „kein Druck“) plus Kontext-Flags (Deciding Leg, Break-Chance, Matchdart). |
| **4. Checkout-Quote mit dem 3. Dart auf Doppel** | **Stufe 3** (Dart-by-Dart) | Zwingend Dart-by-Dart nötig, da bekannt sein muss, dass explizit **Dart #3** der Aufnahme auf ein Doppel geworfen wurde (inkl. Unterscheidung: 1. Versuch der Aufnahme mit Dart 3 nach Setup vs. 3. Versuch in Folge nach 2 Fehlern). |
| **5. Scoring-Average nach Dart-Position (1. vs. 2. vs. 3. Dart)** | **Stufe 3** (Dart-by-Dart) | Zwingend Dart-by-Dart nötig. **Wichtiger Filter:** Nur reine Scoring-Aufnahmen berücksichtigen (z. B. Start-Restscore $> 170$ oder $> 200$), sonst verzerren Setup-Darts (z. B. 3. Dart auf S16 für Rest 32) den 3.-Dart-Average massiv nach unten. |
| **6. Traum: Genauigkeits-basiertes Match Rating** | **Stufe 4** (ideal) / **Stufe 3** (Proxy) | Echte Millimeter-Abstände gibt es bei TV-Matches nicht als offenen Feed. **Aber:** Auf Stufe 3 lässt sich ein starkes *Proxy-Rating* bauen (siehe Abschnitt 4), und mit Autodarts/Scolia lässt sich das echte Koordinaten-Modell perfekt entwickeln! |

---

### B. 7 weitere spannende Advanced-Stats-Ideen

Wenn du erst einmal Stufe 2 oder 3 im Datenmodell hast, kannst du sehr leicht weitere einzigartige Metriken bauen:

1. **1st-Dart-Anchor-Effekt (Folgedart-Analyse):** Wie hoch ist der Average von Dart 2 und Dart 3, wenn Dart 1 eine `T20` war vs. eine `S20` vs. ein Ausreißer in `S5`/`S1`? (Misst, wer nach einem starken Start „mitzieht“ oder nach einem Fehler korrigiert.)
2. **Switch-Effizienz (`T19`-Quote):** Wie oft trifft ein Spieler die `T19` (oder `T18`), wenn er nach einem blockierten/verfehlten Dart von der 20 runterwechselt?
3. **Tilt- / Bounce-Back-Index:** Scoring-Average in der unmittelbar nächsten Aufnahme nach einer schwachen Aufnahme ($< 45$ Punkte) oder nach vergebenen Leg-/Matchdarts.
4. **Setup-Qualität & Bogey-Vermeidung:** Wie häufig bringt sich ein Spieler im Bereich 171–250 auf ein ideales Finish ($\le 40$, bevorzugt `32`/`40`) vs. wie oft landet er auf Bogey-Zahlen (`169`, `168`, `166`, `165`, `163`, `162`, `159`) oder unkomfortablen Resten?
5. **Expected Legs / Win Probability Added (WPA):** Ein einfaches Markov-/Lookup-Modell berechnet vor und nach jeder Aufnahme die Leg-Gewinnwahrscheinlichkeit $P(\text{Win} \mid \text{Score}_A, \text{Score}_B, \text{Am Wurf})$. Die Differenz zeigt die „wichtigsten“ Aufnahmen eines Matches.
6. **Gegner-Tempo-Effekt (Pace-Split):** Performance eines Spielers gegen schnelle Werfer vs. langsame Werfer (benötigt nur eine grobe Pace-Kategorie pro Spieler).
7. **Clutch-Hold & Re-Break-Rate:** Wie oft hält ein Spieler seinen Anwurf, wenn der Gegner ebenfalls in Finish-Reichweite ist, und wie oft gelingt ein sofortiges Re-Break?

---

## 3. Datenquellen-Analyse: Woher kommen die Daten?

### Kategorie A: Kostenlose Open Data & Match-Archive (Perfekt für den Start)

* **`nightlydata-official/darts-analytics-open-data` (GitHub / Kaggle / Hugging Face)**
  * **Inhalt:** Wöchentlich aktualisierte CSV- und JSON-Dateien zu Profi-Darts (PDC-Turniere, Player-Season-Stats, Hold/Break-Quoten, Leg-Längen, Double- & Checkout-Auswertungen von Rest 2 bis 170).
  * **Bewertung:** Der beste, sofort nutzbare Einstieg ohne Scraping-Stress. Ideal für Phase 1 (insbesondere Gegner-Effekt-Analysen und Checkout-Statistiken).
* **Mastercaller (`mastercaller.com`) / DartsDatabase / Flashscore**
  * **Inhalt:** Sehr breite historische Match-Level-Daten (Ergebnisse, Averages, Turnierverläufe, Head-to-Heads). Mastercaller bezieht Daten über **iDarts (`idarts.nl`)**, das auch kommerzielle Feeds anbietet.
  * **Bewertung:** Gut für Match-Level-Analysen (Stufe 1). Kein direkter CSV-Export; programmatischer Abruf erfordert entweder Anfragen an iDarts oder respektvolles Parsing (Rate-Limits & Nutzungsbedingungen beachten).

### Kategorie B: Abonnements & Profi-Statistik-Plattformen

* **Darts Orakel (`dartsorakel.com`)**
  * **Abo-Modell (Consumer):** ca. £2.99 (1-Day-Pass) bzw. £6.99/Monat für Web-Zugriff, über 70 Metriken pro Match, PDF-Stats-Guides und den *Faria Darting Index (FDI)*.
  * **Haken für eigene Code-Projekte:** Das normale Web-Abo bietet **keinen Bulk-CSV/JSON-Export** der Rohdaten (Dart-by-Dart). Programmatischer Zugriff läuft über deren **B2B-/Commercial-API** (auf Anfrage, deutlich teurer).
  * **Nutzen für dich:** Super als *Benchmark & Inspiration* (wie definieren Profis Functional Double, Drucksituationen usw.?), aber für automatisierte lokale Pipelines im günstigen Consumer-Abo nur eingeschränkt nutzbar.

### Kategorie C: Live-Scoring & Offizielle Feeds (Stufe 2 & 3)

* **DartConnect (Offizielle Scoring-Engine der PDC ProTour / Floor-Events)**
  * **Inhalt:** Strukturierte Hierarchie von Tournament → Match → Leg → Visit (inkl. Restscores, Doppelversuchen, teils Dart-by-Dart-Daten).
  * **Zugang:** Die offizielle Public API (`public-api.dartconnect.com`) ist auf Turnier- und Liga-Organisationen ausgerichtet, nicht als offener historischer Daten-Dump. In der Community existieren Parser für Match-Reports / DartConnect-TV-JSON-Payloads (z. B. Open-Source-Scraper auf GitHub) – diese erfordern jedoch laufende Wartung und Beachtung der Nutzungsbedingungen.
* **Sportradar Darts API (Offizieller Datenpartner der PDC)**
  * **Inhalt:** Offizielle Live- & historische PDC-Daten (Majors, Premier League, WM, ProTour) als sauberes JSON/XML inkl. Match-Timelines und Leg-Strukturen.
  * **Zugang:** Kommerzieller B2B-Anbieter (für Hobbyprojekte regulär sehr teuer; teilweise gibt es zeitlich begrenzte Developer-Trials zum Testen der Datenstruktur).

### Kategorie D: Koordinaten & Millimeter-Genauigkeit (Stufe 4 – für dein Match Rating)

* **Autodarts (Open-Source / DIY-Autoscoring mit 3 Webcams)**
  * Liefert lokale Echtzeit-Erkennung inkl. Koordinaten und Webhooks/API-Anbindung. Riesige Community und frei zugängliche Datenstrukturen.
* **Scolia (Kommerzielles Autoscoring-System)**
  * Misst Einschlagpunkte auf den Millimeter genau, liefert Heatmaps, Gruppierungsanalysen und besitzt eine **Scolia Developer API** für Echtzeit-Wurf-Events und Match-Daten.
* **Computer Vision / Akademische Datasets (z. B. *DeepDarts*, Roboflow Universe)**
  * Annotierte Dartboard- und Dartspitzen-Datensätze (Keypoint-Detection / YOLO). Langfristig der einzige Weg, um aus TV-Übertragungen (Board-Nahaufnahmen) selbst Koordinaten zu extrahieren.

---

## 4. Realistischer Stufenplan für dein Traum-„Match Rating“

Da es für PDC-TV-Spiele keine öffentlichen Millimeter-Koordinaten gibt, empfiehlt sich ein **3-stufiges Modell**, das sofort Ergebnisse liefert und schrittweise präziser wird:

### Version 1: Kontext-basiertes Match Rating (Stufe 2 – Visit-Level)
Bewertet ein Match auf einer Skala (z. B. `0–100` oder `1.0–10.0`) aus vier gewichteten Säulen:
* **Unpressured Scoring (40 %):** Average bei Restscore $> 170$ (bereinigt um Doppel-Pech).
* **Finishing-Effizienz (30 %):** Functional Doppelquote + High-Finish-Bonus.
* **Clutch-Faktor (20 %):** Checkouts und Scoring, wenn der Gegner unter 100 Punkten steht oder im Deciding Leg.
* **Konstanz / Floor (10 %):** Anteil der Aufnahmen $\ge 100$ minus Anteil der Ausreißer $< 45$.

### Version 2: „Near-Miss“-Genauigkeits-Rating (Stufe 3 – Dart-by-Dart)
Ohne Koordinaten kannst du **Wurfgenauigkeit über Board-Nachbarschaften** approximieren!
Wenn ein Spieler auf `T20` zielt (Scoring-Phase), bewertest du jeden Dart nach seiner physischen Nähe zum Ziel:
* `T20` = `1.00` (Volltreffer)
* `S20` (großes/kleines Feld) = `0.65` (Richtung stimmt, nur Höhe verfehlt)
* `T5` / `T1` = `0.40` (Höhe stimmt, knapp seitlich am Draht vorbei!)
* `S5` / `S1` = `0.25` (knapper seitlicher Fehlwurf)
* Alles andere (ohne Switch) = `0.00`

Das unterscheidet z. B. eine **45** (`S20, S20, S5` – sehr eng am Ziel) von einer **45** (`S20, S18, S7` – wild gestreut)! Genauso funktioniert es auf Doppel (z. B. Ziel `D16`: `D16` = 1.0, `S16` = 0.6, `S8`/`D8` = 0.35, `Miss außen` = 0.3).

### Version 3: Echtes Koordinaten-Rating (Stufe 4 – Autodarts / Scolia / CV)
Auf Basis realer `(x, y)`-Koordinaten schätzt du pro Spieler eine **2D-Streuungsellipse** (bivariate Normalverteilung mit $\sigma_x, \sigma_y$). Daraus berechnest du:
* **Mittlerer Zielabstand in mm** (getrennt nach Horizontal- vs. Vertikalabweichung).
* **Expected Score per Dart ($xPts$):** Was hätte dieser Wurf bei gleicher Streuung im Mittel gebracht? (Trennt echtes Können von „Draht-Glück“ / „Draht-Pech“.)

---

## 5. Kluge Einbindung & Tech-Stack in VS Code

Für ein Darts-Analytics-Projekt in VS Code brauchst du keinen schweren Datenbank-Server. Ein schlanker, moderner **Python + DuckDB**-Stack ist extrem schnell, lokal reproduzierbar und skaliert problemlos auf Millionen einzelner Darts.

### Empfohlener Tech-Stack
* **Sprache & Umgebung:** Python 3.12+ mit **`uv`** (ultraschneller Paket- & Venv-Manager) und `pyproject.toml`.
* **Datenbank / Storage:** **DuckDB** + **Parquet-Dateien**.
  * *Warum DuckDB?* Es läuft direkt als lokale Datei (wie SQLite), ist aber speziell für Analytics (Aggregationen, Window Functions, Joins über Millionen Zeilen) gebaut und kann CSV, JSON und Parquet direkt per SQL abfragen.
* **Datenverarbeitung:** **Polars** (sehr schnell, saubere Syntax) oder **Pandas**.
* **Exploration:** **Jupyter Notebooks** direkt in VS Code (ideal zum Ausprobieren von Druck-Schwellenwerten wie `< 60` vs. `< 100`).
* **Visualisierung & UI:** **Plotly** (interaktive Charts, auch Dartboard-Plots) + **Streamlit** (für ein eigenes lokales Stats-Dashboard im Browser).

### Empfohlene Projektstruktur (Medallion-Prinzip)

```text
Darts/
├── data/
│   ├── 01_raw/          # Unveränderte Rohdaten (CSVs, JSONs, API-Caches)
│   ├── 02_silver/       # Bereinigte, normalisierte Parquet-Tabellen
│   │                    # (players, matches, legs, visits, darts)
│   └── 03_gold/         # Fertige Metrik-Tabellen (match_ratings, pressure_stats)
├── src/
│   └── darts_stats/
│       ├── ingestion/   # Loader für Open Data, APIs, lokale CSVs/JSONs
│       ├── schema.py    # Datenmodelle (z. B. Pydantic)
│       ├── db.py        # DuckDB-Verbindung & Hilfsfunktionen
│       └── metrics/     # Modulare Stat-Logik:
│           ├── opponent_effect.py
│           ├── pressure_checkout.py
│           ├── functional_double.py
│           ├── dart_position.py
│           └── match_rating.py
├── notebooks/           # Interaktive Analysen & Experimente (.ipynb)
├── app/                 # Optional: Streamlit-Dashboard
├── tests/               # Unit-Tests für Metrik-Berechnungen (sehr wichtig!)
├── pyproject.toml
└── darts_stats_analyse.md
```

### Hilfreiche VS Code Extensions
* **Python** & **Pylance** (Microsoft)
* **Jupyter** (Microsoft) – Notebooks direkt im Editor ausführen
* **Data Wrangler** (Microsoft) – CSVs, Parquet-Dateien und DataFrames visuell filtern & prüfen
* **Ruff** (Astral) – extrem schneller Python-Linter & Formatter

### Sauberes Datenmodell (Kern-Tabellen in DuckDB)
Wenn du deine Tabellen von Anfang an hierarchisch trennst, kannst du alle Datenquellen (Open Data, DartConnect, Autodarts) in dasselbe Schema laden:

1. `players(player_id, name, country, ...)`
2. `matches(match_id, tournament, date, stage, format, player1_id, player2_id, p1_avg, p2_avg, ...)`
3. `legs(leg_id, match_id, leg_number, starter_id, winner_id, darts_thrown)`
4. `visits(visit_id, leg_id, visit_number, player_id, score_before, points, score_after, opp_score_before, double_attempts, is_checkout)`
5. `darts(dart_id, visit_id, dart_in_visit, target_segment, hit_segment, multiplier, value, is_double_attempt, x_mm, y_mm)` *(x_mm/y_mm optional für Stufe 4)*

---

## 6. Konkreter Fahrplan: Wie wir jetzt starten können

1. **Phase 1 (Schneller erster Erfolg – Stufe 1):**
   * Python/DuckDB-Projektstruktur hier im Ordner `Darts` aufsetzen.
   * Open-Data-Set (`nightlydata-official/darts-analytics-open-data`) einbinden.
   * Direkt die erste eigene Metrik berechnen & plotten: **Gegner Over-/Underperformance gegen Spieler A** (z. B. gegen Luke Littler, Michael van Gerwen, Gerwyn Price, Luke Humphries).
2. **Phase 2 (Tiefe Stats – Stufe 2 & 3):**
   * Visit- und Dart-by-Dart-Datenquelle auswählen (z. B. DartConnect-Format evaluieren oder gezielte Sample-Matches einlesen).
   * **Functional Doppelquote**, **Pressure-Checkouts** (`< 60`, `< 100`, `< 170`), **3.-Dart-Doppelquote** und **Per-Dart-Scoring-Average** implementieren und mit Unit-Tests absichern.
3. **Phase 3 (Das Traum-Projekt – Match Rating):**
   * **Match Rating v1 & v2** (inkl. Nachbarsegment-Genauigkeit) bauen und in einem kleinen **Streamlit-Dashboard** visualisieren.
   * Optional: Koordinaten-Daten (z. B. eigene Autodarts-/Scolia-Sessions oder Sample-Koordinaten) für **Match Rating v3** anbinden.


---

## 7. Empirische Erfolgs-Analyse (Echte PDC-Daten): Das „Nijman-Paradoxon“ & die 5 Säulen der Champion-DNA

Warum gewinnen **Luke Littler, Luke Humphries, Gerwyn Price, Michael van Gerwen, Gary Anderson, Jonny Clayton oder James Wade** große TV-Matches und Majors, während extrem starke Scorer wie **Wessel Nijman** (`72,0 %` Gesamtsiegquote, `14,96` Darts pro gewonnenem Leg, `124,0` Floor Hold+Break) oder **Chris Dobey** (`120,1` Floor Hold+Break) in großen Spielen regelmäßig scheitern?

Eine vollständige Korrelations- und Split-Analyse über alle echten PDC-Tabellen (`player-seasons`, `player-splits`, `head-to-head`, `predictions-backtest`, `order-of-merit-history` bis Ende 2026) identifiziert **5 statistische Dimensionen**, die wahre Champions von reinen „Floor-Monstern“ trennen:

### 1. Stage Retention (TV- vs. Floor-Stabilität)
* **Befund:** Wessel Nijman erreicht auf dem ProTour-Floor einen Weltklasse-Wert von **`124,0` Hold+Break** (`77,1 %` Siegquote) – bricht auf TV-Bühnen aber um **`-23,7` Punkte auf `100,3` Hold+Break** (`42,9 %` Siegquote = **`-34,2 pp`**) ein! Derselbe Effekt zeigt sich bei Chris Dobey (`-28,1` Hold+Break, `-34,1 pp` Siegquote).
* **Champions:** Luke Littler (`115,9` TV Hold+Break), Luke Humphries (`110,2`), Gerwyn Price (`110,0`) und Bühnen-Spezialisten wie James Wade (`109,6`, auf TV sogar **`+1,1` besser** als auf dem Floor!) oder Gary Anderson (`108,4`, nur `-0,8` Differenz) konservieren ihr Spiel unter TV-Druck.

### 2. Die Top-10-Ceiling-Barriere (`Win % vs. Top 10`)
* **Befund:** Weltweit halten nur **vier Spieler** eine direkte Head-to-Head-Siegquote von über `50 %` gegen die Top 10 der Weltrangliste:
  * **Luke Littler (`69,4 %`)**, **Michael van Gerwen (`61,5 %`)**, **Luke Humphries (`55,8 %`)**, **Gerwyn Price (`51,0 %`)** (dicht gefolgt von Gary Anderson `49,8 %` und Jonny Clayton `48,9 %`).
  * Bemerkenswert: **MVG** steigert seine Siegquote gegen Top-10-Gegner sogar um **`+2,4 pp`** gegenüber seinem allgemeinen Saisonschnitt!
  * **Wessel Nijman** hingegen fällt gegen Top-10-Gegner um **`-40,1 pp`** (von `72,0 %` auf **`31,9 %`**) ab.

### 3. 12-Darter Kill-Shot-Ceiling (`<= 12 Darts` vs. `<= 15 Darts`)
* **Spearman-Korrelation mit Weltranglisten-Preisgeld:** $\rho = +0,702$.
* **Mathematische Erklärung:** Gegen Rang #60 auf dem Floor gewinnt ein konstanter 15-Darter fast jedes Leg. Gegen einen Top-5-Spieler bei dessen Anwurf auf TV reicht ein 15-Darter **nicht** zum Break, weil der Gegner nach 12–14 Darts bereits gecheckt hat.
* **Zahlen:** Nijman gewinnt zwar `66,2 %` seiner Legs in $\le 15$ Darts, aber nur **`14,06 %` in $\le 12$ Darts** (niedrigste Explosionsquote der Top-Scorer: nur `21,2 %` seiner schnellen Legs sind $\le 12$-Darter). Zum Vergleich: **Luke Littler `24,40 %`** (`32,3 %` Anteil), **Luke Humphries `19,22 %`**, **Gary Anderson `18,66 %`**, **Gerwyn Price `17,37 %`**.

### 4. TV Coin-Flip Clutch-Rate & TV Wins Over Expected (8.841 echte TV-Spiele)
* **Befund:** Betrachtet man ausschließlich enge TV-Spiele auf Augenhöhe oder als leichter Außenseiter (`Vorab-Siegwahrscheinlichkeit <= 55 %`):
  * **Champions:** Luke Littler (**`71,4 %`** Siege, `+9,7 %` Wins Over Expected), Gary Anderson (**`56,5 %`**), James Wade (**`55,0 %`**, `+9,3 %` WoE), Michael van Gerwen (**`52,5 %`**, `+5,3 %` WoE), Rob Cross (**`49,4 %`**).
  * **Floor-Scorer mit TV-Blockade:** Wessel Nijman (**`27,3 %`**, `-29,3 %` WoE), Damon Heta (**`28,1 %`**), Josh Rock (**`32,8 %`**), Dirk van Duijvenbode (**`35,7 %`**).

### 5. Match-Timing-Effizienz & Power-to-Low Ratio
* **Match-Timing-Effizienz (`Match Win % minus Leg Win %`):** Hat mit **$\rho = +0,701$** eine stärkere Korrelation mit dem Weltranglisten-Preisgeld als die reine Doppelquote ($\rho = +0,435$)! Sie misst, wer die *entscheidenden* Legs gewinnt (6:5-Siege statt 6:0-Blowouts gegen schwache Gegner). Weltspitze: **Luke Littler (`+20,08 pp`)**, **Luke Humphries (`+13,80 pp`)**, **Gerwyn Price (`+11,64 pp`)**, **Jonny Clayton (`+11,04 pp`)**.
* **Power-to-Low Ratio (`140+ Aufnahmen / <60 Aufnahmen`):** Nur eine Handvoll Spieler weltweit wirft mehr `140+`-Aufnahmen als `< 60`-Ausreißer (`Ratio > 1,0`): **Littler (`1,194`)**, **Humphries (`1,173`)**, **Anderson (`1,141`)**, **Bunting (`1,118`)**, **Clayton (`1,107`)**.


---

## 8. Match Entertainment & Quality Score (MEQS 0–100) – Match-Ranking-Architektur

Um jedes einzelne Darts-Match nach seinem **wahrgenommenen Unterhaltungs-, Dramatik- und Qualitätswert** zu bewerten, wurde die Engine [match_excitement.py](src/darts_stats/metrics/match_excitement.py) entwickelt.

### A. Erkenntnisse aus der Analyse echter Klassiker & der Sport-Analytics-Literatur

Ein Vergleich dreier legendärer, aber völlig unterschiedlich strukturierter PDC-Klassiker zeigt, warum einfache Formeln (z. B. nur Match-Average oder nur Deciding Leg) scheitern:
1. **Humphries vs. Cullen (WM 2024 Achtelfinale, 4:3 Sätze / 6:5 Sudden Death, `99,23` vs. `98,66` Avg):**
   * *Treiber:* Aufholjagd nach 1:3-Satzrückstand, **2 überlebte Matchdarts**, permanente Führungswechsel (*Win-Probability-Swings*) und extreme Ausgeglichenheit.
2. **Doets vs. Michael Smith (WM 2025 Runde 2, 3:2 Sätze / 6:4 Tie-Break, `96,90` vs. `96,93` Avg):**
   * *Treiber:* Trotz „nur“ ~97er Gesamt-Average eines der packendsten WM-Spiele, weil die **Parität extrem hoch** war (`0,03` Punkte Differenz!), unter Druck **High- & Bullseye-Finishes** (`123`, `90` über Bull) fielen und im Entscheidungssatz ein massiver **Crescendo-Effekt** (`> 105` Average beider Spieler über die letzten 10 Legs!) einsetzte (*Peak-End-Rule* nach Kahneman).
3. **Littler vs. Humphries (Premier League Finale 2024, 11:7, `105,60` vs. `102,47` Avg, 9-Darter):**
   * *Treiber:* Kein Deciding Leg und keine überlebten Matchdarts – trotzdem ein All-Time-Classic durch **beidseitiges `102+`-Niveau**, einen **9-Darter beim Stand von 5:5** und maximales **Final-Prestige**.

### B. Die 5 Säulen unseres Hybrid-Scores (`MEQS 0–100`)

1. **Spannung & Match-Verlauf (35 %):**
   * Ergebnis-Enge (`loser_legs / winner_legs`) & Decider-Bonus
   * **Beide Spieler mit Matchdarts** (`+20` Punkte in der Säule) + Anzahl **überlebter Matchdarts**
   * **Game Excitement Index (GEI):** Kumulierte Win-Probability-Swings $\sum |WP_l - WP_{l-1}|$ über den Leg-Verlauf, Führungswechsel & größtes aufgeholtes Comeback-Defizit
2. **Leg-zu-Leg-Intensität (20 %):**
   * **Dual-Double-Legs (%):** Anteil der Legs, in denen *beide* Spieler Darts auf Doppel hatten
   * **Kopf-an-Kopf-Aufnahmen (%):** Anteil der Aufnahmen im Endbereich (`<= 300`), in denen beide innerhalb von `<= 60` Punkten liegen
   * **3.-Dart-Checkouts (%):** Checkouts mit dem letzten Dart in der Hand (`darts_used = 3`)
   * **Re-Break-Dichte:** Unmittelbare Breaks als Antwort auf ein Gegner-Break
3. **Spielniveau & Crescendo (20 %):**
   * **Parity-adjustierter Average:** $0{,}60 \cdot \min(\text{Avg}_1, \text{Avg}_2) + 0{,}40 \cdot \max(\text{Avg}_1, \text{Avg}_2)$ (verhindert, dass ein einseitiges `108 vs. 82` besser bewertet wird als `101 vs. 100`)
   * **180er- & $\le 12$-Darter-Dichte pro Leg**
   * **Crescendo-Effekt:** Average-Steigerung im letzten Match-Drittel gegenüber den ersten zwei Dritteln
4. **Highlight-Momente & Clutch-Finishes (10 %):**
   * **9-Darter-Bonus**, `100+` und `140+`-Checkouts (extra stark gewichtet, wenn der Gegner auf `<= 80` lauert oder im Decider) sowie **Back-to-Back-180er** (180 direkt mit 180 gekontert)
5. **Wichtigkeit & Bühnen-Prestige (15 %, flexibel 0–30 % wählbar):**
   * Kombination aus **Turnier-Prestige** (WM > Major/PL > European Tour > ProTour Floor) und **Turnier-Runde** (Finale > Halbfinale > Viertelfinale > Achtelfinale > frühe Runden).

### C. Übersicht alternativer Score-Architekturen (im Dashboard live umschaltbar)

| Modell | Mathematischer Aufbau | Stärke / Wann nutzen? | Schwäche |
| :--- | :--- | :--- | :--- |
| **1. 5-Säulen Hybrid-Score (Empfohlen)** | Gewichtete Summe aus allen 5 Säulen inkl. regulierbarem Prestige-Anteil | Erkennt sowohl Sudden-Death-Krimis (*Cullen–Humphries*) als auch hochklassige Major-Finals (*Littler–Humphries*) | Gewichte sind bewusst designt (Domain-Kalibrierung) |
| **2. Pure On-Board Score (0 % Prestige)** | Nur Säulen 1–4, skaliert auf `0–100` | Findet versteckte Weltklasse-Krimis auf dem ProTour-Floor oder in Runde 1 | Ein Players-Championship-R1-Spiel kann vor einem WM-Halbfinale landen |
| **3. Reiner Drama- / GEI-Krimi-Score** | Fokus auf Win-Probability-Swings ($\sum |WP_t - WP_{t-1}|$), Matchdarts & Leg-Enge | Ideal, wenn man reine Nervenkrimis & Comebacks unabhängig vom Average sucht | Ein chaotisches `84 vs. 83` mit 15 vergebenen Doppeln schlägt ein klinisches `106 vs. 103` |
| **4. Multiplikativer Gatekeeper-Score** | Geometrisches Mittel $\sqrt{\text{Qualität} \times \text{Drama}} + \text{Highlights}$ | Erzwingt, dass **beides** gleichzeitig hoch sein muss (kein hoher Score ohne Top-Average *und* Spannung) | Bestraft legendäre 11:7-Qualitäts-Spektakel mit 9-Darter zu hart, wenn das Endergebnis nicht 11:10 war |
| **5. Zukunfts-Option: Supervised ML / Fan-Voting-Modell** | Gradient Boosting / Logistische Regression trainiert auf Community-Ratings (z. B. YouTube-Engagement, Fan-Umfragen 1–10) | Lernt Gewichte empirisch aus echtem Zuschauer-Feedback | Benötigt gelabelten Trainingsdatensatz mit hunderten bewerteten Spielen |


---

## 9. Strategie: Vom Post-Match-Ranking zum Live-Match-Ranking (`LMEI`)

### A. Warum der Post-Match-Score live NICHT 1:1 funktioniert

Einige der stärksten Features unseres Post-Match-Scores (`MEQS`) setzen voraus, dass das Endergebnis feststeht – sie brechen während eines laufenden Spiels logisch weg:

| Post-Match-Feature | Problem im Live-Betrieb | Lösung im Live-Modell (`LMEI`) |
| :--- | :--- | :--- |
| **`closeness_ratio` & `is_decider_finish`** | Bei `2:2` in einem First-to-11 ist der Stand eng, aber noch kein Krimi. | Ersetzen durch **Current Leverage ($LI$)** und **Expected Remaining Closeness** (wie wahrscheinlich ist ein Decider ab dem aktuellen Stand?). |
| **`survived_match_darts` & `max_comeback_deficit`** | Solange kein Sieger feststeht, weiß man nicht, ob ein Rückstand *aufgeholt* oder Matchdarts *überlebt* wurden. | Ersetzen durch **Active Comeback Tension** (Spieler hat gerade 3+ Legs in Folge aus Rückstand aufgeholt) und **Live Match-Dart Alert** (aktuell 1 Leg vor Sieg + im Finishbereich!). |
| **`crescendo_avg_delta` (Letztes Drittel)** | Man kennt die Gesamtlänge des Spiels noch nicht. | Ersetzen durch **Rolling Momentum (`Letzte 3 Legs Avg` minus `Match-Avg bisher`)**. |
| **Kumulierter `GEI` ($\sum |WP_l - WP_{l-1}|$)** | Wächst mit der Spieldauer – Leg 18 schlägt immer Leg 5. | Normieren als **GEI pro bisherigem Leg** + **Bayesian Shrinkage** in den ersten 3 Legs (zieht frühe Extremwerte sanft Richtung 50, damit ein einzelner 11-Darter in Leg 1 nicht sofort `99/100` auslöst). |

### B. Die 2-Komponenten-Architektur für ein echtes Live-Ranking

Ein gutes Live-Ranking beantwortet eine andere Frage als ein Post-Match-Ranking – nämlich: **„Welches laufende Spiel muss ich JETZT SOFORT einschalten?“**

$$\text{Live Watch-Now Score} = 0{,}45 \cdot \underbrace{\text{Running Quality \& Drama}}_{\text{Was bisher geschah (pro Leg normiert)}} + 0{,}35 \cdot \underbrace{\text{Live Leverage \& Urgency}}_{\text{Was JETZT GERADE auf dem Spiel steht}} + 0{,}20 \cdot \text{Prestige}$$

1. **Komponente 1 – `Running Quality & Drama (0–100)` (kontinuierlich aktualisiert nach jeder Aufnahme):**
   * Laufender Parity-Average, laufende Dual-Double-Leg-Quote, laufende 180er/Leg, laufendes Rolling-Momentum (letzte 3 Legs) und Highlights (9-Darter / 170er / 100+ Clutch-Finishes), gedämpft über einen **Sample-Weight-Faktor** $\alpha = \frac{L}{L + 3}$ in der Frühphase.
2. **Komponente 2 – `Live Leverage & Urgency (0–100)` (der echte Live-Gamechanger!):**
   * **Leg-Leverage ($LI$):** Wie stark verschiebt *genau das laufende Leg* die Match-Siegwahrscheinlichkeit?
     $$LI = |WP(\text{P1 gewinnt aktuelles Leg}) - WP(\text{P2 gewinnt aktuelles Leg})|$$
     Bei `0:0` im First-to-11 ist $LI$ klein; bei `9:9` oder im Entscheidungssatz explodiert $LI$ auf das Maximum!
   * **Echtzeit-Doppel-Alarm:** Stehen gerade **beide Spieler unter 100 Punkten** oder wirft jemand **jetzt gerade auf Matchdarts**? → Sofortiger Urgency-Boost (`+25` Punkte).
   * **Upset-Spannung:** Führt gerade ein klarer Außenseiter gegen einen Top-8-Spieler in der Schlussphase?

### C. Technische Umsetzung für Live-Updates (Stufenplan)

1. **Daten-Feed (Ingestion):**
   * **Profi-Matches (PDC):** Offizieller Live-Feed (Sportradar Push / DartConnect Live-Payloads bei ProTour-Boards) oder Polling alle `3–5 Sekunden` per Python `asyncio`.
   * **Eigene / Online-Liga-Matches:** **Autodarts** oder **Scolia Webhooks** (liefern jeden Dart in Echtzeit kostenlos!).
2. **State-Engine (Latenz `< 5 ms`):**
   * Hält für jedes aktive Match den aktuellen Leg-Zustand (`p1_legs`, `p2_legs`, `score_p1`, `score_p2`, `running_gei`, `last_3_legs_avg`) im Arbeitsspeicher (Python + DuckDB In-Memory / Redis) und berechnet nach jeder Aufnahme den neuen `Live Watch-Now Score`.
3. **Frontend & „Jetzt einschalten!“-Alerts:**
   * In unserem Streamlit-Dashboard direkt über **`@st.fragment(run_every="5s")`** realisierbar (aktualisiert nur die Live-Tabelle alle 5 Sekunden ohne kompletten Page-Reload).
   * Optional: Automatische **Discord-/Telegram-Benachrichtigung**, sobald ein laufendes Spiel `Live Score >= 82` oder `Active Match Darts` erreicht.
