"""Ventes au comptoir : pièces, accessoires et engins d'occasion vendus en stock."""
from datetime import date

import streamlit as st

from core import parts, repo, ui
from core.db import parametre
from core.pdf import atelier_depuis_parametres, calculer_document, pdf_vente

# (valeur, libellé) pour le sélecteur de type de vente.
TYPES_VENTE = [
    ("Piece", "Pièce détachée"),
    ("Accessoire", "Accessoire"),
    ("Engin", "Vélo / Trottinette vendu d'occasion"),
]

STATUTS_VENTE = ["Payée", "Partiel", "En attente"]
MODES_PAIEMENT = ["CB", "Espèces", "Virement", "Chèque", "Non renseigné"]


def _taux_tva() -> float:
    try:
        return float(parametre("taux_tva", "20") or 20)
    except (TypeError, ValueError):
        return 20.0


def _totaux_vente(lignes: list[dict], remise: float) -> dict:
    return calculer_document({"remise": remise}, lignes)


ui.entete("Ventes au comptoir", "Ventes de pièces, accessoires et d'engins d'occasion avec gestion du stock.")


onglet_vente, onglet_historique = st.tabs(["Nouvelle vente", "Historique des ventes"])


# ---------------------------------------------------------------------------
# Vente au comptoir
# ---------------------------------------------------------------------------

