"""Recherche de pièces, compatibilités et gestion des photos."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from core.db import RACINE, executer, ligne, lignes

DOSSIER_IMAGES = RACINE / "data" / "images" / "pieces"
EXTENSIONS_OK = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

# Types de pièces proposés dans l'interface (la base reste ouverte).
CATEGORIES = [
    "Batterie",
    "Charge",
    "Contrôleur",
    "Écran",
    "Moteur",
    "Pneu",
    "Frein",
    "Commande",
    "Structure",
    "Éclairage",
    "Divers",
]

# Correspondance type de panne → catégories de pièces à proposer.
PANNES_VERS_CATEGORIES = {
    "Batterie / BMS": ["Batterie"],
    "Charge": ["Charge"],
    "Contrôleur": ["Contrôleur"],
    "Capteur Hall": ["Moteur"],
    "Moteur / roulement": ["Moteur"],
    "Écran / tableau de bord": ["Écran"],
    "Connectivité / Bluetooth": ["Écran"],
    "Frein": ["Frein"],
    "Frein électrique": ["Frein", "Commande"],
    "Pneu / roue": ["Pneu"],
    "Direction / potence": ["Structure"],
    "Béquille / structure": ["Structure"],
    "Suspension": ["Structure"],
    "Éclairage": ["Éclairage"],
    "Accélérateur": ["Commande"],
    "Coupure / connectique": ["Divers", "Contrôleur"],
}


def normaliser(texte: str | None) -> str:
    """Minuscules sans accents, pour une recherche tolérante."""
    if not texte:
        return ""
    texte = unicodedata.normalize("NFKD", str(texte))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return texte.lower().strip()


def toutes_les_pieces(actives: bool = True) -> list[dict]:
    sql = "SELECT * FROM pieces"
    if actives:
        sql += " WHERE actif = 1"
    sql += " ORDER BY categorie, designation"
    return lignes(sql)


def compatibilites_piece(piece_id: int) -> list[dict]:
    return lignes(
        "SELECT * FROM compatibilites WHERE piece_id = ? ORDER BY marque, modele",
        (piece_id,),
    )


def _charger_compatibilites() -> dict[int, list[dict]]:
    resultat: dict[int, list[dict]] = {}
    vus: set[tuple] = set()
    for c in lignes("SELECT * FROM compatibilites ORDER BY marque, modele"):
        # La contrainte UNIQUE de SQLite ne déduplique pas les colonnes NULL
        # (année min/max) : on ignore ici les doublons stricts éventuels.
        cle = (c["piece_id"], c["marque"], c["modele"], c.get("annee_min"), c.get("annee_max"))
        if cle in vus:
            continue
        vus.add(cle)
        resultat.setdefault(c["piece_id"], []).append(c)
    return resultat


def _correspond_modele(compat: list[dict], marque: str, modele: str) -> int | None:
    """Retourne un score (0 exact, 1 générique) ou None si incompatible."""
    if not marque and not modele:
        return 0
    m_marque, m_modele = normaliser(marque), normaliser(modele)
    meilleur = None
    for c in compat:
        c_marque, c_modele = normaliser(c["marque"]), normaliser(c["modele"])
        marque_ok = not m_marque or c_marque == m_marque or c_marque in ("toutes marques", "toutes")
        modele_ok = not m_modele or c_modele == m_modele or c_modele in ("tous modeles", "tous")
        if marque_ok and modele_ok:
            score = 0 if (not m_marque or c_marque == m_marque) and (not m_modele or c_modele == m_modele) else 1
            if meilleur is None or score < meilleur:
                meilleur = score
    return meilleur


def rechercher_pieces(
    texte: str = "",
    categorie: str = "",
    marque: str = "",
    modele: str = "",
    reference: str = "",
    en_stock: bool = False,
) -> list[dict]:
    """Recherche multi-critères avec score de compatibilité.

    - texte : recherche libre (désignation, référence, équivalences, notes)
    - categorie : type de pièce
    - marque / modele : ne garde que les pièces compatibles
    - reference : recherche ciblée sur la référence
    - en_stock : masque les pièces à 0
    """
    compat = _charger_compatibilites()
    terme = normaliser(texte)
    ref_terme = normaliser(reference)
    cat_terme = normaliser(categorie)
    resultats = []

    for p in toutes_les_pieces():
        if cat_terme and normaliser(p["categorie"]) != cat_terme:
            continue
        if en_stock and (p["stock"] or 0) <= 0:
            continue
        if ref_terme and ref_terme not in normaliser(p["reference"]):
            continue

        score = _correspond_modele(compat.get(p["id"], []), marque, modele)
        if score is None:
            continue

        if terme:
            champs = " ".join(
                str(p.get(k) or "")
                for k in ("reference", "designation", "categorie", "compatibilite", "equivalences", "fournisseur")
            )
            notes = " ".join(str(c.get("note") or "") for c in compat.get(p["id"], []))
            modeles = " ".join(
                f"{c['marque']} {c['modele']}" for c in compat.get(p["id"], [])
            )
            if terme not in normaliser(f"{champs} {notes} {modeles}"):
                continue

        enrichie = dict(p)
        enrichie["compatibilites"] = compat.get(p["id"], [])
        enrichie["score"] = score
        resultats.append(enrichie)

    resultats.sort(key=lambda x: (x["score"], normaliser(x["designation"])))
    return resultats


def modeles_disponibles() -> list[tuple[str, str]]:
    """Marques/modèles connus (compatibilités + véhicules de la base)."""
    paires: set[tuple[str, str]] = set()
    for c in lignes("SELECT DISTINCT marque, modele FROM compatibilites"):
        if not c["marque"]:
            continue
        if normaliser(c["marque"]) not in ("toutes marques", "toutes"):
            paires.add((c["marque"], c["modele"] or "Tous modèles"))
    for v in lignes("SELECT DISTINCT marque, modele FROM vehicules"):
        if v["marque"]:
            paires.add((v["marque"], v["modele"] or "Tous modèles"))
    return sorted(paires, key=lambda x: (normaliser(x[0]), normaliser(x[1])))


def marques_disponibles() -> list[str]:
    marques = {m for m, _ in modeles_disponibles()}
    return sorted(marques, key=normaliser)


def pieces_pour_panne(marque: str, modele: str, type_panne: str) -> list[dict]:
    """Pièces compatibles avec le véhicule, limitées aux catégories utiles."""
    categories = PANNES_VERS_CATEGORIES.get(type_panne, [])
    resultat: list[dict] = []
    for categorie in categories:
        for p in rechercher_pieces(categorie=categorie, marque=marque, modele=modele):
            if p["id"] not in {r["id"] for r in resultat}:
                resultat.append(p)
    return resultat[:6]


def chemin_image(piece: dict | None) -> str | None:
    """Chemin local ou URL de la photo/illustration d'une pièce."""
    if not piece:
        return None
    photo_url = (piece.get("photo_url") or "").strip()
    if photo_url.startswith(("http://", "https://")):
        return photo_url
    image = (piece.get("image") or "").strip()
    if image.startswith(("http://", "https://")):
        return image
    if image:
        chemin = DOSSIER_IMAGES / image
        if chemin.exists():
            return str(chemin)
    # Illustration de secours selon la catégorie
    categorie = piece.get("categorie") or "Divers"
    from core.seed_data import IMAGE_PAR_CATEGORIE

    secours = DOSSIER_IMAGES / IMAGE_PAR_CATEGORIE.get(categorie, "divers.svg")
    return str(secours) if secours.exists() else None


