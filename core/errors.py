"""Journal des erreurs de l'application (traçabilité)."""

from __future__ import annotations

from datetime import datetime

from core.db import executer, lignes

# Nombre d'erreurs conservées : au-delà, les plus anciennes sont purgées pour
# que le journal ne grossisse pas indéfiniment sur une installation durable.
MAX_ERREURS = 1000


def _texte(valeur, limite: int) -> str:
    """Convertit n'importe quelle valeur en texte borné (None inclus)."""
    return str(valeur if valeur is not None else "")[:limite]


def log_erreur(source: str, message: str, details: str = "", contexte: str = "") -> int:
    """Enregistre une erreur dans la base locale.

    Ne lève jamais : le journal ne doit pas masquer l'erreur d'origine. Les
    valeurs ``None`` sont acceptées (l'excepthook peut transmettre une
    exception sans message).
    """
    try:
        erreur_id = int(
            executer(
                "INSERT INTO erreurs (date, source, message, details, contexte) VALUES (?,?,?,?,?)",
                (
                    datetime.now().isoformat(timespec="seconds"),
                    _texte(source, 200),
                    _texte(message, 500),
                    _texte(details, 4000),
                    _texte(contexte, 500),
                ),
            )
        )
    except Exception:
        return 0
    # Purge opportuniste : l'insertion d'une erreur reste une opération rare.
    try:
        executer(
            "DELETE FROM erreurs WHERE id NOT IN "
            "(SELECT id FROM erreurs ORDER BY id DESC LIMIT ?)",
            (MAX_ERREURS,),
        )
    except Exception:
        pass
    return erreur_id


def erreurs_recentes(limite: int = 50) -> list[dict]:
    try:
        limite = max(0, int(limite))
    except (TypeError, ValueError):
        limite = 50
    try:
        return lignes("SELECT * FROM erreurs ORDER BY id DESC LIMIT ?", (limite,))
    except Exception:
        # Table absente (base ancienne) : l'écran Paramètres reste utilisable.
        return []


def effacer_erreurs() -> None:
    try:
        executer("DELETE FROM erreurs")
    except Exception:
        pass
