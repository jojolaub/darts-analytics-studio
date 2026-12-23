"""Gemeinsame Filter-Hilfsfunktionen fuer Turnier-Kategorie und Gegner-Weltrangliste."""

from __future__ import annotations


def tournament_where_clause(tournament_scope: str = "all", alias: str = "") -> str:
    """Gibt eine SQL-Bedingung (ohne fuehrendes WHERE) fuer den Turnier-Filter zurueck."""
    prefix = f"{alias}." if alias else ""
    scope = tournament_scope.lower()
    if scope == "majors":
        return f"{prefix}is_major = TRUE"
    if scope == "tv":
        return f"{prefix}is_televised = TRUE"
    if scope == "floor":
        return f"{prefix}is_televised = FALSE"
    return "1 = 1"


def visit_scope_where(
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    alias: str = "",
) -> str:
    """Kombinierte SQL-WHERE-Bedingung fuer visits (Turnier-Scope + Gegner-Weltrangliste)."""
    prefix = f"{alias}." if alias else ""
    clauses = [tournament_where_clause(tournament_scope, alias=alias)]
    if max_opp_rank is not None:
        clauses.append(f"{prefix}opponent_rank <= {int(max_opp_rank)}")
    return " AND ".join(clauses)
