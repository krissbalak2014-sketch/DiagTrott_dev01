"""Constantes métier et petits composants d'interface partagés."""

from __future__ import annotations

import re
from datetime import date, datetime

import streamlit as st

from core.db import parametre
from core import i18n

STATUTS = [
    "Reçu",
    "Diagnostic",
    "Devis envoyé",
    "Devis accepté",
    "En attente pièce",
    "En réparation",
    "En cours",
    "Terminé",
    "Restitué",
    "Non réparable",
    "Annulé",
]

STATUTS_ACTIFS = [
    "Reçu", "Diagnostic", "Devis envoyé", "Devis accepté",
    "En attente pièce", "En réparation", "En cours",
]

COULEURS_STATUT = {
    "Reçu": "#38bdf8",
    "Diagnostic": "#a78bfa",
    "Devis envoyé": "#f59e0b",
    "Devis accepté": "#22d3ee",
    "En attente pièce": "#fb923c",
    "En réparation": "#facc15",
    "En cours": "#facc15",
    "Terminé": "#34d399",
    "Restitué": "#10b981",
    "Non réparable": "#f87171",
    "Annulé": "#94a3b8",
    "Brouillon": "#94a3b8",
    "Envoyé": "#f59e0b",
    "Accepté": "#34d399",
    "Refusé": "#f87171",
    "Payée": "#10b981",
    "Payé": "#10b981",
    "Partiel": "#fb923c",
    "Prévu": "#38bdf8",
    "Confirmé": "#34d399",
    "Honoré": "#94a3b8",
    "Absent": "#f87171",
    "Annulé (RDV)": "#94a3b8",
}

PRIORITES = ["Basse", "Normale", "Haute", "Urgente"]

STATUTS_RDV = ["Prévu", "Confirmé", "Honoré", "Absent", "Annulé"]

TYPES_ENGIN = [
    "Trottinette",
    "Gyroroue",
    "Hoverboard",
    "Vélo électrique (VAE)",
    "Scooter électrique",
    "Autre EDPM",
]

TYPES_PANNE = [
    "Batterie / BMS",
    "Charge",
    "Contrôleur",
    "Capteur Hall",
    "Moteur / roulement",
    "Écran / tableau de bord",
    "Connectivité / Bluetooth",
    "Frein",
    "Frein électrique",
    "Pneu / roue",
    "Direction / potence",
    "Béquille / structure",
    "Suspension",
    "Éclairage",
    "Accélérateur",
    "Coupure / connectique",
]

ACCESSOIRES_DEPOT = ["Chargeur", "Clé", "Antivol", "Casque", "Sacoche", "Téléphone (support)"]

ETATS_ENTREE = [
    "Bon état général",
    "Rayures / traces d'usage",
    "Carrosserie abîmée",
    "Garde-boue fissuré",
    "Pneu usé",
    "Frein faible",
    "Écran fissuré",
    "Oxydation / traces d'eau",
]

# Barème indicatif du bonus réparation QualiRépar (à vérifier chaque année).
BONUS_QUALIREPAR = {
    "Trottinette": 15.0,
    "Gyroroue": 15.0,
    "Hoverboard": 15.0,
    "Vélo électrique (VAE)": 15.0,  # 30 € si réparation ≥ 120 € TTC
}


DEVISES = [
    ("EUR", "€"), ("USD", "$"), ("GBP", "£"), ("CHF", "CHF"),
    ("MAD", "DH"), ("TND", "DT"), ("DZD", "DA"), ("XOF", "CFA"),
    ("CAD", "CA$"), ("AUD", "A$"),
]

# Pays → devise par défaut
PAYS_DEVISE = {
    "Algérie": ("DZD", "DA"),
    "Maroc": ("MAD", "DH"),
    "Tunisie": ("TND", "DT"),
    "France": ("EUR", "€"),
    "Espagne": ("EUR", "€"),
    "Belgique": ("EUR", "€"),
    "Suisse": ("CHF", "CHF"),
    "Allemagne": ("EUR", "€"),
}

PAYS = list(PAYS_DEVISE.keys())


def symbole_devise() -> str:
    code = parametre("devise", "EUR")
    for c, s in DEVISES:
        if c == code:
            return s
    return parametre("symbole_devise", "€")


def euros(valeur: float | int | None) -> str:
    return argent(valeur)


def argent(valeur: float | int | str | None) -> str:
    try:
        nombre = float(valeur or 0)
    except (TypeError, ValueError):
        nombre = 0.0
    symbole = symbole_devise()
    texte = f"{nombre:,.2f}".replace(",", " ").replace(".", ",")
    return f"{texte} {symbole}"


def date_fr(valeur: str | date | datetime | None, avec_heure: bool = False) -> str:
    if valeur is None or valeur == "":
        return "—"
    if isinstance(valeur, datetime):
        return valeur.strftime("%d/%m/%Y %H:%M" if avec_heure else "%d/%m/%Y")
    if isinstance(valeur, date):
        return valeur.strftime("%d/%m/%Y")
    texte = str(valeur).strip()
    if not texte:
        return "—"
    brut = texte.replace("T", " ")
    a_heure = bool(re.search(r"\d{1,2}:\d{2}", brut))
    try:
        if a_heure:
            return datetime.fromisoformat(brut[:16]).strftime("%d/%m/%Y %H:%M")
        return date.fromisoformat(brut[:10]).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        # Une date ISO invalide ne doit pas s'afficher telle quelle dans un
        # tableau ; les libellés libres (« inconnue ») restent visibles.
        if re.match(r"^\d{4}-\d{1,2}-\d{1,2}", brut):
            return "—"
        return texte


