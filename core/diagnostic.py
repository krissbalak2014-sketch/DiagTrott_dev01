"""Recherche locale des pannes, codes d'erreur et diagnostics.

Ce module sert de socle commun au diagnostic guidé et à l'assistant OpenCode.
Il centralise la lecture de la base de connaissances et l'enregistrement des
pannes inconnues, afin que l'IA enrichisse réellement la base locale.
"""

from __future__ import annotations

import json
from datetime import date

from core.db import executer, ligne, lignes
from core.parts import normaliser


# ---------------------------------------------------------------------------
# Lecture de la base de connaissances
# ---------------------------------------------------------------------------

def _json_ou_defaut(valeur, defaut):
    if valeur is None or valeur == "":
        return defaut
    if isinstance(valeur, (list, dict)):
        return valeur
    try:
        return json.loads(valeur)
    except (TypeError, ValueError):
        return defaut


def panne_complete(panne: dict | None) -> dict | None:
    """Ajoute les champs JSON décodés (causes, procédure, tags)."""
    if not panne:
        return None
    resultat = dict(panne)
    resultat["causes"] = _json_ou_defaut(panne.get("causes_probables"), [])
    resultat["procedure"] = _json_ou_defaut(panne.get("procedure_test"), [])
    resultat["tags_liste"] = [
        t.strip() for t in str(panne.get("tags") or "").split(",") if t.strip()
    ]
    return resultat


def rechercher_pannes(
    marque: str = "",
    modele: str = "",
    type_panne: str = "",
    texte: str = "",
    limite: int = 100,
) -> list[dict]:
    """Recherche multi-critères dans la base de pannes.

    Le filtrage est fait en Python après normalisation (minuscules, sans
    accents) : SQLite ne compare que l'ASCII, donc « Redémarrage » et
    « redemarrage » ne se retrouvaient pas. La base de pannes est petite,
    le coût reste négligeable.
    """
    marque_n = normaliser(marque)
    modele_n = normaliser(modele)
    type_n = normaliser(type_panne)
    texte_n = normaliser(texte)
    try:
        maximum = max(0, int(limite))
    except (TypeError, ValueError):
        maximum = 100
    if maximum == 0:
        return []

    champs_texte = (
        "titre", "symptomes", "codes_erreur", "tags", "solution",
        "pieces_conseillees",
    )
    resultats: list[dict] = []
    for p in lignes("SELECT * FROM pannes ORDER BY marque, modele, type_panne, titre"):
        if marque_n:
            m = normaliser(p.get("marque"))
            if marque_n not in m and m != "toutes marques":
                continue
        if modele_n:
            mo = normaliser(p.get("modele"))
            if modele_n not in mo and mo not in ("", "tous modeles"):
                continue
        if type_n and normaliser(p.get("type_panne")) != type_n:
            continue
        if texte_n and not any(
            texte_n in normaliser(p.get(champ)) for champ in champs_texte
        ):
            continue
        resultats.append(panne_complete(p))
        if len(resultats) >= maximum:
            break
    return resultats


def pannes_pour_vehicule(marque: str, modele: str, limite: int = 8) -> list[dict]:
    """Pannes les plus pertinentes pour un véhicule donné.

    Priorité : modèle exact, puis même marque, puis fiches génériques.
    """
    tous = lignes("SELECT * FROM pannes")
    m_marque, m_modele = normaliser(marque), normaliser(modele)
    scores: list[tuple[int, dict]] = []
    for p in tous:
        p_marque, p_modele = normaliser(p.get("marque")), normaliser(p.get("modele"))
        score = 4
        if p_marque in ("toutes marques", "toutes"):
            score = 2
        elif m_marque and p_marque == m_marque:
            score = 1
        elif m_marque and m_marque in p_marque:
            score = 2
        if m_modele and p_modele == m_modele:
            score = 0
        elif m_modele and m_modele in p_modele:
            score = min(score, 1)
        elif p_modele in ("tous modeles", "tous modèles", ""):
            score = min(score, 2)
        elif m_modele and p_modele and p_modele not in m_modele and m_modele not in p_modele:
            score += 2
        scores.append((score, p))
    scores.sort(key=lambda x: (x[0], normaliser(x[1].get("titre"))))
    return [panne_complete(p) for _, p in scores[:limite]]


