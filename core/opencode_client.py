"""Connexion automatique à OpenCode pour le diagnostic assisté.

L'application lance le binaire OpenCode en mode non interactif (``opencode run``)
avec un prompt métier strictement cadré. L'IA reçoit le contexte de la base
locale (pannes, codes constructeur, pièces compatibles), peut consulter
Internet si l'option est active, puis renvoie un diagnostic structuré en JSON.

Toute panne inconnue est automatiquement ajoutée à la base locale, avec sa
source et sa date de vérification. Chaque analyse est également historisée
dans la table ``diagnostics``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from datetime import date
from pathlib import Path

from core import diagnostic as diag
from core import parts
from core.db import RACINE, definir_parametre, ligne, parametre

AGENT_DEFAUT = "plan"
TIMEOUT_DEFAUT = 240
TITRE_SESSION = "Diagnostic atelier EDPM"

# Schéma imposé à l'IA. Il est aussi rappelé dans le prompt.
SCHEMA_REPONSE = {
    "panne_connue": False,
    "panne_locale_id": None,
    "titre": "Titre court et explicite de la panne",
    "type_panne": "Batterie / BMS | Charge | Contrôleur | Moteur / roulement | Frein | ...",
    "gravite": "Mineure | Majeure | Critique",
    "confiance": 0,
    "symptomes": "Description technique des symptômes",
    "codes_erreur": ["code ou mention constructeur"],
    "causes_probables": [
        {"cause": "...", "probabilite": "Élevée | Moyenne | Faible", "verification": "..."}
    ],
    "procedure_test": [
        {"test": "...", "attendu": "...", "indice": "..."}
    ],
    "solution": "Procédure de réparation détaillée",
    "pieces_conseillees": ["désignation ou référence"],
    "difficulte": "Facile | Moyenne | Difficile",
    "duree_estimee": "ex. 45 min à 1 h 30",
    "cout_estime": "ex. 25 à 80 € de pièces",
    "tags": ["mots-clés"],
    "sources": ["https://..."],
    "recherche_internet": True,
    "resume": "Synthèse en 2 à 4 phrases pour le technicien",
    "avertissements": ["sécurité, pièces à contrôler, limites du diagnostic à distance"],
}


# ---------------------------------------------------------------------------
# Détection et état de la connexion
# ---------------------------------------------------------------------------

def trouver_binaire() -> str | None:
    """Trouve le binaire OpenCode sans configuration manuelle."""
    candidats: list[str] = []
    try:
        configure = (parametre("opencode_bin", "") or "").strip()
        if configure:
            candidats.append(configure)
    except Exception:
        pass
    env = (os.environ.get("OPENCODE_BIN") or "").strip()
    if env:
        candidats.append(env)
    which = shutil.which("opencode")
    if which:
        candidats.append(which)
    candidats.extend(
        [
            str(Path.home() / ".opencode" / "bin" / "opencode"),
            str(Path.home() / ".opencode" / "bin" / "opencode2"),
            "/usr/local/bin/opencode",
            "/usr/bin/opencode",
        ]
    )
    vus: set[str] = set()
    for candidat in candidats:
        chemin = Path(candidat).expanduser()
        cle = str(chemin)
        if cle in vus:
            continue
        vus.add(cle)
        if chemin.is_file() and os.access(chemin, os.X_OK):
            return cle
    return None


def version(binaire: str | None = None) -> str:
    binaire = binaire or trouver_binaire()
    if not binaire:
        return ""
    try:
        resultat = subprocess.run(
            [binaire, "--version"],
            capture_output=True,
            text=True,
            timeout=20,
            cwd=str(RACINE),
        )
        return (resultat.stdout or resultat.stderr or "").strip().splitlines()[0]
    except Exception:
        return ""


def parametres_ia() -> dict:
    def _get(cle: str, defaut: str) -> str:
        try:
            return (parametre(cle, defaut) or defaut).strip()
        except Exception:
            return defaut

    def _bool(cle: str, defaut: bool) -> bool:
        valeur = _get(cle, "1" if defaut else "0").lower()
        return valeur not in ("0", "non", "false", "off", "")

    try:
        timeout = int(float(_get("opencode_timeout", str(TIMEOUT_DEFAUT))))
    except ValueError:
        timeout = TIMEOUT_DEFAUT

    modele = _get("opencode_modele", "")
    if not modele:
        modele = "opencode/big-pickle"

    return {
        "actif": _bool("opencode_actif", True),
        "binaire": _get("opencode_bin", ""),
        "agent": _get("opencode_agent", AGENT_DEFAUT) or AGENT_DEFAUT,
        "modele": modele,
        "timeout": max(30, min(timeout, 900)),
        "internet": _bool("opencode_internet", True),
    }


def etat_connexion() -> dict:
    binaire = trouver_binaire()
    params = parametres_ia()
    if not binaire:
        return {
            "disponible": False,
            "binaire": "",
            "version": "",
            "agent": params["agent"],
            "modele": params["modele"] or "modèle par défaut",
            "message": (
                "OpenCode n'a pas été trouvé. Installez-le ou renseignez le chemin "
                "du binaire dans Paramètres → Assistant IA."
            ),
        }
    return {
        "disponible": True,
        "binaire": binaire,
        "version": version(binaire),
        "agent": params["agent"],
        "modele": params["modele"] or "modèle par défaut",
        "message": "Connexion OpenCode prête.",
    }


# ---------------------------------------------------------------------------
# Contexte local envoyé à l'IA
# ---------------------------------------------------------------------------

def _bloc_pannes(pannes: list[dict]) -> str:
    if not pannes:
        return "Aucune fiche locale pertinente."
    morceaux = []
    for p in pannes:
        causes = p.get("causes") or []
        causes_txt = "; ".join(
            f"{c.get('cause', c) if isinstance(c, dict) else c}" for c in causes[:3]
        )
        morceaux.append(
            f"- [ID {p['id']}] {p.get('marque')} {p.get('modele')} — {p.get('titre')} "
            f"(type: {p.get('type_panne')}, difficulté: {p.get('difficulte')})\n"
            f"  Symptômes: {str(p.get('symptomes') or '')[:400]}\n"
            f"  Causes: {causes_txt[:400]}\n"
            f"  Solution: {str(p.get('solution') or '')[:500]}"
        )
    return "\n".join(morceaux)


def _bloc_codes(codes: list[dict]) -> str:
    if not codes:
        return "Aucun code constructeur connu pour ce véhicule."
    return "\n".join(
        f"- {c.get('marque')} {c.get('modele')} · code {c.get('code')} : "
        f"{c.get('libelle')} — {str(c.get('description') or '')[:220]} "
        f"(action: {str(c.get('action') or '')[:220]})"
        for c in codes[:12]
    )


def _bloc_pieces(pieces: list[dict]) -> str:
    if not pieces:
        return "Aucune pièce compatible référencée."
    return "\n".join(
        f"- {p.get('reference')} · {p.get('designation')} · {p.get('categorie')} · "
        f"{p.get('prix_vente', 0)} € HT · stock {p.get('stock', 0)}"
        for p in pieces[:12]
    )


def construire_contexte(requete: dict) -> dict:
    marque = requete.get("marque") or ""
    modele = requete.get("modele") or ""
    type_panne = requete.get("type_panne") or ""
    code = requete.get("code_erreur") or ""
    symptomes = requete.get("symptomes") or ""

    pannes = diag.pannes_pour_vehicule(marque, modele, limite=8)
    if symptomes:
        mots = [m for m in re.findall(r"[a-zA-ZÀ-ÿ0-9]{4,}", symptomes)][:6]
        for mot in mots:
            for p in diag.rechercher_pannes(texte=mot, limite=4):
                if p["id"] not in {x["id"] for x in pannes}:
                    pannes.append(p)
    pannes = pannes[:10]

    codes = diag.codes_erreur_pour(marque=marque, modele=modele, code=code, limite=12)
    if not codes and code:
        codes = diag.codes_erreur_pour(code=code, limite=12)

    pieces = parts.rechercher_pieces(marque=marque, modele=modele)
    if not pieces:
        pieces = parts.rechercher_pieces(texte=type_panne) if type_panne else []
    pieces = pieces[:12]

    return {
        "pannes": pannes,
        "codes": codes,
        "pieces": pieces,
    }


def construire_prompt(requete: dict, contexte: dict) -> str:
    params = parametres_ia()
    internet = bool(requete.get("recherche_internet", params["internet"]))
    schema = json.dumps(SCHEMA_REPONSE, ensure_ascii=False, indent=2)

    consigne_internet = (
        "La recherche Internet est ACTIVÉE. Utilise DIRECTEMENT les outils `websearch` et "
        "`webfetch` (jamais l'outil `execute`, jamais de code JavaScript) pour vérifier les "
        "codes d'erreur, les pannes connues et les références de pièces. Cite les URL "
        "réellement consultées dans `sources`. N'accède à aucun fichier local. "
        "Si Internet est indisponible, continue avec la base locale et indique-le dans "
        "`avertissements`."
        if internet
        else
        "La recherche Internet est DÉSACTIVÉE. N'utilise AUCUN outil (ni web, ni fichier, "
        "ni shell) : réponds directement à partir de la base locale et de tes connaissances. "
        "Ne cite pas d'URL non consultée."
    )

    return f"""Tu es un technicien expert en réparation de trottinettes électriques, de vélos
