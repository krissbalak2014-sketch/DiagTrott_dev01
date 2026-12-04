"""Ventes au comptoir (POS) : panier multi-lignes, encaissement, stock, reçu PDF."""
from datetime import date
import uuid

import streamlit as st

from core import parts, repo, ui
from core.db import definir_parametre, parametre
from core.pdf import atelier_depuis_parametres, calculer_document, pdf_vente

TYPES_LIGNE = ["Piece", "Accessoire", "Engin"]
STATUTS_VENTE = ["Payée", "Partiel", "En attente"]
MODES_PAIEMENT = ["CB", "Espèces", "Virement", "Chèque", "Non renseigné"]


THEMES_POS = {
    "Sombre (défaut)": {
        "bg": "#0f172a", "card": "#111827", "card2": "#1f2937", "text": "#e5e7eb",
        "muted": "#9ca3af", "accent": "#38bdf8", "ok": "#22c55e", "border": "#334155",
    },
    "Clair": {
        "bg": "#f8fafc", "card": "#ffffff", "card2": "#f1f5f9", "text": "#0f172a",
        "muted": "#475569", "accent": "#2563eb", "ok": "#16a34a", "border": "#cbd5e1",
    },
    "Océan": {
        "bg": "#0b1220", "card": "#0f1b2d", "card2": "#16243a", "text": "#e6f1ff",
        "muted": "#8fb3d9", "accent": "#22d3ee", "ok": "#34d399", "border": "#1e3a5f",
    },
    "Forêt": {
        "bg": "#0f1a14", "card": "#142219", "card2": "#1b2e22", "text": "#e8f5e9",
        "muted": "#9db8a5", "accent": "#4ade80", "ok": "#22c55e", "border": "#2d4a36",
    },
    "Ambre": {
        "bg": "#1a1408", "card": "#241c0a", "card2": "#2f2510", "text": "#fff7ed",
        "muted": "#d6c39a", "accent": "#f59e0b", "ok": "#84cc16", "border": "#4a3a16",
    },
}