def codes_erreur_pour(
    marque: str = "",
    modele: str = "",
    code: str = "",
    texte: str = "",
    limite: int = 200,
) -> list[dict]:
    conditions: list[str] = []
    params: list = []
    if marque:
        conditions.append("marque LIKE ?")
        params.append(f"%{marque}%")
    if modele:
        conditions.append("(modele LIKE ? OR modele IS NULL OR modele = '')")
        params.append(f"%{modele}%")
    if code:
        conditions.append("code LIKE ?")
        params.append(f"%{code}%")
    if texte:
        motif = f"%{texte}%"
        conditions.append("(libelle LIKE ? OR description LIKE ? OR action LIKE ?)")
        params.extend([motif] * 3)
    sql = "SELECT * FROM codes_erreur"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY marque, modele, code LIMIT ?"
    params.append(int(limite))
    return lignes(sql, tuple(params))


def marques_codes() -> list[str]:
    return [r["marque"] for r in lignes("SELECT DISTINCT marque FROM codes_erreur ORDER BY marque")]


def modeles_codes(marque: str = "") -> list[str]:
    if marque:
        return [
            r["modele"]
            for r in lignes(
                "SELECT DISTINCT modele FROM codes_erreur WHERE marque = ? ORDER BY modele",
                (marque,),
            )
            if r["modele"]
        ]
    return [
        r["modele"]
        for r in lignes("SELECT DISTINCT modele FROM codes_erreur ORDER BY modele")
        if r["modele"]
    ]


# ---------------------------------------------------------------------------
# Enregistrement des pannes (idempotent)
# ---------------------------------------------------------------------------

def trouver_doublon(marque: str, modele: str, titre: str) -> dict | None:
    """Cherche une fiche identique ou très proche pour éviter les doublons."""
    titre_n = normaliser(titre)
    if not titre_n:
        return None
    candidats = lignes(
        "SELECT * FROM pannes WHERE marque LIKE ? AND (modele LIKE ? OR modele IS NULL OR modele = '')",
        (f"%{marque}%", f"%{modele}%"),
    )
    for p in candidats:
        p_titre = normaliser(p.get("titre"))
        if p_titre == titre_n or (len(titre_n) > 12 and (titre_n in p_titre or p_titre in titre_n)):
            return p
    return None


def _chaine(valeur, defaut: str = "") -> str:
    """Convertit une valeur quelconque en texte nettoyé.

    Les réponses de l'IA ne respectent pas toujours le schéma : un champ peut
    arriver sous forme de liste, de nombre ou de dict. On ne doit jamais
    supposer qu'il s'agit d'une chaîne (``.strip()`` planterait).
    """
    if valeur is None:
        return defaut
    if isinstance(valeur, (list, dict)):
        valeur = json.dumps(valeur, ensure_ascii=False)
    texte = str(valeur).strip()
    return texte or defaut


def _texte(valeur) -> str:
    """Texte destiné à une colonne TEXT (listes/dicts sérialisés en JSON)."""
    if isinstance(valeur, (list, dict)):
        return json.dumps(valeur, ensure_ascii=False)
    return _chaine(valeur)


def _liste_texte(valeur) -> str:
    """Liste rendue sous forme de texte séparé par des virgules."""
    if isinstance(valeur, (list, tuple)):
        return ", ".join(
            _chaine(x) for x in valeur if _chaine(x)
        )
    return _chaine(valeur)