électriques (VAE), de gyroroues, d'hoverboards et d'EDPM. Tu diagnostiques à distance,
comme un chef d'atelier expérimenté, et tu proposes une procédure de test puis de réparation.

MISSION
Analyser la description du client et le contexte véhicule, retrouver la panne la plus probable,
puis produire un diagnostic exploitable par un technicien.

RÈGLES IMPORTANTES
1. Utilise d'abord la base locale fournie ci-dessous. Si une fiche correspond, mets
   `panne_connue` à true et `panne_locale_id` à son ID.
2. Si aucune fiche ne correspond, mets `panne_connue` à false et `panne_locale_id` à null.
   La fiche sera automatiquement ajoutée à la base locale par l'application.
3. {consigne_internet}
4. Ne fabrique jamais une référence, un code constructeur ou une URL. En cas de doute,
   baisse `confiance` et ajoute un avertissement.
5. N'accède à aucun fichier local. N'utilise jamais l'outil `execute` ni de code JavaScript.
   Utilise uniquement `websearch`/`webfetch` si la recherche Internet est activée.
   Réponds directement avec le JSON demandé.

SCHÉMA ATTENDU (respecte exactement les noms de champs)
{schema}

CONTEXTE VÉHICULE
{json.dumps(requete, ensure_ascii=False, indent=2)}

