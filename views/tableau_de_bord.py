"""Tableau de bord : indicateurs, kanban atelier et alertes."""

from datetime import date

import streamlit as st

from core import repo, ui
from core.db import lignes, parametre
from core.pdf import calculer_document

ui.entete(
    "Tableau de bord",
    "Vue d'ensemble de l'atelier, du chiffre d'affaires et des alertes du jour.",
)

if parametre("auto_maj_pannes", "0") == "1":
    dernier = parametre("derniere_maj_pannes", "")
    a_mettre_a_jour = True
    if dernier:
        try:
            a_mettre_a_jour = (date.today() - date.fromisoformat(dernier)).days >= 7
        except ValueError:
            a_mettre_a_jour = True
    if a_mettre_a_jour:
        st.warning(
            "La base de pannes n'a pas été mise à jour depuis plus de 7 jours. "
            "Lancez la mise à jour depuis Paramètres → Données."
        )

ordres = repo.ordres_tous()
actifs = [o for o in ordres if o["statut"] in ui.STATUTS_ACTIFS]
attente_piece = [o for o in actifs if o["statut"] == "En attente pièce"]
alertes = repo.alertes_stock()
# Un rendez-vous annulé ne doit ni compter dans l'indicateur ni s'afficher
# dans la journée (il reste visible dans le planning pour le replanifier).
rdv_jour = [r for r in repo.rendez_vous_jour() if r.get("statut") != "Annulé"]

debut_mois = date.today().replace(day=1).isoformat()
factures = lignes(
    "SELECT * FROM documents WHERE type = 'facture' AND date >= ? "
    "AND statut NOT IN ('Brouillon', 'Annulé')",
    (debut_mois,),
)
ca_mois = 0.0
encaisse_mois = 0.0
for f in factures:
    totaux = calculer_document(f, repo.lignes_document(f["id"]))
    ca_mois += totaux["total_ttc"]
    # L'acompte est un règlement déjà encaissé, au même titre que « payé ».
    encaisse_mois += min(totaux["acompte"] + totaux["paye"], totaux["total_ttc"])

devis_attente = lignes(
    "SELECT * FROM documents WHERE type = 'devis' AND statut IN ('Brouillon','Envoyé')"
)

cartons = [
    ui.kpi("Réparations actives", str(len(actifs)), f"{len(ordres)} dossiers au total", "🧰"),
    ui.kpi("En attente pièce", str(len(attente_piece)), "à relancer fournisseur", "📦"),
    ui.kpi("CA facturé (mois)", ui.euros(ca_mois), f"{len(factures)} facture(s)", "💶"),
    ui.kpi("Encaissé (mois)", ui.euros(encaisse_mois), "paiements enregistrés", "✅"),
    ui.kpi("Alertes stock", str(len(alertes)), "pièces sous le seuil", "⚠️"),
    ui.kpi("RDV aujourd'hui", str(len(rdv_jour)), date.today().strftime("%d/%m/%Y"), "🗓️"),
]
st.markdown(
    '<div class="kpi-grille">' + "".join(cartons) + "</div>",
    unsafe_allow_html=True,
)

st.write("")

st.markdown("### Atelier en cours")
st.caption("Cliquez sur « Ouvrir » pour accéder directement au dossier.")

# Quatre colonnes maximum par ligne : au-delà, les cartes deviennent trop
# étroites sur un écran de portable et le texte se coupe lettre par lettre.
for debut in range(0, len(ui.STATUTS_ACTIFS), 4):
    statuts_ligne = ui.STATUTS_ACTIFS[debut:debut + 4]
    colonnes = st.columns(len(statuts_ligne))
    for colonne, statut in zip(colonnes, statuts_ligne):
        with colonne:
            lot = [o for o in actifs if o["statut"] == statut]
            st.markdown(
                f"<div style='font-size:.8rem;color:#9fb0c7;text-transform:uppercase;"
                f"letter-spacing:.05em;margin-bottom:6px'>{statut} · {len(lot)}</div>",
                unsafe_allow_html=True,
            )
            for o in lot[:6]:
                client = " ".join(x for x in (o.get("client_prenom"), o.get("client_nom")) if x) or o.get("client_societe") or "—"
                vehicule = " ".join(x for x in (o.get("marque"), o.get("modele")) if x) or "Véhicule"
                st.markdown(
                    f"""<div style="background:#ffffff08;border:1px solid #ffffff14;border-radius:10px;
                    padding:8px 10px;margin-bottom:6px">
                    <div style="font-size:.78rem;color:#7dd3fc">{o['numero']}</div>
                    <div style="font-size:.82rem;font-weight:600">{vehicule}</div>
                    <div style="font-size:.75rem;color:#94a3b8">{client}</div>
                    <div style="font-size:.7rem;color:#64748b">{ui.date_fr(o.get('date_reception'))} · {o.get('priorite')}</div>
                    </div>""",
                    unsafe_allow_html=True,
                )
                if st.button("Ouvrir", key=f"kanban_{o['id']}", use_container_width=True):
                    st.session_state["ordre_selectionne"] = o["id"]
                    st.switch_page("views/ordres.py")
            if len(lot) > 6:
                st.caption(f"+ {len(lot) - 6} autre(s)")

st.write("")
gauche, droite = st.columns([1.2, 1])

with gauche:
    st.markdown("### À traiter")
    if alertes:
        for p in alertes[:6]:
            st.markdown(
                f"**{p['designation']}** · `{p['reference']}` — stock "
                f"**{p['stock']}** / seuil {p['stock_min']} "
                f"({ui.euros(p['prix_vente'])} HT)",
            )
        if st.button("Voir le stock →", key="lien_stock"):
            st.switch_page("views/stock.py")
    else:
        st.success("Aucune alerte de stock.")

    st.markdown("#### Devis à suivre")
    if devis_attente:
        for d in devis_attente[:6]:
            nom = " ".join(x for x in (d.get("client_prenom"), d.get("client_nom")) if x) or "—"
            st.markdown(
                f"{ui.badge(d['statut'])} **{d['numero']}** — {nom} · {ui.date_fr(d['date'])}",
                unsafe_allow_html=True,
            )
    else:
        st.caption("Aucun devis en attente.")

with droite:
    st.markdown("### Aujourd'hui")
    if rdv_jour:
        for r in rdv_jour:
            heure = str(r["debut"])[11:16]
            nom = " ".join(x for x in (r.get("client_prenom"), r.get("client_nom")) if x) or "—"
            st.markdown(
                f"**{heure}** — {nom}  \n"
                f"<span style='color:#94a3b8;font-size:.82rem'>{r.get('motif') or 'RDV atelier'} "
                f"· {r.get('duree_min')} min</span>",
                unsafe_allow_html=True,
            )
    else:
        st.info("Aucun rendez-vous aujourd'hui.")

    st.markdown("#### Derniers diagnostics")
    diags = lignes(
        """SELECT d.*, p.titre FROM diagnostics d LEFT JOIN pannes p ON p.id = d.panne_id
           ORDER BY d.id DESC LIMIT 4"""
    )
    for d in diags:
        st.markdown(
            f"<span style='font-size:.82rem'>{d.get('titre') or d.get('type_panne')}</span>  \n"
            f"<span style='color:#64748b;font-size:.74rem'>{d.get('marque')} {d.get('modele')} · "
            f"{ui.date_fr(d.get('date'), True)}</span>",
            unsafe_allow_html=True,
        )
    if not diags:
        st.caption("Aucun diagnostic enregistré.")