def _appliquer_theme_pos(nom: str) -> None:
    t = THEMES_POS.get(nom, THEMES_POS["Sombre (défaut)"])
    st.markdown(
        f"""
        <style>
        .pos-total-box {{
            padding:12px;border-radius:10px;border:1px solid {t['border']};
            background:{t['card2']}; color:{t['text']};
        }}
        .pos-total-box hr {{ border-color:{t['border']}; opacity:.5; }}
        .pos-theme-badge {{
            display:inline-block;padding:2px 10px;border-radius:999px;
            background:{t['accent']}22;color:{t['accent']};font-size:.8rem;
            border:1px solid {t['accent']}55;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _taux_tva() -> float:
    try:
        return float(parametre("taux_tva", "20") or 20)
    except (TypeError, ValueError):
        return 20.0


def _totaux(lignes: list[dict], remise: float) -> dict:
    return calculer_document({"remise": remise}, lignes)


def _panier() -> list[dict]:
    st.session_state.setdefault("pos_panier", [])
    return st.session_state["pos_panier"]


def _vider_panier() -> None:
    st.session_state["pos_panier"] = []
    st.session_state.pop("pos_scan", None)


def _ajouter_ligne(ligne: dict) -> None:
    panier = _panier()
    ligne.setdefault("_uid", uuid.uuid4().hex[:8])
    # Fusionner si même pièce (même piece_id) avec même prix/tva
    pid = ligne.get("piece_id")
    if pid:
        for l in panier:
            if l.get("piece_id") == pid and float(l.get("prix_unitaire") or 0) == float(ligne.get("prix_unitaire") or 0):
                l["quantite"] = float(l.get("quantite") or 0) + float(ligne.get("quantite") or 1)
                return
    panier.append(ligne)


ui.entete("Ventes au comptoir (POS)", "Caisse : panier multi-lignes, encaissement, débit stock, reçu PDF.")

onglet_caisse, onglet_historique = st.tabs(["Caisse / Nouvelle vente", "Historique des ventes"])


# ---------------------------------------------------------------------------
# Caisse POS
# ---------------------------------------------------------------------------

# Thème POS (persisté)
theme_actuel = parametre("pos_theme", "Sombre (défaut)")
if theme_actuel not in THEMES_POS:
    theme_actuel = "Sombre (défaut)"
_appliquer_theme_pos(theme_actuel)

with onglet_caisse:
    col_t1, col_t2 = st.columns([1, 3])
    with col_t1:
        choix_theme = st.selectbox("Thème caisse", list(THEMES_POS.keys()), index=list(THEMES_POS.keys()).index(theme_actuel), key="pos_theme_select")
    if choix_theme != theme_actuel:
        definir_parametre("pos_theme", choix_theme)
        st.rerun()
    with col_t2:
        st.markdown(f"<span class='pos-theme-badge'>Thème : {theme_actuel}</span>", unsafe_allow_html=True)

    gauche, droite = st.columns([1.7, 1], gap="large")

    with gauche:
        st.subheader("Panier")

        # --- Ajout rapide par recherche / référence ---
        with st.container(border=True):
            st.markdown("**Ajouter un produit**")
            col_scan, col_type = st.columns([2, 1])
            scan = col_scan.text_input(
                "Recherche / Référence / Code-barres",
                key="pos_scan",
                placeholder="Tapez une référence, désignation ou code…",
            )
            type_ligne = col_type.selectbox("Type", TYPES_LIGNE, key="pos_type_ligne")

            pieces = parts.toutes_les_pieces()
            pieces_actives = [p for p in pieces if p.get("actif")]

            suggestions = pieces_actives
            if scan and scan.strip():
                q = scan.strip().lower()
                suggestions = [
                    p for p in pieces_actives
                    if q in str(p.get("reference") or "").lower()
                    or q in str(p.get("designation") or "").lower()
                    or q in str(p.get("categorie") or "").lower()
                    or q in str(p.get("equivalences") or "").lower()
                ]
            suggestions = suggestions[:30]

            options = {
                f"{p['designation']} — {p.get('reference') or '—'} (stock {p.get('stock', 0)})": p
                for p in suggestions
            }
            choix_piece = st.selectbox(
                "Produit",
                list(options.keys()) if options else ["— Aucun produit —"],
                key="pos_choix_piece",
            )
            piece_sel = options.get(choix_piece) if options else None

            c1, c2, c3, c4 = st.columns(4)
            qte_add = c1.number_input("Qté", min_value=1, value=1, step=1, key="pos_qte_add")
            prix_defaut = float(piece_sel.get("prix_vente") or 0) if piece_sel else 0.0
            prix_add = c2.number_input("P.U. HT (€)", min_value=0.0, value=prix_defaut, step=1.0, key="pos_prix_add")
            tva_add = c3.number_input("TVA %", min_value=0.0, value=_taux_tva(), step=1.0, key="pos_tva_add")
            add_disabled = piece_sel is None
            if c4.button("➕ Ajouter", type="primary", disabled=add_disabled, use_container_width=True):
                stock_dispo = int(piece_sel.get("stock") or 0)
                deja = sum(float(l.get("quantite") or 0) for l in _panier() if l.get("piece_id") == piece_sel["id"])
                if float(qte_add) + deja > stock_dispo and type_ligne != "Engin":
                    st.error(f"Stock insuffisant : {stock_dispo} dispo, {int(deja)} déjà au panier.")
                else:
                    _ajouter_ligne({
                        "piece_id": piece_sel["id"],
                        "designation": piece_sel.get("designation") or "",
                        "reference": piece_sel.get("reference") or "",
                        "quantite": float(qte_add),
                        "prix_unitaire": float(prix_add),
                        "tva": float(tva_add),
                        "type": type_ligne,
                        "stock_dispo": stock_dispo,
                    })
                    st.rerun()

        # --- Ajout engin / ligne libre ---
        with st.expander("Ajouter un engin d'occasion ou une ligne libre"):
            col_e1, col_e2 = st.columns(2)
            vehicules = repo.vehicules_avec_client()
            options_v = {"— Aucun —": None}
            for v in vehicules:
                options_v[repo.libelle_vehicule_client(v)] = v
            choix_v = col_e1.selectbox("Véhicule (optionnel)", list(options_v.keys()), key="pos_vehicule")
            vehicule_sel = options_v.get(choix_v)
            designation_libre = col_e2.text_input("Désignation", key="pos_libre_desig", value=(
                " — ".join(x for x in (vehicule_sel.get("marque"), vehicule_sel.get("modele")) if x) if vehicule_sel else ""
            ))
            ce1, ce2, ce3 = st.columns(3)
            qte_libre = ce1.number_input("Qté", min_value=1.0, value=1.0, step=1.0, key="pos_libre_qte")
            prix_libre = ce2.number_input("P.U. HT (€)", min_value=0.0, value=0.0, step=10.0, key="pos_libre_prix")
            tva_libre = ce3.number_input("TVA %", min_value=0.0, value=_taux_tva(), step=1.0, key="pos_libre_tva")
            if st.button("Ajouter la ligne", key="pos_add_libre"):
                if not designation_libre.strip():
                    st.error("Désignation requise.")
                else:
                    _ajouter_ligne({
                        "piece_id": None,
                        "vehicule_id": vehicule_sel.get("id") if vehicule_sel else None,
                        "designation": designation_libre.strip(),
                        "quantite": float(qte_libre),
                        "prix_unitaire": float(prix_libre),
                        "tva": float(tva_libre),
                        "type": "Engin" if vehicule_sel else "Accessoire",
                    })
                    st.rerun()

        # --- Tableau panier ---
        panier = _panier()
        if not panier:
            st.info("Panier vide. Ajoutez des produits pour commencer la vente.")
        else:
            st.markdown(f"**{len(panier)} ligne(s) dans le panier**")
            for i, l in enumerate(list(panier)):
                uid = l.get("_uid") or str(i)
                with st.container(border=True):
                    cols = st.columns([3, 1, 1, 1, 0.7])
                    cols[0].markdown(f"**{l.get('designation','')}**  \n<small>{l.get('reference','') or l.get('type','')}</small>", unsafe_allow_html=True)
                    new_qte = cols[1].number_input("Qté", min_value=0.0, value=float(l.get("quantite") or 1), step=1.0, key=f"pos_q_{uid}")
                    new_prix = cols[2].number_input("P.U. HT", min_value=0.0, value=float(l.get("prix_unitaire") or 0), step=1.0, key=f"pos_p_{uid}")
                    new_tva = cols[3].number_input("TVA %", min_value=0.0, value=float(l.get("tva") or 20), step=1.0, key=f"pos_t_{uid}")
                    if cols[4].button("🗑️", key=f"pos_del_{uid}"):
                        st.session_state["pos_panier"] = [x for x in _panier() if x.get("_uid") != uid]
                        st.rerun()
                    l["quantite"] = float(new_qte)
                    l["prix_unitaire"] = float(new_prix)
                    l["tva"] = float(new_tva)
                    total_ligne = float(l["quantite"]) * float(l["prix_unitaire"]) * (1 + float(l["tva"]) / 100)
                    cols[0].caption(f"Total TTC ligne : {ui.euros(total_ligne)}")

            if st.button("Vider le panier"):
                _vider_panier()
                st.rerun()

    with droite:
        st.subheader("Encaissement")
        panier = _panier()
        remise = st.number_input("Remise globale (€)", min_value=0.0, value=0.0, step=1.0, key="pos_remise")
        totaux = _totaux(panier, float(remise))
        total_ttc = float(totaux.get("total_ttc") or 0)

        st.markdown(
            f"""
            <div class="pos-total-box">
              <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux.get('total_ht',0))}</b></div>
              <div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux.get('total_tva',0))}</b></div>
              <div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(remise)}</b></div>
              <hr/>
              <div style="display:flex;justify-content:space-between;font-size:1.2em"><span>Total TTC</span><b>{ui.euros(total_ttc)}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        statut = st.selectbox("Statut", STATUTS_VENTE, index=0, key="pos_statut")
        mode = st.selectbox("Mode de paiement", MODES_PAIEMENT, index=1, key="pos_mode")
        montant_paye = st.number_input("Montant payé (€)", min_value=0.0, value=float(total_ttc if statut == "Payée" else 0.0), step=1.0, key="pos_paye")
        rendu = max(0.0, float(montant_paye) - total_ttc)
        reste = max(0.0, total_ttc - float(montant_paye))
        st.caption(f"Rendu monnaie : **{ui.euros(rendu)}** · Reste : **{ui.euros(reste)}**")

        clients = repo.clients_tous()
        options_clients = {0: "— Client comptoir —"}
        options_clients.update({c["id"]: ui.libelle_client(c) for c in clients})
        client_sel = st.selectbox("Client", list(options_clients.keys()), format_func=lambda k: options_clients[k], key="pos_client")
        client_id = None if client_sel == 0 else int(client_sel)
        notes = st.text_area("Notes", key="pos_notes", height=80)

        # déterminer vehicule_id si une ligne engin en a un
        vehicule_id = None
        for l in panier:
            if l.get("vehicule_id"):
                vehicule_id = l.get("vehicule_id")
                break

        valider = st.button("✅ Valider l'encaissement", type="primary", use_container_width=True, disabled=(len(panier) == 0))
        if valider:
            # validations
            erreurs = []
            lignes_vente = []
            for l in panier:
                q = float(l.get("quantite") or 0)
                if q <= 0:
                    erreurs.append(f"Quantité invalide pour {l.get('designation')}")
                lignes_vente.append({
                    "piece_id": l.get("piece_id"),
                    "designation": l.get("designation") or "",
                    "quantite": q,
                    "prix_unitaire": float(l.get("prix_unitaire") or 0),
                    "tva": float(l.get("tva") or 20),
                    "type": l.get("type") or "Piece",
                })
            # Dédupliquer par piece_id (contrainte UNIQUE vente_lignes)
            fusion = {}
            sans_piece = []
            for l in lignes_vente:
                pid = l.get("piece_id")
                if not pid:
                    sans_piece.append(l)
                    continue
                if pid in fusion:
                    fusion[pid]["quantite"] += l["quantite"]
                else:
                    fusion[pid] = l
            lignes_vente = list(fusion.values()) + sans_piece
            if erreurs:
                for e in erreurs:
                    st.error(e)
            else:
                try:
                    type_vente = "Mixte" if len(set(l.get("type") for l in panier)) > 1 else (panier[0].get("type") or "Piece")
                    vente_id = repo.creer_vente(
                        type_vente=type_vente,
                        client_id=client_id,
                        vehicule_id=vehicule_id,
                        lignes=lignes_vente,
                        mode_paiement=mode,
                        statut=statut,
                        remise=float(remise),
                        notes=notes or "",
                        paye=float(montant_paye),
                    )
                except Exception as exc:
                    st.error(f"Échec de l'encaissement : {exc}")
                else:
                    _vider_panier()
                    st.session_state["vente_selectionnee"] = vente_id
                    ui.flash(f"Vente enregistrée ({vente_id}).")