BASE LOCALE — FICHES DE PANNES PERTINENTES
{_bloc_pannes(contexte["pannes"])}

BASE LOCALE — CODES D'ERREUR CONSTRUCTEUR
{_bloc_codes(contexte["codes"])}

BASE LOCALE — PIÈCES COMPATIBLES ET STOCK
{_bloc_pieces(contexte["pieces"])}

Consigne finale : le diagnostic doit être concret, hiérarchisé et sûr. Commence par les
causes les plus probables et les vérifications les moins coûteuses. Termine par la solution
de réparation et les pièces à prévoir. Réponds maintenant avec le JSON uniquement.
"""


# ---------------------------------------------------------------------------
# Exécution d'OpenCode
# ---------------------------------------------------------------------------

def _extraire_textes(stdout: str) -> str:
    """Extrait les réponses texte du flux JSONL d'OpenCode."""
    textes: list[str] = []
    erreurs: list[str] = []
    for ligne_brute in (stdout or "").splitlines():
        ligne_brute = ligne_brute.strip()
        if not ligne_brute:
            continue
        try:
            evenement = json.loads(ligne_brute)
        except json.JSONDecodeError:
            continue
        if not isinstance(evenement, dict):
            continue
        if evenement.get("type") == "text":
            texte = (evenement.get("part") or {}).get("text")
            if texte:
                textes.append(texte)
        elif evenement.get("type") in ("error", "step_error"):
            message = evenement.get("message") or (evenement.get("part") or {}).get("message")
            if message:
                erreurs.append(str(message))
    if textes:
        return "\n".join(textes).strip()
    if erreurs:
        return "\n".join(erreurs).strip()
    return (stdout or "").strip()