def image_data_uri(piece: dict | None) -> str | None:
    """Retourne une data-URI affichable dans un bloc HTML (SVG ou photo)."""
    import base64
    import mimetypes

    chemin = chemin_image(piece)
    if not chemin:
        return None
    if chemin.startswith(("http://", "https://")):
        return chemin
    p = Path(chemin)
    if not p.exists():
        return None
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"


def enregistrer_photo(piece_id: int, nom_fichier: str, contenu: bytes) -> str:
    """Enregistre une photo réelle uploadée et met à jour la pièce."""
    extension = Path(nom_fichier).suffix.lower()
    if extension not in EXTENSIONS_OK:
        raise ValueError("Format d'image non pris en charge (jpg, png, webp, gif).")
    DOSSIER_IMAGES.mkdir(parents=True, exist_ok=True)
    nom = f"piece_{piece_id}{extension}"
    (DOSSIER_IMAGES / nom).write_bytes(contenu)
    executer("UPDATE pieces SET image = ? WHERE id = ?", (nom, piece_id))
    return nom


def reference_existe(reference: str, sauf_id: int | None = None) -> bool:
    if sauf_id:
        return ligne("SELECT id FROM pieces WHERE reference = ? AND id <> ?", (reference, sauf_id)) is not None
    return ligne("SELECT id FROM pieces WHERE reference = ?", (reference,)) is not None


def reecrire_compatibilites(piece_id: int, lignes_compat: list[tuple[str, str, str]]) -> None:
    """Remplace les compatibilités d'une pièce (marque, modèle, note)."""
    executer("DELETE FROM compatibilites WHERE piece_id = ?", (piece_id,))
    for marque, modele, note in lignes_compat:
        if not marque or not modele:
            continue
        executer(
            "INSERT OR IGNORE INTO compatibilites (piece_id, marque, modele, note) VALUES (?,?,?,?)",
            (piece_id, marque.strip(), modele.strip(), (note or "").strip()),
        )


def extraire_references(texte: str) -> list[str]:
    """Extrait des références plausibles d'un texte libre (ex: 'M365 1S Pro 2')."""
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9._/-]{2,}", texte or "")
