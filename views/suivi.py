"""Suivi client : statut d'une réparation par code de suivi."""
import streamlit as st

from core import ui
from core.db import ligne

ui.entete("Suivi d'une réparation", "Le client suit l'avancement de son dossier.")

code = st.text_input("Code de suivi ou numéro d'ordre", placeholder="SUIVI-… ou OR-2026-0001")
if code:
    o = ligne(
        """SELECT o.*, c.prenom AS client_prenom, v.marque, v.modele
           FROM ordres o
           LEFT JOIN clients c ON c.id = o.client_id
           LEFT JOIN vehicules v ON v.id = o.vehicule_id
           WHERE o.code_suivi = ? OR o.numero = ?""",
        (code.strip(), code.strip()),
    )
    if not o:
        st.error("Aucun dossier ne correspond à ce code.")
    else:
        st.markdown(f"### Dossier {o['numero']} &nbsp; {ui.badge(o['statut'])}", unsafe_allow_html=True)
        st.markdown(
            f"Véhicule : **{o.get('marque') or ''} {o.get('modele') or ''}**  \n"
            f"Client : **{(o.get('client_prenom') or 'Client')}**"
        )
        etapes = [
            "Reçu", "Diagnostic", "Devis envoyé", "Devis accepté",
            "En attente pièce", "En réparation", "En cours", "Terminé", "Restitué",
        ]
        actuel = o["statut"]
        indice = etapes.index(actuel) if actuel in etapes else -1
        if indice < 0:
            # Dossier clôturé hors du parcours normal : l'étape courante
            # n'existe pas, afficher une frise vide serait trompeur.
            st.warning(f"Dossier {actuel.lower()}.")
        else:
            for i, etape in enumerate(etapes):
                if i < indice:
                    st.markdown(f"✅ {etape}")
                elif i == indice:
                    st.markdown(f"🔄 **{etape}** — en cours")
                else:
                    st.markdown(f"⬜ {etape}")
        st.markdown("---")
        st.markdown(
            f"- Déposé le **{ui.date_fr(o.get('date_reception'))}**\n"
            f"- Restitution prévue le **{ui.date_fr(o.get('date_prevue'))}**\n"
            f"- Clôturé le **{ui.date_fr(o.get('date_cloture'))}**"
        )
        if actuel in ("Terminé", "Restitué"):
            st.success("Votre véhicule est prêt. Merci de présenter ce code au retrait.")