def _extraire_json(texte: str) -> dict | None:
    """Trouve le premier objet JSON valide dans une réponse éventuellement bavarde."""
    if not texte:
        return None
    nettoye = texte.strip()
    if nettoye.startswith("```"):
        nettoye = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", nettoye)
        nettoye = re.sub(r"\s*```$", "", nettoye).strip()
    decodeur = json.JSONDecoder()
    for position, caractere in enumerate(nettoye):
        if caractere != "{":
            continue
        try:
            objet, _ = decodeur.raw_decode(nettoye[position:])
        except json.JSONDecodeError:
            continue
        if isinstance(objet, dict):
            return objet
    return None


def _extraire_tableau_json(texte: str) -> list | None:
    """Trouve le premier tableau JSON valide dans une réponse."""
    if not texte:
        return None
    nettoye = texte.strip()
    if nettoye.startswith("```"):
        nettoye = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", nettoye)
        nettoye = re.sub(r"\s*```$", "", nettoye).strip()
    decodeur = json.JSONDecoder()
    for position, caractere in enumerate(nettoye):
        if caractere != "[":
            continue
        try:
            objet, _ = decodeur.raw_decode(nettoye[position:])
        except json.JSONDecodeError:
            continue
        if isinstance(objet, list):
            return objet
    return None