def badge(statut: str | None) -> str:
    statut = statut or "—"
    couleur = COULEURS_STATUT.get(statut, "#94a3b8")
    return (
        f'<span class="badge" style="background:{couleur}1f;color:{couleur};'
        f'border:1px solid {couleur}55">{statut}</span>'
    )


def kpi(label: str, valeur: str, aide: str = "", icone: str = "") -> str:
    return (
        f'<div class="kpi"><div class="kpi-top">{icone} {label}</div>'
        f'<div class="kpi-val">{valeur}</div>'
        f'<div class="kpi-aide">{aide}</div></div>'
    )


def entete(titre: str, sous_titre: str = "") -> None:
    # Affiche les confirmations mémorisées avant ce rendu (un st.success suivi
    # d'un st.rerun ne serait jamais visible par l'utilisateur).
    afficher_flash()
    st.markdown(f"## {titre}")
    if sous_titre:
        st.caption(sous_titre)


def flash(message: str) -> None:
    """Mémorise une confirmation puis relance le rendu pour rafraîchir la page.

    Sans cela, ``st.success(...)`` suivi de ``st.rerun()`` disparaît avant
    d'être affiché : l'utilisateur ne sait pas si son action a réussi.
    """
    st.session_state.setdefault("_messages_flash", []).append(str(message))
    st.rerun()


def afficher_flash() -> None:
    """Affiche et vide les confirmations en attente."""
    for message in st.session_state.pop("_messages_flash", []):
        st.success(message)


def injecter_css() -> None:
    st.markdown(
        """
<style>
  .block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1250px;}
  h1, h2, h3 {letter-spacing: -0.02em;}
  div[data-testid="stMetric"] {
      background: #ffffff08; border: 1px solid #ffffff14; border-radius: 14px;
      padding: 14px 16px;
  }
  .kpi {
      background: linear-gradient(160deg, #ffffff0d, #ffffff04);
      border: 1px solid #ffffff17; border-radius: 16px; padding: 16px 18px;
      min-height: 104px;
  }
  /* Grille adaptative : les cartes passent à la ligne sur écran étroit au
     lieu de comprimer le texte jusqu'à le couper lettre par lettre. */
  .kpi-grille {
      display: grid; gap: 12px; margin-bottom: .5rem;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  }
  .kpi-grille .kpi {min-height: auto; min-width: 0;}
  .kpi-top {font-size: .82rem; color: #9fb0c7; text-transform: uppercase; letter-spacing: .06em;}
  .kpi-val {font-size: 1.7rem; font-weight: 700; margin-top: 6px; color: #f8fafc; overflow-wrap: anywhere;}
  .kpi-aide {font-size: .78rem; color: #7f92ab; margin-top: 4px;}
  .badge {
      display: inline-block; padding: 2px 10px; border-radius: 999px;
      font-size: .78rem; font-weight: 600; white-space: nowrap;
  }
  .carte-piece {
      background: #ffffff06; border: 1px solid #ffffff14; border-radius: 16px;
      padding: 12px; height: 100%;
  }
  .carte-piece img {width: 100%; border-radius: 10px; display: block;}
  .piece-titre {font-weight: 650; margin: 8px 0 2px; font-size: .95rem;}
  .piece-ref {font-family: ui-monospace, monospace; color: #7dd3fc; font-size: .78rem;}
  .piece-prix {font-weight: 700; color: #f8fafc;}
  .piece-compat {color: #94a3b8; font-size: .76rem;}
  .pill {
      display:inline-block; padding:1px 8px; border-radius:999px; background:#38bdf81a;
      color:#7dd3fc; font-size:.72rem; margin:2px 3px 0 0;
  }
  .stTabs [data-baseweb="tab"] {padding-top: 4px;}
  div[data-testid="stSidebar"] {background: #0b1220;}
</style>
        """,
        unsafe_allow_html=True,
    )
    if i18n.est_arabe():
        st.markdown(
            """<style>
  body, .block-container, [data-testid="stSidebar"] {direction: rtl; text-align: right;}
  .stTabs [data-baseweb="tab"] {direction: rtl;}
</style>""",
            unsafe_allow_html=True,
        )


def libelle_client(client: dict | None) -> str:
    client = client or {}
    nom = f"{client.get('prenom') or ''} {client.get('nom') or ''}".strip()
    if client.get("societe"):
        nom = f"{client['societe']} — {nom}" if nom else client["societe"]
    if client.get("telephone"):
        nom += f" ({client['telephone']})"
    if nom:
        return nom
    identifiant = client.get("id")
    return f"Client #{identifiant}" if identifiant is not None else "Client inconnu"


def libelle_vehicule(vehicule: dict | None) -> str:
    vehicule = vehicule or {}
    base = " ".join(
        x for x in (vehicule.get("marque"), vehicule.get("modele")) if x
    ) or "Véhicule"
    if vehicule.get("numero_serie"):
        base += f" · {vehicule['numero_serie']}"
    return base
