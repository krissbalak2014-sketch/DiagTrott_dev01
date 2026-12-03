"""Devis & factures : création, lignes, paiements et PDF."""
from io import BytesIO

import streamlit as st

from core import repo, ui
from core.db import executer, ligne, parametre
from core.pdf import atelier_depuis_parametres, calculer_document

# `core/pdf.py` peut ne pas exposer encore ces deux helpers : on garde la page
# utilisable dans tous les cas (le reste du module est indépendant).
try:  # pragma: no cover - dépend de la version de core/pdf.py
    from core.pdf import pdf_document, statut_paiement
except ImportError:  # pragma: no cover
    def statut_paiement(total_ttc: float, paye: float, statut_actuel: str = "") -> str:
        """Statut suggéré d'après le montant réglé."""
        try:
            total_ttc = float(total_ttc or 0)
            paye = float(paye or 0)
        except (TypeError, ValueError):
            return statut_actuel or "Brouillon"
        if total_ttc <= 0:
            return "Payée"
        if paye >= total_ttc - 0.01:
            return "Payée"
        if paye > 0:
            return "Partiel"
        return statut_actuel or "Brouillon"

    def pdf_document(doc, lignes, client, vehicule, atelier, totaux) -> bytes:
        """PDF minimal de secours (devis / facture) si core/pdf.py ne le fournit pas."""
        from html import escape

        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        style_titre = ParagraphStyle("Titre", fontName="Helvetica-Bold", fontSize=15, leading=19)
        style_normal = ParagraphStyle("Normal", fontName="Helvetica", fontSize=9, leading=12)
        style_petit = ParagraphStyle("Petit", fontName="Helvetica", fontSize=8, leading=10)

        def _txt(valeur) -> str:
            return escape(str(valeur or ""))

        tampon = BytesIO()
        pdf = SimpleDocTemplate(
            tampon,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=20 * mm,
        )
        elements = [
            Paragraph("<b>%s</b>" % _txt(atelier.get("nom") or "Atelier"), style_titre),
            Paragraph(
                _txt(" · ".join(x for x in (atelier.get("tel"), atelier.get("ville")) if x)),
                style_petit,
            ),
            Spacer(1, 6 * mm),
            Paragraph(
                "%s %s" % (_txt((doc.get("type") or "document").upper()), _txt(doc.get("numero"))),
                style_titre,
            ),
            Paragraph("Date : %s" % _txt(doc.get("date")), style_petit),
            Spacer(1, 4 * mm),
            Paragraph(
                "Client : <b>%s</b>"
                % _txt(" ".join(x for x in (client.get("prenom"), client.get("nom")) if x) or "—"),
                style_normal,
            ),
        ]
        if vehicule:
            elements.append(
                Paragraph(
                    "Véhicule : %s"
                    % _txt(" ".join(x for x in (vehicule.get("marque"), vehicule.get("modele")) if x)),
                    style_normal,
                )
            )
        elements.append(Spacer(1, 5 * mm))
        tableau = [[
            Paragraph("<b>Désignation</b>", style_petit),
            Paragraph("<b>Qté</b>", style_petit),
            Paragraph("<b>P.U. HT</b>", style_petit),
            Paragraph("<b>Total HT</b>", style_petit),
        ]]
        for ligne in lignes or []:
            quantite = float(ligne.get("quantite") or 0)
            prix = float(ligne.get("prix_unitaire") or 0)
            tableau.append([
                Paragraph(_txt(ligne.get("designation")), style_petit),
                Paragraph(_txt(f"{quantite:g}"), style_petit),
                Paragraph(_txt(f"{prix:.2f}"), style_petit),
                Paragraph(_txt(f"{quantite * prix:.2f}"), style_petit),
            ])
        grille = Table(tableau, colWidths=[95 * mm, 15 * mm, 30 * mm, 30 * mm])
        grille.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, "#999999"),
            ("BACKGROUND", (0, 0), (-1, 0), "#eeeeee"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.extend([grille, Spacer(1, 5 * mm)])
        for libelle, cle in (
            ("Total HT", "total_ht"),
            ("TVA", "total_tva"),
            ("Remise", "remise"),
            ("Bonus", "bonus"),
            ("Total TTC", "total_ttc"),
            ("Payé", "paye"),
            ("Reste", "reste"),
        ):
            elements.append(
                Paragraph("%s : <b>%.2f €</b>" % (libelle, float(totaux.get(cle) or 0)), style_normal)
            )
        if doc.get("notes"):
            elements.extend([Spacer(1, 5 * mm), Paragraph(_txt(doc["notes"]), style_petit)])
        pdf.build(elements)
        return tampon.getvalue()

ui.entete("Devis & factures", "De la proposition au règlement, avec conversion devis → facture.")


def _float(valeur, defaut: float = 0.0) -> float:
    """Convertit une valeur (str, None, nombre) en float sans lever d'exception."""
    try:
        return float(valeur)
    except (TypeError, ValueError):
        return defaut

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
            choix = st.selectbox("Ordre source", list(options), key="doc_ordre_source")
            type_doc = st.radio("Type", ["devis", "facture"], horizontal=True, key="doc_type_creation")
            if st.form_submit_button("Créer le brouillon", type="primary"):
                try:
                    doc_id = repo.creer_document_depuis_ordre(options[choix], type_doc)
                except (ValueError, KeyError) as exc:
                    st.error(f"Création impossible : {exc}")
                else:
                    st.session_state["document_selectionne"] = doc_id
                    ui.flash("Document créé.")


# ---------------------------------------------------------------------------
# Liste & édition
# ---------------------------------------------------------------------------

with onglet_liste:
    type_filtre = st.selectbox("Filtrer par type", ["Tous", "devis", "facture"], key="doc_type_filtre")
    statut_filtre = st.selectbox("Filtrer par statut", ["Tous"] + ["Brouillon", "Envoyé", "Accepté", "Refusé", "Payée", "Partiel"], key="doc_statut_filtre")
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
                        "TVA": f"{_float(l.get('tva') or 20):g} %",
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
                tva = st.number_input("TVA par défaut (%)", min_value=0.0, value=_float(d.get("tva") or parametre("taux_tva", "20"), 20.0), step=1.0)
                remise = st.number_input("Remise (€)", min_value=0.0, value=float(d.get("remise") or 0), step=5.0)
                bonus = st.number_input("Bonus réparation (€)", min_value=0.0, value=float(d.get("bonus") or 0), step=5.0)
                acompte = st.number_input("Acompte (€)", min_value=0.0, value=float(d.get("acompte") or 0), step=10.0)
                paye = st.number_input("Montant payé (€)", min_value=0.0, value=float(d.get("paye") or 0), step=10.0)
                modes = ["Non renseigné", "CB", "Espèces", "Virement", "Chèque"]
                mode_actuel = d.get("mode_paiement") or "Non renseigné"
                mode = st.selectbox(
                    "Mode de paiement", modes,
                    index=modes.index(mode_actuel) if mode_actuel in modes else 0,
                )
                notes = st.text_area("Notes / mentions", value=d.get("notes") or "")
                if st.form_submit_button("Enregistrer", type="primary"):
                    executer(
                        """UPDATE documents SET statut=?, tva=?, remise=?, bonus=?, acompte=?, paye=?,
                           mode_paiement=?, notes=? WHERE id=?""",
                        (statut, float(tva), float(remise), float(bonus), float(acompte), float(paye),
                         "" if mode == "Non renseigné" else mode, notes, doc_id),
                    )
                    ui.flash("Document mis à jour.")

        if d["type"] == "devis" and d["statut"] == "Accepté":
            facture_liee = ligne(
                "SELECT numero FROM documents WHERE type = 'facture' AND origine_id = ?",
                (doc_id,),
            )
            if facture_liee:
                st.caption(f"Déjà converti en facture {facture_liee['numero']}.")
            elif st.button("Convertir en facture", key=f"convert_{doc_id}", type="primary"):
                try:
                    facture_id = repo.convertir_devis(doc_id)
                except ValueError as exc:
                    st.error(f"Conversion impossible : {exc}")
                else:
                    st.session_state["document_selectionne"] = facture_id
                    ui.flash("Facture créée.")

    with droite:
        st.markdown("#### Totaux")
        acompte = float(totaux.get("acompte") or 0)
        paye = float(totaux.get("paye") or 0)
        # Sans la ligne d'acompte, « Reste » semblait faux : le total moins le
        # seul montant « Payé » ne correspondait pas au reste affiché.
        ligne_acompte = (
            f'<div style="display:flex;justify-content:space-between">'
            f'<span>Acompte versé</span><b>{ui.euros(acompte)}</b></div>'
            if acompte
            else ""
        )
        ligne_deja_paye = (
            f'<div style="display:flex;justify-content:space-between">'
            f'<span>Déjà payé</span><b>{ui.euros(acompte + paye)}</b></div>'
            if acompte
            else ""
        )
        st.markdown(
            f"""<div style="background:#ffffff08;border:1px solid #ffffff14;border-radius:14px;padding:14px">
            <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux['total_ht'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux['total_tva'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(totaux['remise'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Bonus</span><b>- {ui.euros(totaux['bonus'])}</b></div>
            <div style="display:flex;justify-content:space-between"><span>Total TTC</span><b>{ui.euros(totaux['total_ttc'])}</b></div>
            <hr style="border-color:#ffffff14">
            {ligne_acompte}
            <div style="display:flex;justify-content:space-between"><span>Payé</span><b>{ui.euros(paye)}</b></div>
            {ligne_deja_paye}
            <div style="display:flex;justify-content:space-between"><span>Reste</span><b>{ui.euros(totaux['reste'])}</b></div>
            </div>""",
            unsafe_allow_html=True,
        )
        statut_calc = statut_paiement(
            totaux["total_ttc"], totaux["acompte"] + totaux["paye"], d["statut"]
        )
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
            if st.session_state.get("document_selectionne") == doc_id:
                st.session_state.pop("document_selectionne", None)
            ui.flash("Document supprimé.")