def enregistrer_panne(donnees: dict, source: str = "OpenCode", verifie_le: str | None = None) -> tuple[int, bool]:
    """Insère une panne si elle n'existe pas déjà.

    Retourne (id, créée). Les listes/dicts sont sérialisés en JSON.
    """
    donnees = donnees or {}
    marque = _chaine(donnees.get("marque"), "Toutes marques")
    modele = _chaine(donnees.get("modele"), "Tous modèles")
    titre = _chaine(donnees.get("titre"), "Panne à qualifier")
    existante = trouver_doublon(marque, modele, titre)
    if existante:
        return int(existante["id"]), False

    panne_id = executer(
        """INSERT INTO pannes
           (marque, modele, type_panne, titre, symptomes, codes_erreur,
            causes_probables, procedure_test, solution, pieces_conseillees,
            difficulte, duree_estimee, cout_estime, tags, source, verifie_le)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            marque,
            modele,
            _chaine(donnees.get("type_panne"), "À qualifier"),
            titre,
            _texte(donnees.get("symptomes")),
            _liste_texte(donnees.get("codes_erreur")),
            _texte(donnees.get("causes_probables") or donnees.get("causes") or []),
            _texte(donnees.get("procedure_test") or donnees.get("procedure") or []),
            _texte(donnees.get("solution")),
            _liste_texte(donnees.get("pieces_conseillees")),
            _chaine(donnees.get("difficulte"), "Moyenne"),
            _chaine(donnees.get("duree_estimee")),
            _chaine(donnees.get("cout_estime")),
            _liste_texte(donnees.get("tags")),
            source,
            verifie_le or date.today().isoformat(),
        ),
    )
    return int(panne_id), True


def mettre_a_jour_panne(panne_id: int, donnees: dict) -> bool:
    """Met à jour une fiche existante (édition manuelle).

    Retourne ``False`` si la fiche n'existe plus (supprimée entre-temps).
    """
    donnees = donnees or {}
    if not ligne("SELECT 1 FROM pannes WHERE id = ?", (panne_id,)):
        return False
    executer(
        """UPDATE pannes SET marque=?, modele=?, type_panne=?, titre=?, symptomes=?,
           codes_erreur=?, causes_probables=?, procedure_test=?, solution=?,
           pieces_conseillees=?, difficulte=?, duree_estimee=?, cout_estime=?, tags=?,
           source=?, verifie_le=? WHERE id=?""",
        (
            _chaine(donnees.get("marque")), _chaine(donnees.get("modele")),
            _chaine(donnees.get("type_panne")), _chaine(donnees.get("titre")),
            _texte(donnees.get("symptomes")),
            _liste_texte(donnees.get("codes_erreur")),
            _texte(donnees.get("causes_probables") or []),
            _texte(donnees.get("procedure_test") or []),
            _texte(donnees.get("solution")),
            _liste_texte(donnees.get("pieces_conseillees")),
            _chaine(donnees.get("difficulte")), _chaine(donnees.get("duree_estimee")),
            _chaine(donnees.get("cout_estime")), _liste_texte(donnees.get("tags")),
            _chaine(donnees.get("source")), _chaine(donnees.get("verifie_le")),
            panne_id,
        ),
    )
    return True


# ---------------------------------------------------------------------------
# Diagnostics (guidés ou IA)
# ---------------------------------------------------------------------------

def enregistrer_diagnostic(
    *,
    ordre_id: int | None,
    vehicule_id: int | None,
    panne_id: int | None,
    marque: str,
    modele: str,
    type_panne: str,
    reponses,
    resultat: str,
    origine: str = "local",
    ia_modele: str = "",
    sources=None,
    confiance: int | None = None,
    nouvelle_panne: bool = False,
    duree_ms: int | None = None,
) -> int:
    def _json(valeur) -> str:
        return json.dumps(valeur, ensure_ascii=False) if not isinstance(valeur, str) else valeur

    return int(
        executer(
            """INSERT INTO diagnostics
               (ordre_id, vehicule_id, panne_id, marque, modele, type_panne,
                reponses, resultat, origine, ia_modele, sources, confiance,
                nouvelle_panne, duree_ms)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                ordre_id, vehicule_id, panne_id, marque, modele, type_panne,
                _json(reponses), resultat, origine, ia_modele,
                _json(sources or []), confiance, 1 if nouvelle_panne else 0, duree_ms,
            ),
        )
    )


def diagnostics_recents(limite: int = 20, origine: str = "") -> list[dict]:
    sql = """SELECT d.*, o.numero AS ordre_numero, v.marque AS v_marque, v.modele AS v_modele
             FROM diagnostics d
             LEFT JOIN ordres o ON o.id = d.ordre_id
             LEFT JOIN vehicules v ON v.id = d.vehicule_id"""
    params: list = []
    if origine:
        sql += " WHERE d.origine = ?"
        params.append(origine)
    sql += " ORDER BY d.id DESC LIMIT ?"
    params.append(int(limite))
    return lignes(sql, tuple(params))


def statistiques() -> dict:
    pannes = ligne("SELECT COUNT(*) AS n FROM pannes")["n"]
    codes = ligne("SELECT COUNT(*) AS n FROM codes_erreur")["n"]
    ia = ligne("SELECT COUNT(*) AS n FROM diagnostics WHERE origine = 'opencode'")["n"]
    nouvelles = ligne("SELECT COUNT(*) AS n FROM pannes WHERE source LIKE 'OpenCode%'")["n"]
    return {"pannes": pannes, "codes": codes, "diagnostics_ia": ia, "pannes_ia": nouvelles}
