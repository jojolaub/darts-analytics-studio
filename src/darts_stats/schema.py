"""Ziel-Datenmodell (Pydantic) fuer Stufe 1 (Match), Stufe 2 (Leg/Visit) und Vorbereitung Stufe 3/4."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class PlayerRecord(BaseModel):
    player_id: str
    name: str
    country: str | None = None
    source: str = "open_data"


class MatchRecord(BaseModel):
    match_id: str
    match_date: date
    tournament: str
    stage: str = "unknown"
    is_televised: bool = False
    format_legs: int | None = None
    player1_id: str
    player1_name: str
    player2_id: str
    player2_name: str
    player1_legs: int
    player2_legs: int
    player1_avg: float
    player2_avg: float
    winner_id: str
    data_source: str = "calibrated_pdc_sim"


class LegRecord(BaseModel):
    leg_id: str
    match_id: str
    leg_number: int
    starter_id: str
    winner_id: str
    is_deciding_leg: bool = False
    darts_thrown_winner: int
    data_source: str = "calibrated_pdc_sim"


class VisitRecord(BaseModel):
    """Stufe-2-Kerntabelle: Jede 3-Dart-Aufnahme mit vollem Spielkontext."""

    visit_id: str
    match_id: str
    leg_id: str
    leg_number: int
    visit_number: int = Field(ge=1, description="Chronologische Aufnahme-Nummer im Leg (1, 2, 3, ...)")
    player_id: str
    opponent_id: str
    score_before: int = Field(ge=2, le=501)
    points: int = Field(ge=0, le=180)
    score_after: int = Field(ge=0, le=501)
    opp_score_before: int = Field(ge=2, le=501)
    darts_used: int = Field(ge=1, le=3)
    double_attempts: int = Field(ge=0, le=3)
    is_checkout: bool = False
    is_bust: bool = False
    is_deciding_leg: bool = False
    opp_missed_double_prev_visit: bool = Field(
        default=False,
        description="True, wenn der Gegner direkt in der vorherigen Aufnahme >= 1 Dart auf Doppel verworfen hat.",
    )
    opp_double_attempts_prev_visit: int = Field(
        default=0,
        ge=0,
        le=3,
        description="Anzahl vergebener Doppel-Darts des Gegners in der unmittelbar vorherigen Aufnahme.",
    )
    data_source: str = "calibrated_pdc_sim"


class DartRecord(BaseModel):
    """Vorbereitetes Schema fuer Stufe 3 (Dart-by-Dart) und Stufe 4 (Koordinaten in mm)."""

    dart_id: str
    visit_id: str
    dart_in_visit: Literal[1, 2, 3]
    target_segment: str | None = None
    hit_segment: str
    multiplier: Literal[0, 1, 2, 3]
    value: int = Field(ge=0, le=25)
    is_double_attempt: bool = False
    is_checkout_dart: bool = False
    x_mm: float | None = None
    y_mm: float | None = None
