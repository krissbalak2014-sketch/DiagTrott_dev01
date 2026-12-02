"""Journal des erreurs de l'application (traçabilité)."""

from __future__ import annotations

import traceback
from datetime import datetime

from core.db import executer, lignes


def log_erreur(source: str, message: str, details: str = "", contexte: str = "") -> int:
    """Enregistre une erreur dans la base locale."""
    try:
        return int(
            executer(
                "INSERT INTO erreurs (date, source, message, details, contexte) VALUES (?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), source, message[:500],
                 details[:4000], contexte[:500]),
            )
        )
    except Exception:
        return 0


def erreurs_recentes(limite: int = 50) -> list[dict]:
    try:
        limite = max(0, int(limite))
    except (TypeError, ValueError):
        limite = 50
    return lignes(
        "SELECT * FROM erreurs ORDER BY id DESC LIMIT ?", (limite,)
    )


def effacer_erreurs() -> None:
    executer("DELETE FROM erreurs")