with onglet_vente:
    clients = repo.clients_tous()
    options_clients = {c["id"]: ui.libelle_client(c) for c in clients}
    client_id = (
        st.selectbox(
            "Client", list(options_clients), format_func=options_clients.get,
            index=None, placeholder="Client (optionnel)", key="vente_client",
        )
        if options_clients
        else None
    )

    choix_type = st.selectbox(
        "Type de vente", [libelle for _, libelle in TYPES_VENTE], key="vente_type",
    )
    type_vente = next(
        (valeur for valeur, libelle in TYPES_VENTE if libelle == choix_type), "Piece"
    )

    vehicule_id = None
    piece_id = None
    quantite = 1
    prix_vente = 0.0
    lignes: list[dict] = []

    if type_vente == "Engin":
        options_vehicules = {v["id"]: repo.libelle_vehicule_client(v) for v in repo.vehicules_avec_client()}
        if not options_vehicules:
            st.error("Aucun véhicule au parc : impossible de vendre un engin d'occasion.")
        else:
            vehicule_id = st.selectbox(
                "Véhicule vendu", list(options_vehicules), format_func=options_vehicules.get,
                index=None, placeholder="Choisir le véhicule…", key="vente_vehicule",
            )
        prix_vente = st.number_input(
            "Prix de vente HT (€)", min_value=0.0, value=0.0, step=5.0, key="vente_prix_engin",
        )
        if vehicule_id is not None and float(prix_vente or 0) > 0:
            vehicule = repo.vehicule(vehicule_id) or {}
            lignes.append(
                {
                    "designation": " — ".join(
                        x for x in (vehicule.get("marque"), vehicule.get("modele")) if x
                    ) or "Véhicule",
                    "quantite": 1.0,
                    "prix_unitaire": float(prix_vente),
                    "tva": _taux_tva(),
                    "type": "Engin",
                }
            )
    else:
        pieces = parts.toutes_les_pieces()
        options_pieces = {
            f"{p['designation']} — {p['reference']} (stock {p['stock']})": p["id"]
            for p in pieces
            if p.get("actif")
        }
        if not options_pieces:
            st.info("Aucune pièce au catalogue : ajoutez une pièce ou un accessoire d'abord.")
        else:
            choix_piece = st.selectbox(
                "Pièce / accessoire", list(options_pieces), format_func=lambda k: k,
                index=None, placeholder="Choisir une pièce…", key="vente_piece",
            )
            piece_id = options_pieces.get(choix_piece) if choix_piece else None
            piece = next((p for p in pieces if p["id"] == piece_id), None)
            if piece is None:
                st.error("Pièce introuvable.")
            else:
                quantite = st.number_input("Quantité", min_value=1, value=1, step=1, key="vente_quantite")
                prix_vente = st.number_input(
                    "Prix de vente HT (€)", min_value=0.0, value=float(piece.get("prix_vente") or 0),
                    step=5.0, key=f"vente_prix_{piece_id}",
                )
                if float(quantite or 0) > float(piece.get("stock") or 0):
                    st.error(
                        f"Stock insuffisant : {piece.get('stock')} pièce(s) disponible(s), "
                        f"{quantite} demandée(s)."
                    )
                else:
                    lignes.append(
                        {
                            "designation": piece.get("designation") or "",
                            "quantite": float(quantite),
                            "prix_unitaire": float(prix_vente),
                            "tva": _taux_tva(),
                            "piece_id": piece["id"],
                            "type": type_vente,
                        }
                    )

    statut = st.selectbox("Statut", STATUTS_VENTE, index=0, key="vente_statut")
    mode_paiement = st.selectbox("Mode de paiement", MODES_PAIEMENT, key="vente_mode")
    remise = st.number_input("Remise (€)", min_value=0.0, value=0.0, step=5.0, key="vente_remise")
    notes = st.text_area("Notes", key="vente_notes")

    totaux = _totaux_vente(lignes, float(remise or 0))
    total_ttc = float(totaux.get("total_ttc") or 0)
    paye = total_ttc if statut == "Payée" else 0.0

    st.markdown(f"**Total TTC : {ui.euros(total_ttc)}**")

    if st.button("Enregistrer la vente", type="primary"):
        if type_vente == "Engin" and vehicule_id is None:
            st.error("Choisissez un véhicule à vendre.")
        elif type_vente != "Engin" and piece_id is None:
            st.error("Choisissez une pièce ou un accessoire.")
        elif not lignes:
            st.error("Saisie de la vente impossible : renseignez le type, le produit et le prix.")
        else:
            try:
                repo.creer_vente(
                    type_vente, client_id, vehicule_id, lignes, mode_paiement, statut,
                    float(remise or 0), notes or "", float(paye or 0),
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                ui.flash("Vente enregistrée.")


# ---------------------------------------------------------------------------
# Historique des ventes
# ---------------------------------------------------------------------------

with onglet_historique:
    ventes = repo.ventes_tous()
    if not ventes:
        st.info("Aucune vente enregistrée au comptoir.")
    else:
        debut_mois = date.today().replace(day=1).isoformat()
        ventes_mois = [v for v in ventes if (v.get("date") or "") >= debut_mois]
        ca_mois = 0.0
        encaisse_mois = 0.0
        for v in ventes_mois:
            totaux_v = _totaux_vente(repo.vente_lignes(v["id"]), float(v.get("remise") or 0))
            ca_mois += float(totaux_v.get("total_ttc") or 0)
            encaisse_mois += min(float(totaux_v.get("paye") or 0), float(totaux_v.get("total_ttc") or 0))

        k1, k2, k3 = st.columns(3)
        k1.metric("Ventes ce mois", len(ventes_mois))
        k2.metric("CA comptoir (mois)", ui.euros(ca_mois))
        k3.metric("Encaissé (mois)", ui.euros(encaisse_mois))

        st.dataframe(
            [
                {
                    "N°": v["numero"],
                    "Date": ui.date_fr(v.get("date")),
                    "Type": v.get("type"),
                    "Client": " ".join(x for x in (v.get("client_prenom"), v.get("client_nom")) if x)
                    or v.get("client_societe") or "—",
                    "Véhicule": " ".join(x for x in (v.get("marque"), v.get("modele")) if x) or "—",
                    "Statut": v.get("statut"),
                    "Mode": v.get("mode_paiement") or "—",
                    "Total TTC": ui.euros(v.get("total_ttc")),
                }
                for v in ventes
            ],
            use_container_width=True,
            hide_index=True,
        )

        options = {f"{v['numero']} · {v.get('type')} · {v.get('statut')}": v["id"] for v in ventes}
        defaut = st.session_state.get("vente_selectionnee")
        index = next((i for i, vid in enumerate(options.values()) if vid == defaut), 0)
        choix = st.selectbox("Ouvrir une vente", list(options), index=index)
        doc_id = options[choix]
        st.session_state["vente_selectionnee"] = doc_id
        v = repo.vente(doc_id)
        if not v:
            st.error("Vente introuvable.")
        else:
            lignes_vente = repo.vente_lignes(doc_id)
            totaux_vente = _totaux_vente(lignes_vente, float(v.get("remise") or 0))
            client = repo.client(v.get("client_id")) if v.get("client_id") else None
            vehicule = repo.vehicule(v["vehicule_id"]) if v.get("vehicule_id") else None

            gauche, droite = st.columns([1.6, 1])
            with gauche:
                st.markdown(f"### {v['numero']} — {v.get('type')}", unsafe_allow_html=True)
                st.caption(f"Émise le {ui.date_fr(v.get('date'))} · Mode : {v.get('mode_paiement') or '—'}")
                st.markdown(f"**Statut : {ui.badge(v.get('statut'))}**")
                st.markdown("#### Lignes")
                if lignes_vente:
                    st.dataframe(
                        [
                            {
                                "Désignation": l.get("designation"),
                                "Type": l.get("type"),
                                "Qté": l.get("quantite"),
                                "P.U. HT": ui.euros(l.get("prix_unitaire")),
                                "TVA": f"{float(l.get('tva') or 20):g} %",
                                "Total HT": ui.euros(float(l.get("quantite") or 0) * float(l.get("prix_unitaire") or 0)),
                            }
                            for l in lignes_vente
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                with st.expander("Règlement"):
                    with st.form(f"regl_vente_{doc_id}", clear_on_submit=True):
                        statut_r = st.selectbox(
                            "Statut", STATUTS_VENTE,
                            index=STATUTS_VENTE.index(v.get("statut")) if v.get("statut") in STATUTS_VENTE else 0,
                            key=f"regl_statut_{doc_id}",
                        )
                        paye_r = st.number_input(
                            "Montant payé (€)", min_value=0.0, value=float(v.get("paye") or 0),
                            step=10.0, key=f"regl_paye_{doc_id}",
                        )
                        mode_r = st.selectbox(
                            "Mode de paiement", MODES_PAIEMENT,
                            index=[m for m in MODES_PAIEMENT if m == v.get("mode_paiement")].index(v.get("mode_paiement"))
                            if v.get("mode_paiement") in MODES_PAIEMENT else 0,
                            key=f"regl_mode_{doc_id}",
                        )
                        notes_r = st.text_area("Notes", value=v.get("notes") or "", key=f"regl_notes_{doc_id}")
                        if st.form_submit_button("Enregistrer", type="primary"):
                            repo.maj_vente(doc_id, statut_r, float(paye_r or 0), mode_r, notes_r)
                            ui.flash("Règlement enregistré.")

            with droite:
                st.markdown("#### Totaux")
                st.markdown(
                    f"""<div style="background:#ffffff08;border:1px solid #ffffff14;border-radius:14px;padding:14px">
                    <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux_vente['total_ht'])}</b></div>
                    <div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux_vente['total_tva'])}</b></div>
                    <div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(totaux_vente['remise'])}</b></div>
                    <div style="display:flex;justify-content:space-between"><span>Total TTC</span><b>{ui.euros(totaux_vente['total_ttc'])}</b></div>
                    <hr style="border-color:#ffffff14">
                    <div style="display:flex;justify-content:space-between"><span>Payé</span><b>{ui.euros(totaux_vente['paye'])}</b></div>
                    <div style="display:flex;justify-content:space-between"><span>Reste</span><b>{ui.euros(totaux_vente['reste'])}</b></div>
                    </div>""",
                    unsafe_allow_html=True,
                )
                atelier = atelier_depuis_parametres(parametre)
                try:
                    st.download_button(
                        "📄 Télécharger le PDF",
                        data=pdf_vente(v, lignes_vente, client or {}, vehicule, atelier, totaux_vente),
                        file_name=f"{v['numero']}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
                except Exception as exc:
                    st.caption(f"Génération PDF indisponible : {exc}")
