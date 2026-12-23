# Darts Advanced Analytics (Phase 1 & 2)

Lokales Analytics-Projekt fuer fortgeschrittene Darts-Statistiken (ueber Average & Doppelquote hinaus) auf Basis von **Python, DuckDB, Polars und Parquet** in einer sauberen Medallion-Architektur (`01_raw` -> `02_silver` -> `03_gold`).

Die langfristige Daten- und Metrikstrategie findest du in [darts_stats_analyse.md](darts_stats_analyse.md).

## Architektur

```text
data/
├── 01_raw/
│   ├── darts-analytics-open-data/   # Echte PDC Open-Data-CSVs (Darts Nightly)
│   ├── calibrated_visits/           # Auf echten 2026-PDC-Daten kalibrierte Stufe-1/2-Logs
│   └── custom_imports/              # Drop-in-Ordner fuer eigene echte Match-/Visit-CSVs
├── 02_silver/                       # Normalisierte Parquet-Tabellen
├── 03_gold/                         # Berechnete Metrik-Outputs (Parquet & CSV)
└── darts.duckdb                     # Lokale DuckDB-Datenbank
```

## Implementierte Metriken

1. **Echte PDC Open-Data-Auswertungen** (`open_data_insights.py`): Clutch- vs. Normal-Double-Delta, Doppel-Ziel-Profile (`D16`, `D20`, `DB`, ...), empirische Checkout-Kurven (`2..170`).
2. **Stufe 1 – Gegner Over-/Underperformance** (`opponent_effect.py`): Leg-gewichteter Quotient aus Gegner-Match-Average gegen Spieler A vs. dessen Baseline-Average (ohne Selbst-Leakage).
3. **Stufe 2 – Functional Doppelquote** (`functional_double.py`): Abschlussquote pro Aufnahme mit Doppelchance im Vergleich zur klassischen Dart-Doppelquote.
4. **Stufe 2 – Checkout-Quote unter Druck** (`pressure_checkout.py`): Aufgeschluesselt nach Gegner-Restscore (`<= 50`, `< 60`, `60–99`, `100–170`, `> 170`) und Deciding Legs.
5. **Stufe 2 – Punish-Checkout nach vergebenen Gegner-Doppeln** (`punish_missed_double.py`): Misst, wie eiskalt ein Spieler checkt, direkt nachdem der Gegner in der vorherigen Aufnahme auf Doppel geworfen und verfehlt hat – inkl. **Punish Score (0–100)** gewichtet mit echten PDC `checkout-by-score`-Erwartungswerten.

## Schnellstart in VS Code

```powershell
# 1. Pipeline ausfuehren (Raw -> Silver -> Gold + Zusammenfassung)
uv run python -m darts_stats.pipeline

# 2. Interaktives Dark-Blue Dashboard lokal im Browser starten
uv run streamlit run app/dashboard.py

# 3. Unit-Tests ausfuehren
uv run pytest
```
