"""Zentrale Pfad- und Konfigurationsdefinitionen fuer die Darts-Analytics-Pipeline."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"

RAW_DIR = DATA_DIR / "01_raw"
OPEN_DATA_DIR = RAW_DIR / "darts-analytics-open-data" / "data"
CALIBRATED_VISITS_DIR = RAW_DIR / "calibrated_visits"
CUSTOM_IMPORT_DIR = RAW_DIR / "custom_imports"

SILVER_DIR = DATA_DIR / "02_silver"
GOLD_DIR = DATA_DIR / "03_gold"
DB_PATH = DATA_DIR / "darts.duckdb"


def ensure_directories() -> None:
    """Erstellt alle Medallion-Ordner, falls sie noch nicht existieren."""
    for path in (
        RAW_DIR,
        CALIBRATED_VISITS_DIR,
        CUSTOM_IMPORT_DIR,
        SILVER_DIR,
        GOLD_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
