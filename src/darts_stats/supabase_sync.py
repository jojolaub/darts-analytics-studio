"""Bidirektionale PostgREST-Synchronisation zwischen lokaler DuckDB und Supabase.

Nutzt ausschließlich die Python-Standardbibliothek (`urllib.request`, `json`) plus
die bestehenden Projekt-Dependencies (`duckdb`, `polars`), sodass keine zusätzlichen
Pakete erforderlich sind. Alle Upserts sind ueber `external_id` idempotent.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl

from darts_stats.db import get_connection, query_pl


@dataclass(frozen=True)
class SupabaseConfig:
    """Verbindungskonfiguration fuer Supabase PostgREST."""

    url: str
    service_or_anon_key: str

    @classmethod
    def from_env(cls) -> SupabaseConfig:
        url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
        key = (
            os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
            or os.environ.get("SUPABASE_ANON_KEY", "").strip()
        )
        if not url or not key:
            raise ValueError(
                "SUPABASE_URL und SUPABASE_SERVICE_ROLE_KEY (oder SUPABASE_ANON_KEY) "
                "muessen als Umgebungsvariablen gesetzt sein."
            )
        return cls(url=url, service_or_anon_key=key)


class SupabaseRestClient:
    """Minimaler, typisierter PostgREST-Client fuer Batch-Upserts und Abfragen."""

    def __init__(self, config: SupabaseConfig, timeout_seconds: float = 30.0) -> None:
        self.config = config
        self.timeout_seconds = timeout_seconds

    def _headers(self, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.config.service_or_anon_key,
            "Authorization": f"Bearer {self.config.service_or_anon_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def upsert_rows(
        self,
        table: str,
        rows: list[dict[str, Any]],
        on_conflict: str = "external_id",
        batch_size: int = 500,
    ) -> list[dict[str, Any]]:
        """Idempotenter Batch-Upsert via PostgREST `resolution=merge-duplicates`."""
        if not rows:
            return []
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")

        inserted: list[dict[str, Any]] = []
        query = urllib.parse.urlencode({"on_conflict": on_conflict})
        endpoint = f"{self.config.url}/rest/v1/{table}?{query}"

        for start in range(0, len(rows), batch_size):
            chunk = rows[start : start + batch_size]
            payload = json.dumps(chunk, default=str).encode("utf-8")
            req = urllib.request.Request(
                endpoint,
                data=payload,
                headers=self._headers(prefer="resolution=merge-duplicates,return=representation"),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = resp.read().decode("utf-8")
                if body:
                    inserted.extend(json.loads(body))
        return inserted

    def select_rows(
        self,
        table: str,
        select: str = "*",
        filters: dict[str, str] | None = None,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        """Liest Zeilen aus einer Tabelle oder Analytics-View (z. B. `v_player_advanced_stats`)."""
        params: dict[str, str] = {"select": select, "limit": str(limit)}
        if filters:
            params.update(filters)
        endpoint = f"{self.config.url}/rest/v1/{table}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(endpoint, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else []


def build_player_upsert_payload(players_df: pl.DataFrame) -> list[dict[str, Any]]:
    """Transformiert Silver-Players aus DuckDB in das Supabase-Zielschema."""
    rows: list[dict[str, Any]] = []
    for row in players_df.iter_rows(named=True):
        rows.append(
            {
                "external_id": str(row["player_id"]),
                "name": str(row["name"]),
                "country": row.get("country"),
                "is_bot": False,
                "source": str(row.get("source") or "duckdb_sync"),
            }
        )
    return rows


def build_match_upsert_payload(
    matches_df: pl.DataFrame,
    player_uuid_map: dict[str, str],
) -> list[dict[str, Any]]:
    """Transformiert Silver-Matches unter Aufloesung der Spieler-UUIDs."""
    rows: list[dict[str, Any]] = []
    for row in matches_df.iter_rows(named=True):
        p1_uuid = player_uuid_map.get(str(row["player1_id"]))
        p2_uuid = player_uuid_map.get(str(row["player2_id"]))
        winner_uuid = player_uuid_map.get(str(row["winner_id"]))
        if not p1_uuid or not p2_uuid or p1_uuid == p2_uuid:
            continue
        p1_legs = int(row["player1_legs"])
        p2_legs = int(row["player2_legs"])
        target_legs = max(p1_legs, p2_legs, 1)
        rows.append(
            {
                "external_id": str(row["match_id"]),
                "match_date": str(row["match_date"]),
                "tournament": str(row["tournament"]),
                "stage": str(row.get("stage") or "unknown"),
                "is_televised": bool(row.get("is_televised", False)),
                "game_mode": "501",
                "out_rule": "double_out",
                "target_legs": target_legs,
                "format_legs": row.get("format_legs"),
                "status": "completed",
                "player1_id": p1_uuid,
                "player2_id": p2_uuid,
                "player1_legs": p1_legs,
                "player2_legs": p2_legs,
                "player1_avg": float(row["player1_avg"]),
                "player2_avg": float(row["player2_avg"]),
                "winner_id": winner_uuid,
                "data_source": str(row.get("data_source") or "duckdb_sync"),
            }
        )
    return rows


def sync_duckdb_to_supabase(
    client: SupabaseRestClient,
    db_path: Path | str | None = None,
    match_limit: int = 200,
) -> dict[str, int]:
    """Synchronisiert Players und Matches aus lokaler DuckDB nach Supabase."""
    con = get_connection(db_path=db_path, read_only=True)
    try:
        matches_df = query_pl(
            con,
            f"""
            SELECT match_id, match_date, tournament, stage, is_televised, format_legs,
                   player1_id, player1_name, player2_id, player2_name,
                   player1_legs, player2_legs, player1_avg, player2_avg, winner_id, data_source
            FROM matches
            ORDER BY match_date DESC
            LIMIT {int(match_limit)}
            """,
        )
    finally:
        con.close()

    if matches_df.is_empty():
        return {"players": 0, "matches": 0}

    p1 = matches_df.select(
        pl.col("player1_id").alias("player_id"),
        pl.col("player1_name").alias("name"),
    )
    p2 = matches_df.select(
        pl.col("player2_id").alias("player_id"),
        pl.col("player2_name").alias("name"),
    )
    players_df = pl.concat([p1, p2]).unique(subset=["player_id"]).with_columns(
        pl.lit(None).cast(pl.Utf8).alias("country"),
        pl.lit("duckdb_sync").alias("source"),
    )

    player_rows = build_player_upsert_payload(players_df)
    upserted_players = client.upsert_rows("players", player_rows)
    player_uuid_map = {
        str(r["external_id"]): str(r["id"])
        for r in upserted_players
        if r.get("external_id") and r.get("id")
    }

    match_rows = build_match_upsert_payload(matches_df, player_uuid_map)
    upserted_matches = client.upsert_rows("matches", match_rows)

    return {"players": len(upserted_players), "matches": len(upserted_matches)}


if __name__ == "__main__":
    cfg = SupabaseConfig.from_env()
    rest_client = SupabaseRestClient(cfg)
    counts = sync_duckdb_to_supabase(rest_client)
    print(f"Supabase sync complete: {counts}")
