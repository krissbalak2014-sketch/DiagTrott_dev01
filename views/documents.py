"""Devis & factures : création, lignes, paiements et PDF."""
import streamlit as st

from core import repo, ui
from core.db import executer, parametre
from core.pdf import (
    atelier_depuis_parametres,
    calculer_document,
    pdf_document,
    statut_paiement,
)
from core.db import parametre, prochain_numero

ui.entete("Devis & factures", "De la proposition au règlement, avec conversion devis → facture.")

onglet_liste, onglet_creation = st.tabs(["Documents", "Créer un document"])


# ---------------------------------------------------------------------------
# Création
# ---------------------------------------------------------------------------

with onglet_creation:
    ordres = repo.ordres_tous()
    if not ordres:
        st.warning("Créez d'abord un ordre de réparation.")
    else:
        options = {f"{o['numero']} — {o.get('marque') or ''} {o.get('modele') or ''}": o["id"] for o in ordres}
        with st.form("creer_doc", clear_on_submit=False):
            choix = st.selectbox("Ordre source", list(options))
            type_doc = st.radio("Type", ["devis", "facture"], horizontal=True)
            if st.form_submit_button("Créer le brouillon", type="primary"):
                doc_id = repo.creer_document_depuis_ordre(options[choix], type_doc)
                st.session_state["document_selectionne"] = doc_id
                st.success("Document créé.")
                st.rerun()


# ---------------------------------------------------------------------------
# Liste & édition
# ---------------------------------------------------------------------------