# ---------------------------------------------------------------------------
# Historique
# ---------------------------------------------------------------------------

with onglet_historique:
    ventes = repo.ventes_tous()
    if not ventes:
        st.info("Aucune vente enregistrée au comptoir.")
    else:
        debut_mois = date.today().replace(day=1).isoformat()
        ventes_mois = [v for v in ventes if (v.get("date") or "") >= debut_mois]
        ca_mois = sum(float(v.get("total_ttc") or 0) for v in ventes_mois)
        encaisse_mois = sum(min(float(v.get("paye") or 0), float(v.get("total_ttc") or 0)) for v in ventes_mois)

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
                    "Client": " ".join(x for x in (v.get("client_prenom"), v.get("client_nom")) if x) or v.get("client_societe") or "—",
                    "Statut": v.get("statut"),
                    "Mode": v.get("mode_paiement") or "—",
                    "Total TTC": ui.euros(v.get("total_ttc")),
                    "Payé": ui.euros(v.get("paye")),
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
            totaux_vente = calculer_document({"remise": v.get("remise") or 0, "paye": v.get("paye") or 0, "acompte": 0}, lignes_vente)
            client = repo.client(v.get("client_id")) if v.get("client_id") else None
            vehicule = repo.vehicule(v["vehicule_id"]) if v.get("vehicule_id") else None

            g, d = st.columns([1.6, 1])
            with g:
                st.markdown(f"### {v['numero']} — {v.get('type')}")
                st.caption(f"Émise le {ui.date_fr(v.get('date'))} · Mode : {v.get('mode_paiement') or '—'}")
                st.markdown(f"**Statut :** {ui.badge(v.get('statut'))}", unsafe_allow_html=True)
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
                with st.expander("Règlement / mise à jour"):
                    with st.form(f"regl_vente_{doc_id}"):
                        statut_r = st.selectbox("Statut", STATUTS_VENTE, index=STATUTS_VENTE.index(v.get("statut")) if v.get("statut") in STATUTS_VENTE else 0)
                        paye_r = st.number_input("Montant payé (€)", min_value=0.0, value=float(v.get("paye") or 0), step=1.0)
                        mode_r = st.selectbox("Mode de paiement", MODES_PAIEMENT, index=MODES_PAIEMENT.index(v.get("mode_paiement")) if v.get("mode_paiement") in MODES_PAIEMENT else 0)
                        notes_r = st.text_area("Notes", value=v.get("notes") or "")
                        if st.form_submit_button("Enregistrer", type="primary"):
                            repo.maj_vente(doc_id, statut_r, float(paye_r), mode_r, notes_r)
                            ui.flash("Règlement enregistré.")

            with d:
                st.markdown("#### Totaux")
                st.markdown(
                    f"""
                    <div class="pos-total-box">
                      <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux_vente.get('total_ht',0))}</b></div>
                      <div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux_vente.get('total_tva',0))}</b></div>
                      <div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(totaux_vente.get('remise',0))}</b></div>
                      <div style="display:flex;justify-content:space-between;font-size:1.1em"><span>Total TTC</span><b>{ui.euros(totaux_vente.get('total_ttc',0))}</b></div>
                      <hr/>
                      <div style="display:flex;justify-content:space-between"><span>Payé</span><b>{ui.euros(totaux_vente.get('paye',0))}</b></div>
                      <div style="display:flex;justify-content:space-between"><span>Reste</span><b>{ui.euros(totaux_vente.get('reste',0))}</b></div>
                    </div>
                    """,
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