def _executer_prompt(prompt: str, params: dict, binaire: str) -> tuple[str, int]:
    commande = [
        binaire,
        "run",
        "--format",
        "json",
        "--agent",
        params["agent"],
        "--title",
        TITRE_SESSION,
    ]
    if params.get("modele"):
        commande.extend(["--model", params["modele"]])
    commande.append(prompt)

    environnement = os.environ.copy()
    environnement.setdefault("NO_COLOR", "1")
    debut = time.monotonic()
    try:
        resultat = subprocess.run(
            commande,
            cwd=str(RACINE),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=params["timeout"],
            env=environnement,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(
            f"OpenCode n'a pas répondu dans les {params['timeout']} secondes. "
            "Augmentez le délai dans les paramètres ou simplifiez la demande."
        ) from exc
    except OSError as exc:
        # Binaire supprimé/déplacé entre la détection et l'exécution, droits
        # insuffisants, etc. : on renvoie une erreur lisible plutôt qu'un crash.
        raise RuntimeError(
            f"Impossible de lancer OpenCode ({binaire}) : {exc}"
        ) from exc
    duree = int((time.monotonic() - debut) * 1000)
    if resultat.returncode != 0:
        detail = (resultat.stderr or "").strip()
        # Cherche un message d'erreur explicite dans le flux JSONL.
        messages_erreur: list[str] = []
        for ligne_brute in (resultat.stdout or "").splitlines():
            try:
                evenement = json.loads(ligne_brute)
            except json.JSONDecodeError:
                continue
            if evenement.get("type") in ("error", "step_error"):
                msg = evenement.get("message") or (evenement.get("error") or {}).get("message")
                if msg:
                    messages_erreur.append(str(msg))
        if messages_erreur:
            detail = " | ".join(messages_erreur)
        if "free-limit" in detail or "Free usage limit" in detail:
            raise RuntimeError(
                "Limite d'usage du modèle gratuit atteinte. Réessayez plus tard, "
                "ou configurez un autre modèle (ex. opencode/big-pickle, nvidia/...) "
                "dans Paramètres → Assistant IA."
            )
        raise RuntimeError(
            f"OpenCode a renvoyé une erreur (code {resultat.returncode}). {detail[:500]}"
        )
    return _extraire_textes(resultat.stdout), duree


# ---------------------------------------------------------------------------
# Analyse et enregistrement
# ---------------------------------------------------------------------------

def _normaliser_reponse(brut: dict, requete: dict, texte: str) -> dict:
    """Complète les champs manquants et convertit les listes en texte propre."""
    reponse = dict(brut or {})
    reponse.setdefault("titre", "Diagnostic OpenCode")
    reponse.setdefault("type_panne", requete.get("type_panne") or "À qualifier")
    reponse.setdefault("gravite", "Majeure")
    reponse.setdefault("confiance", 50)
    reponse.setdefault("symptomes", requete.get("symptomes") or "")
    reponse.setdefault("codes_erreur", [])
    reponse.setdefault("causes_probables", [])
    reponse.setdefault("procedure_test", [])
    reponse.setdefault("solution", "")
    reponse.setdefault("pieces_conseillees", [])
    reponse.setdefault("difficulte", "Moyenne")
    reponse.setdefault("duree_estimee", "")
    reponse.setdefault("cout_estime", "")
    reponse.setdefault("tags", [])
    reponse.setdefault("sources", [])
    reponse.setdefault("resume", reponse.get("solution") or texte[:600])
    reponse.setdefault("avertissements", [])
    reponse["recherche_internet"] = bool(reponse.get("recherche_internet", requete.get("recherche_internet", True)))
    if not isinstance(reponse.get("causes_probables"), list):
        reponse["causes_probables"] = []
    if not isinstance(reponse.get("procedure_test"), list):
        reponse["procedure_test"] = []
    if not isinstance(reponse.get("pieces_conseillees"), list):
        reponse["pieces_conseillees"] = [str(reponse.get("pieces_conseillees"))]
    if not isinstance(reponse.get("sources"), list):
        reponse["sources"] = [str(reponse.get("sources"))]
    try:
        confiance = float(reponse.get("confiance") or 0)
        if 0 < confiance <= 1:
            confiance *= 100
        reponse["confiance"] = max(0, min(100, int(round(confiance))))
    except (TypeError, ValueError):
        reponse["confiance"] = 50
    return reponse


def _reponse_de_secours(texte: str, requete: dict) -> dict:
    """Si l'IA n'a pas renvoyé de JSON, on garde une fiche à qualifier."""
    premiere_ligne = next(
        (l.strip(" #*-") for l in (texte or "").splitlines() if l.strip(" #*-")),
        "Panne à qualifier",
    )
    return _normaliser_reponse(
        {
            "panne_connue": False,
            "panne_locale_id": None,
            "titre": premiere_ligne[:140],
            "type_panne": requete.get("type_panne") or "À qualifier",
            "gravite": "Majeure",
            "confiance": 35,
            "symptomes": requete.get("symptomes") or "",
            "solution": texte.strip(),
            "resume": texte.strip()[:800],
            "avertissements": [
                "Réponse non structurée : fiche créée automatiquement à vérifier par le technicien."
            ],
            "sources": [],
        },
        requete,
        texte,
    )


def analyser_et_enregistrer(
    requete: dict,
    *,
    ordre_id: int | None = None,
    vehicule_id: int | None = None,
) -> dict:
    """Lance OpenCode, structure la réponse et enrichit la base locale.

    Retourne un dictionnaire contenant ``reponse``, ``panne_id``, ``panne_creee``,
    ``diagnostic_id``, ``duree_ms`` et éventuellement ``erreur``.
    """
    params = parametres_ia()
    binaire = trouver_binaire()
    if not params["actif"]:
        return {"erreur": "L'assistant IA est désactivé dans les paramètres."}
    if not binaire:
        return {
            "erreur": (
                "OpenCode est introuvable. Renseignez le chemin du binaire dans "
                "Paramètres → Assistant IA, ou installez OpenCode."
            )
        }

    requete = dict(requete or {})
    requete.setdefault("recherche_internet", params["internet"])
    contexte = construire_contexte(requete)
    prompt = construire_prompt(requete, contexte)

    try:
        texte, duree_ms = _executer_prompt(prompt, params, binaire)
    except (TimeoutError, RuntimeError) as exc:
        return {"erreur": str(exc)}

    brut = _extraire_json(texte)
    if brut is None:
        reponse = _reponse_de_secours(texte, requete)
        parse_ok = False
    else:
        reponse = _normaliser_reponse(brut, requete, texte)
        parse_ok = True

    marque = requete.get("marque") or "Toutes marques"
    modele = requete.get("modele") or "Tous modèles"

    panne_id: int | None = None
    panne_creee = False

    id_local = reponse.get("panne_locale_id")
    if reponse.get("panne_connue") and id_local:
        try:
            id_local = int(id_local)
        except (TypeError, ValueError):
            id_local = 0
        if id_local and ligne("SELECT id FROM pannes WHERE id = ?", (id_local,)):
            panne_id = id_local

    if not panne_id:
        donnees_panne = {
            "marque": marque,
            "modele": modele,
            "type_panne": reponse.get("type_panne"),
            "titre": reponse.get("titre"),
            "symptomes": reponse.get("symptomes") or requete.get("symptomes"),
            "codes_erreur": reponse.get("codes_erreur"),
            "causes_probables": reponse.get("causes_probables"),
            "procedure_test": reponse.get("procedure_test"),
            "solution": reponse.get("solution"),
            "pieces_conseillees": reponse.get("pieces_conseillees"),
            "difficulte": reponse.get("difficulte"),
            "duree_estimee": reponse.get("duree_estimee"),
            "cout_estime": reponse.get("cout_estime"),
            "tags": reponse.get("tags"),
        }
        source = "OpenCode"
        if reponse.get("sources"):
            source += " — " + ", ".join(str(s) for s in reponse["sources"][:3])
        panne_id, panne_creee = diag.enregistrer_panne(
            donnees_panne, source=source, verifie_le=date.today().isoformat()
        )

    resultat = reponse.get("resume") or reponse.get("solution") or reponse.get("titre") or ""
    diagnostic_id = diag.enregistrer_diagnostic(
        ordre_id=ordre_id,
        vehicule_id=vehicule_id,
        panne_id=panne_id,
        marque=marque,
        modele=modele,
        type_panne=reponse.get("type_panne") or "",
        reponses={"requete": requete, "reponse": reponse, "texte_brut": texte},
        resultat=resultat,
        origine="opencode",
        ia_modele=params.get("modele") or "défaut",
        sources=reponse.get("sources"),
        confiance=reponse.get("confiance"),
        nouvelle_panne=panne_creee,
        duree_ms=duree_ms,
    )

    return {
        "reponse": reponse,
        "panne_id": panne_id,
        "panne_creee": panne_creee,
        "diagnostic_id": diagnostic_id,
        "duree_ms": duree_ms,
        "texte": texte,
        "parse_ok": parse_ok,
        "contexte": contexte,
        "binaire": binaire,
        "agent": params["agent"],
        "modele": params.get("modele") or "défaut",
    }


def tester_connexion() -> dict:
    """Test rapide de la connexion (binaire + version, sans appel facturé)."""
    binaire = trouver_binaire()
    if not binaire:
        return {"ok": False, "message": "Binaire OpenCode introuvable."}
    v = version(binaire)
    if not v:
        return {"ok": False, "message": f"Le binaire {binaire} ne répond pas à --version."}
    return {"ok": True, "message": f"OpenCode détecté : {v} ({binaire})"}


# ---------------------------------------------------------------------------
# Mise à jour automatique / manuelle de la base de pannes
# ---------------------------------------------------------------------------

def mettre_a_jour_base_pannes(
    marques: list[str] | None = None,
    inclure_vae: bool = True,
    limite: int = 15,
) -> dict:
    """Demande à OpenCode de chercher sur le net de nouvelles pannes et solutions.

    Les pannes renvoyées sont dédupliquées et ajoutées automatiquement à la
    base locale. Retourne un résumé {total, crees, existants, erreurs, duree_ms}.
    """
    params = parametres_ia()
    binaire = trouver_binaire()
    if not params["actif"]:
        return {"erreur": "L'assistant IA est désactivé dans les paramètres."}
    if not binaire:
        return {"erreur": "OpenCode est introuvable."}

    if not marques:
        marques = [
            "Xiaomi", "Ninebot", "Niu", "Dualtron", "Kaabo", "Oxelo",
            "Bosch", "Shimano", "Bafang", "Toutes marques",
        ]
    if not inclure_vae:
        marques = [m for m in marques if m not in ("Bosch", "Shimano", "Bafang")]

    schema_panne = {
        "marque": "Marque de l'engin",
        "modele": "Modèle ou famille",
        "type_panne": "Batterie / BMS | Charge | Contrôleur | Capteur Hall | Moteur / roulement | Écran / tableau de bord | Connectivité / Bluetooth | Frein | Frein électrique | Pneu / roue | Direction / potence | Béquille / structure | Suspension | Éclairage | Accélérateur | Coupure / connectique",
        "titre": "Titre court et explicite",
        "symptomes": "Symptômes observables",
        "codes_erreur": ["codes constructeur si connus"],
        "causes_probables": [{"cause": "...", "probabilite": "Élevée|Moyenne|Faible", "verification": "..."}],
        "procedure_test": [{"test": "...", "attendu": "...", "indice": "..."}],
        "solution": "Procédure de réparation",
        "pieces_conseillees": ["désignations de pièces"],
        "difficulte": "Facile|Moyenne|Difficile",
        "duree_estimee": "ex. 1 à 2 h",
        "cout_estime": "ex. 30 à 120 €",
        "tags": ["mots-clés"],
        "sources": ["https://..."],
    }

    prompt = f"""Tu es un technicien expert en trottinettes électriques et vélos électriques (VAE).

MISSION
Rechercher sur Internet des pannes fréquentes, récentes ou peu documentées pour les
marques suivantes : {", ".join(marques)}.

Pour chaque panne trouvée, propose une fiche technique exploitable par un atelier :
symptômes, causes probables, procédure de test, solution, pièces à prévoir.

RÈGLES
1. Utilise DIRECTEMENT les outils `websearch` et `webfetch` (jamais `execute`, jamais de code)
   pour trouver des sources fiables (forums atelier, documentations constructeur, guides).
2. Ne fabrique jamais de référence, de code ou d'URL. Cite les URL réellement consultées.
3. Retourne UNIQUEMENT un tableau JSON valide, sans texte avant/après, sans balises
   Markdown. Chaque élément respecte le schéma ci-dessous.
4. Produis au plus {limite} fiches, variées par marque et par type de panne.
   Évite les doublons évidents (même titre + même marque).
5. N'accède à aucun fichier local. Réponds directement avec le JSON.

SCHÉMA D'UNE FICHE
{json.dumps(schema_panne, ensure_ascii=False, indent=2)}

Réponds maintenant avec le tableau JSON uniquement.
"""

    try:
        texte, duree_ms = _executer_prompt(prompt, params, binaire)
    except (TimeoutError, RuntimeError) as exc:
        return {"erreur": str(exc)}

    tableau = _extraire_tableau_json(texte)
    if not tableau:
        return {"erreur": "Réponse non structurée (pas de tableau JSON).", "texte": texte[:2000]}

    crees = 0
    existants = 0
    erreurs: list[str] = []
    for item in tableau:
        if not isinstance(item, dict):
            continue
        try:
            _, cree = diag.enregistrer_panne(
                item, source="OpenCode — mise à jour web", verifie_le=date.today().isoformat()
            )
            if cree:
                crees += 1
            else:
                existants += 1
        except Exception as exc:
            erreurs.append(str(exc))

    try:
        definir_parametre("derniere_maj_pannes", date.today().isoformat())
    except Exception:
        pass

    return {
        "total": len(tableau),
        "crees": crees,
        "existants": existants,
        "erreurs": erreurs,
        "duree_ms": duree_ms,
    }
