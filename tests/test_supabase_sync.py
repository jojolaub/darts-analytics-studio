"""Unit-Tests fuer die Supabase-Sync-Transformationen (ohne Netzwerkzugriff)."""

from __future__ import annotations

from datetime import date

import polars as pl
import pytest

from darts_stats.supabase_sync import (
    SupabaseConfig,
    build_match_upsert_payload,
    build_player_upsert_payload,
)


def test_supabase_config_from_env_missing_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        SupabaseConfig.from_env()


def test_build_player_and_match_upsert_payload() -> None:
    players_df = pl.DataFrame(
        {
            "player_id": ["p_littler", "p_humphries"],
            "name": ["Luke Littler", "Luke Humphries"],
            "country": ["ENG", "ENG"],
            "source": ["open_data", "open_data"],
        }
    )
    player_payload = build_player_upsert_payload(players_df)
    assert len(player_payload) == 2
    assert player_payload[0]["external_id"] == "p_littler"
    assert player_payload[0]["is_bot"] is False

    matches_df = pl.DataFrame(
        {
            "match_id": ["m_001"],
            "match_date": [date(2026, 12, 28)],
            "tournament": ["World Championship"],
            "stage": ["Final"],
            "is_televised": [True],
            "format_legs": [13],
            "player1_id": ["p_littler"],
            "player1_name": ["Luke Littler"],
            "player2_id": ["p_humphries"],
            "player2_name": ["Luke Humphries"],
            "player1_legs": [7],
            "player2_legs": [5],
            "player1_avg": [104.2],
            "player2_avg": [101.8],
            "winner_id": ["p_littler"],
            "data_source": ["calibrated_pdc_sim"],
        }
    )
    uuid_map = {
        "p_littler": "11111111-1111-1111-1111-111111111111",
        "p_humphries": "22222222-2222-2222-2222-222222222222",
    }
    match_payload = build_match_upsert_payload(matches_df, uuid_map)
    assert len(match_payload) == 1
    assert match_payload[0]["target_legs"] == 7
    assert match_payload[0]["status"] == "completed"
    assert match_payload[0]["winner_id"] == uuid_map["p_littler"]
