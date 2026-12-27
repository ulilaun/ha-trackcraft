"""Auswahl aus `GET /plan`. „Heute“ ist der Tag aus der Antwort, nicht die Uhr von Home Assistant."""

from datetime import date
from typing import Any


def next_unit(plan: dict[str, Any]) -> dict[str, Any] | None:
    """Früheste offene Einheit ab heute; erledigte und ausgelassene zählen nicht."""
    units = (u for u in plan["units"] if u["status"] == "planned" and u["date"] >= plan["today"])
    return min(units, key=lambda u: u["date"], default=None)


def next_goal(plan: dict[str, Any]) -> dict[str, Any] | None:
    """Nächstes Ziel ab heute."""
    return min((g for g in plan["goals"] if g["date"] >= plan["today"]), key=lambda g: g["date"], default=None)


def days_until(plan: dict[str, Any], day: str) -> int:
    """Tage von heute bis zu diesem Tag."""
    return (date.fromisoformat(day) - date.fromisoformat(plan["today"])).days


def planned_minutes(unit: dict[str, Any]) -> int | None:
    """Geplante Dauer; eine Einheit nur mit Zielbelastung kann ohne sein."""
    return unit["load"].get("minutes") or unit.get("duration_min")