with onglet_liste:
    type_filtre = st.selectbox("Type", ["Tous", "devis", "facture"], key="doc_type_filtre")
    statut_filtre = st.selectbox("Statut", ["Tous"] + ["Brouillon", "Envoyé", "Accepté", "Refusé", "Payée", "Partiel"], key="doc_statut_filtre")
    docs = repo.documents_tous(type_doc=None if type_filtre == "Tous" else type_filtre)
    if statut_filtre != "Tous":
        docs = [d for d in docs if d.get("statut") == statut_filtre]

    if not docs:
        st.info("Aucun document.")
        st.stop()

    st.dataframe(
        [
            {
                "N°": d["numero"],
                "Type": d["type"],
                "Statut": d["statut"],
                "Client": " ".join(x for x in (d.get("client_prenom"), d.get("client_nom")) if x) or d.get("client_societe") or "—",
                "Ordre": d.get("ordre_numero") or "—",
                "Date": ui.date_fr(d.get("date")),
                "Total TTC": ui.euros(calculer_document(d, repo.lignes_document(d["id"]))["total_ttc"]),
            }
            for d in docs
        ],
        use_container_width=True,
        hide_index=True,
    )

    options = {f"{d['numero']} · {d['type']} · {d['statut']}": d["id"] for d in docs}
    defaut = st.session_state.get("document_selectionne")
    index = next((i for i, did in enumerate(options.values()) if did == defaut), 0)
    choix = st.selectbox("Ouvrir un document", list(options), index=index)
    doc_id = options[choix]
    st.session_state["document_selectionne"] = doc_id
    d = repo.document(doc_id)
    if not d:
        st.error("Document introuvable.")
        st.stop()
    lignes_doc = repo.lignes_document(doc_id)
    totaux = calculer_document(d, lignes_doc)
    client = repo.client(d["client_id"]) if d.get("client_id") else None
    vehicule = None
    if d.get("ordre_id"):
        o = repo.ordre(d["ordre_id"])
        if o and o.get("vehicule_id"):
            vehicule = repo.vehicule(o["vehicule_id"])

    gauche, droite = st.columns([1.6, 1])
    with gauche:
        st.markdown(f"### {d['numero']} — {d['type'].capitalize()} &nbsp; {ui.badge(d['statut'])}", unsafe_allow_html=True)
        st.caption(f"Émis le {ui.date_fr(d.get('date'))} · Échéance {ui.date_fr(d.get('echeance'))}")

        st.markdown("#### Lignes")
        if lignes_doc:
            st.dataframe(
                [
                    {
                        "Désignation": l["designation"],
                        "Qté": l["quantite"],
                        "P.U. HT": ui.euros(l["prix_unitaire"]),
                        "TVA": f"{l.get('tva', 20):g} %",
                        "Total HT": ui.euros(float(l["quantite"] or 0) * float(l["prix_unitaire"] or 0)),
                    }
                    for l in lignes_doc
                ],
                use_container_width=True,
                hide_index=True,
            )
            for l in lignes_doc:
                if st.button(f"Retirer « {l['designation'][:40]} »", key=f"del_ligne_{l['id']}"):
                    executer("DELETE FROM document_lignes WHERE id = ?", (l["id"],))
                    st.rerun()
        else:
            st.caption("Aucune ligne.")

        with st.expander("Ajouter une ligne"):
            with st.form(f"add_ligne_{doc_id}", clear_on_submit=True):
                designation = st.text_input("Désignation")
                c1, c2, c3 = st.columns(3)
                quantite = c1.number_input("Quantité", min_value=0.0, value=1.0, step=1.0)
                prix = c2.number_input("P.U. HT", min_value=0.0, value=0.0, step=1.0)
                tva = c3.number_input("TVA %", min_value=0.0, value=20.0, step=1.0)
                if st.form_submit_button("Ajouter", type="primary"):
                    if not designation.strip():
                        st.error("Désignation obligatoire.")
                    else:
                        executer(
                            "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) VALUES (?,?,?,?,?)",
                            (doc_id, designation.strip(), float(quantite), float(prix), float(tva)),
                        )
                        st.rerun()

        with st.expander("Paramètres du document"):
            with st.form(f"params_doc_{doc_id}"):
                statut = st.selectbox("Statut", ["Brouillon", "Envoyé", "Accepté", "Refusé", "Payée", "Partiel"],
                                      index=["Brouillon", "Envoyé", "Accepté", "Refusé", "Payée", "Partiel"].index(d["statut"]) if d["statut"] in ["Brouillon", "Envoyé", "Accepté", "Refusé", "Payée", "Partiel"] else 0)
                tva = st.number_input("TVA par défaut (%)", min_value=0.0, value=float(d.get("tva") or parametre("taux_tva", "20") or 20), step=1.0)
                remise = st.number_input("Remise (€)", min_value=0.0, value=float(d.get("remise") or 0), step=5.0)
                bonus = st.number_input("Bonus réparation (€)", min_value=0.0, value=float(d.get("bonus") or 0), step=5.0)
                acompte = st.number_input("Acompte (€)", min_value=0.0, value=float(d.get("acompte") or 0), step=10.0)
                paye = st.number_input("Montant payé (€)", min_value=0.0, value=float(d.get("paye") or 0), step=10.0)
                mode = st.selectbox("Mode de paiement", ["", "CB", "Espèces", "Virement", "Chèque"],
                                    index=["", "CB", "Espèces", "Virement", "Chèque"].index(d.get("mode_paiement") or "") if (d.get("mode_paiement") or "") in ["", "CB", "Espèces", "Virement", "Chèque"] else 0)
                notes = st.text_area("Notes / mentions", value=d.get("notes") or "")
                if st.form_submit_button("Enregistrer", type="primary"):
                    executer(
                        """UPDATE documents SET statut=?, tva=?, remise=?, bonus=?, acompte=?, paye=?,
                           mode_paiement=?, notes=? WHERE id=?""",
                        (statut, float(tva), float(remise), float(bonus), float(acompte), float(paye),
                         mode, notes, doc_id),
                    )
                    st.success("Document mis à jour.")
                    st.rerun()

        if d["type"] == "devis" and d["statut"] == "Accepté":
            if st.button("Convertir en facture", key=f"convert_{doc_id}", type="primary"):
                facture_id = repo.convertir_devis(doc_id)
                st.session_state["document_selectionne"] = facture_id
                st.success("Facture créée.")
                st.rerun()

    with droite:
        st.markdown("#### Totaux")
        st.markdown(
            f"""<div style="background:#ffffff08;border:1px solid #ffffff14;border-radius:14px;padding:14px">
            <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux['total_ht'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux['total_tva'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(totaux['remise'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Bonus</span><b>- {ui.euros(totaux['bonus'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Total TTC</span><b>{ui.euros(totaux['total_ttc'])}</b></div>
            <hr style="border-color:#ffffff14">
            <div style="display:flex;justify-content:space-between"><span>Payé</span><b>{ui.euros(totaux['paye'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Reste</span><b>{ui.euros(totaux['reste'])}</b></div>
            </div>""",
            unsafe_allow_html=True,
        )
        statut_calc = statut_paiement(totaux["total_ttc"], totaux["paye"], d["statut"])
        if statut_calc != d["statut"]:
            st.caption(f"Statut suggéré : {statut_calc}")

        atelier = atelier_depuis_parametres(parametre)
        st.download_button(
            "📄 Télécharger le PDF",
            data=pdf_document(d, lignes_doc, client or {}, vehicule, atelier, totaux),
            file_name=f"{d['numero']}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        if st.button("Supprimer le document", key=f"del_doc_{doc_id}"):
            executer("DELETE FROM documents WHERE id = ?", (doc_id,))
            st.success("Document supprimé.")
            st.rerun()
