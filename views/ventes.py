"""Ventes au comptoir (POS) : layouts POS superette/classique, thèmes, panier, stock, reçu PDF."""
from datetime import date
import json
import re
import uuid
import copy

import streamlit as st

from core import parts, repo, ui
from core.db import definir_parametre, parametre
from core.pdf import atelier_depuis_parametres, calculer_document, pdf_vente

TYPES_LIGNE = ["Piece", "Accessoire", "Engin"]
STATUTS_VENTE = ["Payée", "Partiel", "En attente"]
MODES_PAIEMENT = ["Espèces", "CB / Carte", "BaridiMob", "Virement", "Chèque", "Crédit client", "Non renseigné"]
LAYOUTS_POS = ["Superette POS", "Classique", "Comptoir inversé", "Tactile Kiosque", "Compact vertical", "Épicerie catalogue", "Split 50/50", "Caisse 3 zones", "Kiosque plein écran", "Comptoir bas"]

# Schéma config modèle POS (mode libre / overrides)
# disposition: gauche_droite | droite_gauche | vertical | 3zones | haut_bas
# blocs: recherche, catalogue, panier, encaissement, produits_rapides, infos_caisse
DEFAULT_MODELE_POS = {
    "disposition": "gauche_droite",
    "ratio": "1.7/1",
    "recherche": True,
    "catalogue": False,
    "panier": True,
    "encaissement": True,
    "produits_rapides": False,
    "infos_caisse": False,
    "quick_cols": 4,
    "quick_count": 8,
    "catalogue_cols": 4,
    "catalogue_count": 12,
    "ordre_vertical": ["recherche", "catalogue", "panier", "encaissement", "produits_rapides", "infos_caisse"],
}

DEFAULTS_POS_BUILTIN = {
    "Superette POS":      {**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"1.7/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":True,"infos_caisse":True,"quick_cols":4,"quick_count":8},
    "Classique":          {**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"1.7/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False},
    "Comptoir inversé":   {**DEFAULT_MODELE_POS, "disposition":"droite_gauche","ratio":"1.7/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False},
    "Tactile Kiosque":    {**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"1.8/1","recherche":False,"catalogue":True,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False,"catalogue_cols":4,"catalogue_count":16},
    "Compact vertical":   {**DEFAULT_MODELE_POS, "disposition":"vertical","ratio":"1/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False,"ordre_vertical":["encaissement","recherche","panier"]},
    "Épicerie catalogue": {**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"1.9/1.1","recherche":True,"catalogue":True,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False,"catalogue_cols":4,"catalogue_count":20},
    "Split 50/50":        {**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"1/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":True},
    "Caisse 3 zones":     {**DEFAULT_MODELE_POS, "disposition":"3zones","ratio":"1.3/1","recherche":True,"catalogue":True,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False,"catalogue_cols":6,"catalogue_count":12},
    "Kiosque plein écran":{**DEFAULT_MODELE_POS, "disposition":"gauche_droite","ratio":"2.2/0.9","recherche":False,"catalogue":True,"panier":True,"encaissement":True,"produits_rapides":False,"infos_caisse":False,"catalogue_cols":5,"catalogue_count":25},
    "Comptoir bas":       {**DEFAULT_MODELE_POS, "disposition":"haut_bas","ratio":"1/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":True,"infos_caisse":False,"quick_cols":4,"quick_count":8},
}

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


def _ajouter_ligne(ligne: dict) -> None:
    panier = _panier()
    ligne.setdefault("_uid", uuid.uuid4().hex[:8])
    pid = ligne.get("piece_id")
    if pid:
        for l in panier:
            # Deux lignes ne fusionnent que si tout leur prix est identique :
            # un même article vendu à deux TVA (ou types) différents doit
            # rester sur deux lignes distinctes.
            if (
                l.get("piece_id") == pid
                and float(l.get("prix_unitaire") or 0) == float(ligne.get("prix_unitaire") or 0)
                and float(l.get("tva") or 0) == float(ligne.get("tva") or 0)
                and (l.get("type") or "Piece") == (ligne.get("type") or "Piece")
            ):
                l["quantite"] = float(l.get("quantite") or 0) + float(ligne.get("quantite") or 1)
                return
    panier.append(ligne)



def _css_pos() -> None:
    st.markdown(
        """
        <style>
        :root{--pos-bg:#0b1220;--pos-panel:#111b2e;--pos-panel2:#18243b;--pos-line:#24324f;--pos-text:#e8eef8;--pos-muted:#94a3b8;--pos-accent:#38bdf8;--pos-ok:#22c55e;--pos-danger:#ef4444;}
        .block-container{padding-top:1rem;padding-bottom:1.5rem;max-width:1600px;}
        .pos-wrap .stColumn > div {gap:14px;}
        .pos-panel{background:var(--pos-panel);border:1px solid var(--pos-line);border-radius:14px;overflow:hidden;margin-bottom:14px;}
        .pos-hd{padding:12px 14px;border-bottom:1px solid var(--pos-line);font-weight:700;display:flex;justify-content:space-between;align-items:center;color:var(--pos-text);background:transparent;}
        .pos-bd{padding:14px;}
        .pos-total-box{padding:14px;border-radius:14px;border:1px solid var(--pos-line);background:var(--pos-panel);color:var(--pos-text);}
        .pos-total-box hr{border-color:var(--pos-line);opacity:.5;margin:8px 0;}
        .pos-row{display:flex;justify-content:space-between;padding:7px 0;color:#cbd5e1;font-size:14px;}
        .pos-row strong{color:var(--pos-text)}
        .pos-grand{font-size:28px;font-weight:800;color:var(--pos-ok);padding-top:8px;border-top:1px dashed var(--pos-line);margin-top:6px;display:flex;justify-content:space-between;}
        .pos-card{padding:12px;border-radius:12px;border:1px solid var(--pos-line);background:var(--pos-panel2);color:var(--pos-text);}
        .pos-muted{color:var(--pos-muted);font-size:.85rem}
        .pos-kpi{font-size:1.6rem;font-weight:800;color:var(--pos-ok)}
        .pos-paygrid{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-top:12px;}
        .pos-pay{padding:12px;border-radius:10px;border:1px solid var(--pos-line);background:var(--pos-panel2);text-align:center;font-weight:700;color:var(--pos-text);}
        .pos-pay.active{outline:2px solid var(--pos-accent);background:#122845;}
        .pos-numpad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px;}
        .pos-nkey{padding:14px;font-size:18px;border-radius:10px;border:1px solid var(--pos-line);background:var(--pos-panel2);color:var(--pos-text);text-align:center;font-weight:600;}
        .pos-actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;}
        .pos-kbd{font-size:11px;color:var(--pos-muted)}
        div[data-testid="stHorizontalBlock"]{gap:14px;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _produits_actifs():
    return parts.toutes_les_pieces()


def _rechercher_produits(terme: str, produits: list[dict]) -> list[dict]:
    if not terme or not terme.strip():
        return produits[:40]
    # Même normalisation que le reste de l'application : minuscules et sans
    # accents, pour retrouver « Écran » en tapant « ecran ».
    q = parts.normaliser(terme)
    champs = ("reference", "designation", "categorie", "equivalences")
    res = [
        p for p in produits
        if any(q in parts.normaliser(p.get(champ)) for champ in champs)
    ]
    return res[:40]


def _render_panier(editable=True):
    panier = _panier()
    if not panier:
        st.info("Panier vide. Ajoutez des produits pour commencer la vente.")
        return
    st.markdown(f"**{len(panier)} ligne(s)**")
    for i, l in enumerate(list(panier)):
        uid = l.get("_uid") or str(i)
        with st.container(border=True):
            cols = st.columns([3, 1, 1, 1, 0.7])
            cols[0].markdown(f"**{l.get('designation','')}**  \n<span class='pos-muted'>{l.get('reference','') or l.get('type','')}</span>", unsafe_allow_html=True)
            if editable:
                new_qte = cols[1].number_input("Qté", min_value=0.0, value=float(l.get("quantite") or 1), step=1.0, key=f"pos_q_{uid}")
                new_prix = cols[2].number_input("P.U. HT", min_value=0.0, value=float(l.get("prix_unitaire") or 0), step=1.0, key=f"pos_p_{uid}")
                new_tva = cols[3].number_input("TVA %", min_value=0.0, value=float(l.get("tva") or 20), step=1.0, key=f"pos_t_{uid}")
                if cols[4].button("🗑️", key=f"pos_del_{uid}"):
                    st.session_state["pos_panier"] = [x for x in _panier() if x.get("_uid") != uid]
                    st.rerun()
                l["quantite"], l["prix_unitaire"], l["tva"] = float(new_qte), float(new_prix), float(new_tva)
            else:
                cols[1].write(l.get("quantite"))
                cols[2].write(ui.euros(l.get("prix_unitaire")))
                cols[3].write(f"{float(l.get('tva') or 0):g}%")
            total_ligne = float(l.get("quantite",0)) * float(l.get("prix_unitaire",0)) * (1 + float(l.get("tva",0))/100)
            cols[0].caption(f"Total TTC ligne : {ui.euros(total_ligne)}")


def _bloc_encaissement(key_prefix="pos"):
    panier = _panier()
    k_remise = f"{key_prefix}_remise"
    k_statut = f"{key_prefix}_statut"
    k_paye = f"{key_prefix}_paye"
    k_total = f"{key_prefix}_total"
    k_manuel = f"{key_prefix}_paye_manuel"

    remise = st.number_input("Remise globale (€)", min_value=0.0, value=0.0, step=1.0, key=k_remise)
    totaux = _totaux(panier, float(remise))
    total_ttc = float(totaux.get("total_ttc") or 0)
    st.session_state[k_total] = total_ttc

    st.markdown(
        f"""
        <div class="pos-total-box">
          <div class="pos-row"><span>Sous-total HT</span><strong>{ui.euros(totaux.get('total_ht',0))}</strong></div>
          <div class="pos-row"><span>TVA</span><strong>{ui.euros(totaux.get('total_tva',0))}</strong></div>
          <div class="pos-row"><span>Remise globale</span><strong>- {ui.euros(remise)}</strong></div>
          <div class="pos-grand"><span>Total TTC</span><span>{ui.euros(total_ttc)}</span></div>
        </div>
        """, unsafe_allow_html=True,
    )

    # Les boutons doivent passer par des callbacks : modifier une clé de
    # widget après sa création lève une StreamlitAPIException.
    def _regler_paye(valeur: float) -> None:
        st.session_state[k_paye] = max(0.0, float(valeur))
        st.session_state[k_manuel] = True

    def _ajouter_paye(delta: float) -> None:
        base = float(st.session_state.get(k_paye, 0) or 0)
        _regler_paye(base + float(delta))

    def _exact() -> None:
        _regler_paye(float(st.session_state.get(k_total, 0) or 0))
        st.session_state[k_manuel] = False

    def _changer_statut() -> None:
        # « Payée » = total encaissé, « En attente » = rien d'encaissé.
        # Sans ce recalage, le montant mémorisé provenait de l'ancien panier.
        if st.session_state.get(k_statut) == "Payée":
            st.session_state[k_paye] = float(st.session_state.get(k_total, 0) or 0)
            st.session_state[k_manuel] = False
        elif st.session_state.get(k_statut) == "En attente":
            st.session_state[k_paye] = 0.0
            st.session_state[k_manuel] = False

    mode = st.radio("Mode de paiement", MODES_PAIEMENT, index=0, horizontal=True, key=f"{key_prefix}_mode")
    statut = st.selectbox("Statut", STATUTS_VENTE, index=0, key=k_statut, on_change=_changer_statut)
    statut = st.session_state.get(k_statut, statut)
    # Tant que l'utilisateur n'a pas saisi lui-même un montant, « Payée » suit
    # automatiquement le total du panier (ajout/suppression d'articles).
    if statut == "Payée" and not st.session_state.get(k_manuel, False):
        st.session_state[k_paye] = float(total_ttc)
    st.session_state.setdefault(k_paye, 0.0)
    montant_paye = st.number_input(
        "Montant reçu (€)", min_value=0.0, step=1.0, key=k_paye,
        on_change=lambda: st.session_state.__setitem__(k_manuel, True),
    )

    b1,b2,b3,b4 = st.columns(4)
    b1.button("Exact", key=f"{key_prefix}_exact", use_container_width=True, on_click=_exact)
    b2.button("+500", key=f"{key_prefix}_p500", use_container_width=True, on_click=_ajouter_paye, args=(500.0,))
    b3.button("+1000", key=f"{key_prefix}_p1000", use_container_width=True, on_click=_ajouter_paye, args=(1000.0,))
    b4.button("+5000", key=f"{key_prefix}_p5000", use_container_width=True, on_click=_ajouter_paye, args=(5000.0,))

    rendu = max(0.0, float(montant_paye) - total_ttc)
    reste = max(0.0, total_ttc - float(montant_paye))
    st.markdown(f"""<div class="pos-card" style="margin-top:12px"><div class="pos-row"><span>Montant reçu</span><strong>{ui.euros(montant_paye)}</strong></div><div class="pos-row"><span>Rendu monnaie</span><strong style="color:#22c55e">{ui.euros(rendu)}</strong></div><div class="pos-row"><span>Reste</span><strong>{ui.euros(reste)}</strong></div></div>""", unsafe_allow_html=True)

    clients = repo.clients_tous()
    options_clients = {0: "— Client comptoir —"}
    options_clients.update({c["id"]: ui.libelle_client(c) for c in clients})
    client_sel = st.selectbox("Client", list(options_clients.keys()), format_func=lambda k: options_clients[k], key=f"{key_prefix}_client")
    client_id = None if client_sel == 0 else int(client_sel)
    notes = st.text_area("Notes", key=f"{key_prefix}_notes", height=70)

    vehicule_id = next((l.get("vehicule_id") for l in panier if l.get("vehicule_id")), None)
    ok = st.button("✅ Valider l'encaissement (F12)", type="primary", use_container_width=True, disabled=(len(panier) == 0), key=f"{key_prefix}_valider")
    return {"remise": remise, "mode": mode, "statut": statut, "paye": float(montant_paye), "client_id": client_id, "notes": notes, "vehicule_id": vehicule_id, "ok": ok, "prefix": key_prefix}


def _valider_vente(ctx):
    panier = _panier()
    if not panier:
        st.error("Panier vide.")
        return
    lignes_vente = []
    for l in panier:
        q = float(l.get("quantite") or 0)
        if q <= 0:
            st.error(f"Quantité invalide pour {l.get('designation')}")
            return
        if float(l.get("prix_unitaire") or 0) < 0:
            st.error(f"Prix invalide pour {l.get('designation')}")
            return
        lignes_vente.append({
            "piece_id": l.get("piece_id"),
            "designation": l.get("designation") or "",
            "quantite": q,
            "prix_unitaire": float(l.get("prix_unitaire") or 0),
            "tva": float(l.get("tva") or 20),
            "type": l.get("type") or "Piece",
        })
    # Ne fusionne que des lignes réellement identiques (le même article vendu
    # avec deux TVA ou deux prix doit rester sur deux lignes distinctes).
    fusion, sans_piece = {}, []
    for l in lignes_vente:
        pid = l.get("piece_id")
        if not pid:
            sans_piece.append(l)
            continue
        cle = (pid, round(l["prix_unitaire"], 2), round(l["tva"], 2), l["type"])
        if cle in fusion:
            fusion[cle]["quantite"] += l["quantite"]
        else:
            fusion[cle] = l
    lignes_vente = list(fusion.values()) + sans_piece

    totaux = _totaux(lignes_vente, float(ctx["remise"] or 0))
    total_ttc = float(totaux.get("total_ttc") or 0)
    statut = ctx["statut"]
    paye = float(ctx["paye"] or 0)
    # Le statut doit rester cohérent avec le montant encaissé : sinon une vente
    # « Payée » peut être enregistrée avec 0 € et fausser la caisse.
    if statut == "Payée":
        paye = total_ttc
    elif statut == "Partiel":
        if paye <= 0:
            st.error("Indiquez le montant reçu pour un règlement partiel.")
            return
        if paye >= total_ttc:
            paye, statut = total_ttc, "Payée"
    else:  # En attente
        paye = 0.0

    try:
        type_vente = "Mixte" if len(set(l.get("type") for l in panier)) > 1 else (panier[0].get("type") or "Piece")
        vente_id = repo.creer_vente(
            type_vente=type_vente, client_id=ctx["client_id"], vehicule_id=ctx["vehicule_id"],
            lignes=lignes_vente, mode_paiement=ctx["mode"], statut=statut,
            remise=float(ctx["remise"]), notes=ctx["notes"] or "", paye=paye,
        )
    except Exception as exc:
        st.error(f"Échec de l'encaissement : {exc}")
    else:
        _vider_panier()
        # La remise à zéro des champs de caisse se fait au début du rendu
        # suivant : modifier une clé de widget après sa création est interdit.
        st.session_state["_pos_reinit_prefix"] = ctx.get("prefix", "pos")
        st.session_state["vente_selectionnee"] = vente_id
        ui.flash(f"Vente enregistrée ({vente_id}).")


def _ajout_produit_ui(produits, key_prefix="pos"):
    with st.container(border=True):
        st.markdown("**Ajouter un produit**")
        libre = st.checkbox(
            "Article libre (hors stock : main-d'œuvre, accessoire, prestation…)",
            key=f"{key_prefix}_libre",
        )
        if libre:
            cl1, cl2 = st.columns([2, 1])
            designation = cl1.text_input(
                "Désignation", key=f"{key_prefix}_libre_designation",
                placeholder="Ex : Montage pneu, réglage frein…",
            )
            type_ligne = cl2.selectbox("Type", TYPES_LIGNE, key=f"{key_prefix}_libre_type")
            c1, c2, c3, c4 = st.columns(4)
            qte_add = c1.number_input("Qté", min_value=1.0, value=1.0, step=1.0, key=f"{key_prefix}_libre_qte")
            prix_add = c2.number_input("P.U. HT (€)", min_value=0.0, value=0.0, step=1.0, key=f"{key_prefix}_libre_prix")
            tva_add = c3.number_input("TVA %", min_value=0.0, value=_taux_tva(), step=1.0, key=f"{key_prefix}_libre_tva")
            if c4.button(
                "➕ Ajouter", type="primary", disabled=not designation.strip(),
                use_container_width=True, key=f"{key_prefix}_libre_add",
            ):
                _ajouter_ligne({
                    "piece_id": None,
                    "designation": designation.strip(),
                    "reference": "",
                    "quantite": float(qte_add),
                    "prix_unitaire": float(prix_add),
                    "tva": float(tva_add),
                    "type": type_ligne,
                })
                st.rerun()
            return
        col_scan, col_type = st.columns([2, 1])
        scan = col_scan.text_input("Recherche / Référence / Code-barres", key=f"{key_prefix}_scan", placeholder="Référence, désignation, code...")
        type_ligne = col_type.selectbox("Type", TYPES_LIGNE, key=f"{key_prefix}_type_ligne")
        suggestions = _rechercher_produits(scan, produits)
        options = {f"{p['designation']} — {p.get('reference') or '—'} (stock {p.get('stock',0)})": p for p in suggestions}
        choix_piece = st.selectbox("Produit", list(options.keys()) if options else ["— Aucun produit —"], key=f"{key_prefix}_choix_piece")
        piece_sel = options.get(choix_piece) if options else None
        c1,c2,c3,c4 = st.columns(4)
        qte_add = c1.number_input("Qté", min_value=1, value=1, step=1, key=f"{key_prefix}_qte_add")
        prix_defaut = float(piece_sel.get("prix_vente") or 0) if piece_sel else 0.0
        prix_add = c2.number_input("P.U. HT (€)", min_value=0.0, value=prix_defaut, step=1.0, key=f"{key_prefix}_prix_add")
        tva_add = c3.number_input("TVA %", min_value=0.0, value=_taux_tva(), step=1.0, key=f"{key_prefix}_tva_add")
        if c4.button("➕ Ajouter", type="primary", disabled=piece_sel is None, use_container_width=True, key=f"{key_prefix}_add_btn"):
            stock_dispo = int(piece_sel.get("stock") or 0)
            deja = sum(float(l.get("quantite") or 0) for l in _panier() if l.get("piece_id") == piece_sel["id"])
            if float(qte_add) + deja > stock_dispo:
                st.error(f"Stock insuffisant : {stock_dispo} dispo, {int(deja)} déjà au panier.")
            else:
                _ajouter_ligne({"piece_id": piece_sel["id"], "designation": piece_sel.get("designation") or "", "reference": piece_sel.get("reference") or "", "quantite": float(qte_add), "prix_unitaire": float(prix_add), "tva": float(tva_add), "type": type_ligne, "stock_dispo": stock_dispo})
                st.rerun()


def _charger_overrides_pos() -> dict:
    raw = parametre("pos_layout_overrides", "{}")
    try:
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _normaliser_modele_pos(m: dict, base: dict | None = None) -> dict:
    cfg = copy.deepcopy(base or DEFAULT_MODELE_POS)
    cfg.update({k: v for k, v in (m or {}).items() if k in DEFAULT_MODELE_POS or k in ("id","nom","custom","base")})
    # normalisations simples
    if cfg.get("disposition") not in {"gauche_droite","droite_gauche","vertical","3zones","haut_bas"}:
        cfg["disposition"] = "gauche_droite"
    if cfg.get("ratio") not in {"1.7/1","1/1","1/1.7","2/1","1/2","1.9/1.1","1.3/1","1.8/1","2.2/0.9"}:
        cfg["ratio"] = "1.7/1"
    for k in ("recherche","catalogue","panier","encaissement","produits_rapides","infos_caisse"):
        cfg[k] = bool(cfg.get(k))
    for k, d in (("quick_cols",4),("quick_count",8),("catalogue_cols",4),("catalogue_count",12)):
        try: cfg[k] = max(1, min(8 if "cols" in k else 30, int(cfg.get(k, d))))
        except Exception: cfg[k] = d
    ov = cfg.get("ordre_vertical")
    if not isinstance(ov, list): ov = DEFAULT_MODELE_POS["ordre_vertical"]
    cfg["ordre_vertical"] = [x for x in ov if x in {"recherche","catalogue","panier","encaissement","produits_rapides","infos_caisse"}] or list(DEFAULT_MODELE_POS["ordre_vertical"])
    return cfg


def _config_layout_pos(nom: str) -> dict:
    if nom in DEFAULTS_POS_BUILTIN:
        base = copy.deepcopy(DEFAULTS_POS_BUILTIN[nom])
        ov = _charger_overrides_pos().get(nom, {})
        if isinstance(ov, dict):
            base = _normaliser_modele_pos(ov, base)
        base["nom"] = nom
        base["builtin"] = True
        return base
    # custom
    for m in _charger_modeles_custom():
        if f"[Perso] {m.get('nom')}" == nom or m.get("nom") == nom:
            cfg = _normaliser_modele_pos(m, DEFAULT_MODELE_POS)
            cfg["nom"] = m.get("nom")
            cfg["id"] = m.get("id")
            cfg["custom"] = True
            return cfg
    return _normaliser_modele_pos(DEFAULTS_POS_BUILTIN.get("Superette POS", DEFAULT_MODELE_POS), DEFAULT_MODELE_POS)


def _charger_modeles_custom() -> list[dict]:
    raw = parametre("pos_modeles_custom", "[]")
    try:
        data = json.loads(raw) if raw else []
        return [m for m in data if isinstance(m, dict) and m.get("nom")]
    except Exception:
        return []


def _bloc_catalogue(produits, cfg, prefix):
    st.markdown('<div class="pos-panel"><div class="pos-hd">Catalogue</div></div>', unsafe_allow_html=True)
    scan = st.text_input("Recherche catalogue", key=f"{prefix}_cat_scan", placeholder="Scanner ou rechercher...")
    filtres = _rechercher_produits(scan, produits)
    cols_n = int(cfg.get("catalogue_cols", 4) or 4)
    count = int(cfg.get("catalogue_count", 12) or 12)
    cols = st.columns(cols_n)
    for i, p in enumerate(filtres[:count]):
        with cols[i % cols_n]:
            stock = int(p.get("stock") or 0)
            deja = sum(float(l.get("quantite") or 0) for l in _panier() if l.get("piece_id") == p["id"])
            label = f"{(p.get('designation') or '')[:16]}\n{ui.euros(p.get('prix_vente'))}"
            if st.button(label, key=f"{prefix}_cat_{p['id']}", use_container_width=True, disabled=(deja >= stock)):
                _ajouter_ligne({"piece_id": p["id"], "designation": p.get("designation") or "", "reference": p.get("reference") or "", "quantite": 1.0, "prix_unitaire": float(p.get("prix_vente") or 0), "tva": _taux_tva(), "type": "Piece", "stock_dispo": stock})
                st.rerun()


def _bloc_produits_rapides(produits, cfg, prefix):
    st.markdown('<div class="pos-panel"><div class="pos-hd">Produits rapides</div></div>', unsafe_allow_html=True)
    cols_n = int(cfg.get("quick_cols", 4) or 4)
    count = int(cfg.get("quick_count", 8) or 8)
    cols = st.columns(cols_n)
    for i, p in enumerate(produits[:count]):
        with cols[i % cols_n]:
            stock = int(p.get("stock") or 0)
            deja = sum(float(l.get("quantite") or 0) for l in _panier() if l.get("piece_id") == p["id"])
            label = f"{(p.get('designation') or '')[:18]}\n{ui.euros(p.get('prix_vente'))}"
            if st.button(label, key=f"{prefix}_qr_{p['id']}", use_container_width=True, disabled=(deja >= stock)):
                _ajouter_ligne({"piece_id": p["id"], "designation": p.get("designation") or "", "reference": p.get("reference") or "", "quantite": 1.0, "prix_unitaire": float(p.get("prix_vente") or 0), "tva": _taux_tva(), "type": "Piece", "stock_dispo": stock})
                st.rerun()


def _bloc_panier_pos(produits, cfg, prefix):
    st.markdown('<div class="pos-panel"><div class="pos-hd">Panier</div></div>', unsafe_allow_html=True)
    if cfg.get("recherche", True):
        _ajout_produit_ui(produits, prefix)
    _render_panier(editable=True)
    if _panier() and st.button("Vider le panier", key=f"{prefix}_clear", use_container_width=True):
        _vider_panier(); st.rerun()


def _bloc_encaissement_pos(cfg, prefix):
    st.markdown('<div class="pos-panel"><div class="pos-hd">Encaissement</div></div>', unsafe_allow_html=True)
    ctx = _bloc_encaissement(prefix)
    if cfg.get("infos_caisse", False):
        st.markdown(f"""<div class="pos-panel" style="margin-top:14px"><div class="pos-hd">Infos caisse</div><div class="pos-bd"><div class="pos-row"><span>Articles</span><strong>{sum(float(l.get('quantite') or 0) for l in _panier()):g}</strong></div><div class="pos-row"><span>Lignes</span><strong>{len(_panier())}</strong></div></div></div>""", unsafe_allow_html=True)
    return ctx


def _render_layout_config(produits, cfg, prefix="cfg"):
    ctx = None
    disp = cfg.get("disposition", "gauche_droite")
    ratio = cfg.get("ratio", "1.7/1")
    try:
        g, d = ratio.split("/")
        rg, rd = float(g), float(d)
    except Exception:
        rg, rd = 1.7, 1.0

    def render_panier_zone():
        nonlocal ctx
        if cfg.get("catalogue", False):
            _bloc_catalogue(produits, cfg, prefix)
        if cfg.get("panier", True):
            # si catalogue actif, évite double recherche dans panier
            cfg_panier = {**cfg, "recherche": cfg.get("recherche", True) and not cfg.get("catalogue", False)}
            _bloc_panier_pos(produits, cfg_panier, prefix)
        if cfg.get("produits_rapides", False):
            _bloc_produits_rapides(produits, cfg, prefix)

    def render_pay_zone():
        nonlocal ctx
        if cfg.get("encaissement", True):
            ctx = _bloc_encaissement_pos(cfg, prefix)

    if disp == "vertical":
        for bloc in cfg.get("ordre_vertical", DEFAULT_MODELE_POS["ordre_vertical"]):
            if bloc == "encaissement" and cfg.get("encaissement", True):
                ctx = _bloc_encaissement_pos(cfg, prefix)
            elif bloc == "panier" and cfg.get("panier", True):
                cfg_panier = {**cfg, "recherche": cfg.get("recherche", True) and not cfg.get("catalogue", False)}
                _bloc_panier_pos(produits, cfg_panier, prefix)
            elif bloc == "catalogue" and cfg.get("catalogue", False):
                _bloc_catalogue(produits, cfg, prefix)
            elif bloc == "produits_rapides" and cfg.get("produits_rapides", False):
                _bloc_produits_rapides(produits, cfg, prefix)
            elif bloc == "recherche" and cfg.get("recherche", True) and not cfg.get("panier", True) and not cfg.get("catalogue", False):
                _ajout_produit_ui(produits, prefix)
            elif bloc == "infos_caisse" and cfg.get("infos_caisse", False) and not cfg.get("encaissement", True):
                st.markdown(f"""<div class="pos-panel"><div class="pos-hd">Infos caisse</div><div class="pos-bd"><div class="pos-row"><span>Articles</span><strong>{sum(float(l.get('quantite') or 0) for l in _panier()):g}</strong></div></div></div>""", unsafe_allow_html=True)
    elif disp == "3zones":
        # haut catalogue, bas panier/encaissement
        if cfg.get("catalogue", False):
            _bloc_catalogue(produits, cfg, prefix)
        elif cfg.get("recherche", True):
            _ajout_produit_ui(produits, prefix)
        gcol, dcol = st.columns([rg, rd], gap="large")
        with gcol:
            if cfg.get("panier", True):
                cfg_panier = {**cfg, "recherche": cfg.get("recherche", True) and not cfg.get("catalogue", False)}
                _bloc_panier_pos(produits, cfg_panier, prefix + "_p")
            if cfg.get("produits_rapides", False):
                _bloc_produits_rapides(produits, cfg, prefix)
        with dcol:
            if cfg.get("encaissement", True):
                ctx = _bloc_encaissement_pos(cfg, prefix)
    elif disp == "haut_bas":
        top_g, top_d = st.columns([rg, rd], gap="large")
        with top_g:
            if cfg.get("encaissement", True):
                ctx = _bloc_encaissement_pos(cfg, prefix)
        with top_d:
            if cfg.get("panier", True):
                cfg_panier = {**cfg, "recherche": cfg.get("recherche", True) and not cfg.get("catalogue", False)}
                _bloc_panier_pos(produits, cfg_panier, prefix)
        if cfg.get("catalogue", False):
            _bloc_catalogue(produits, cfg, prefix)
        if cfg.get("produits_rapides", False):
            _bloc_produits_rapides(produits, cfg, prefix)
        if cfg.get("recherche", True) and not cfg.get("catalogue", False) and not cfg.get("panier", True):
            _ajout_produit_ui(produits, prefix)
    else:
        # gauche_droite ou droite_gauche
        left_panier = disp != "droite_gauche"
        left, right = st.columns([rg, rd], gap="large")
        if left_panier:
            with left: render_panier_zone()
            with right: render_pay_zone()
        else:
            with left: render_pay_zone()
            with right: render_panier_zone()

    if ctx and ctx.get("ok"):
        _valider_vente(ctx)


def _render_historique():
    ventes = repo.ventes_tous()
    if not ventes:
        st.info("Aucune vente enregistrée au comptoir.")
        return
    debut_mois = date.today().replace(day=1).isoformat()
    ventes_mois = [
        v for v in ventes
        if (v.get("date") or "") >= debut_mois and (v.get("statut") or "") != "Annulée"
    ]
    ca_mois = sum(float(v.get("total_ttc") or 0) for v in ventes_mois)
    encaisse_mois = sum(min(float(v.get("paye") or 0), float(v.get("total_ttc") or 0)) for v in ventes_mois)
    nb_annulees = sum(1 for v in ventes if (v.get("statut") or "") == "Annulée")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ventes ce mois", len(ventes_mois))
    k2.metric("CA comptoir (mois)", ui.euros(ca_mois))
    k3.metric("Encaissé (mois)", ui.euros(encaisse_mois))
    k4.metric("Annulées (total)", nb_annulees)

    st.dataframe([{ "N°": v["numero"], "Date": ui.date_fr(v.get("date")), "Type": v.get("type"), "Client": " ".join(x for x in (v.get("client_prenom"), v.get("client_nom")) if x) or v.get("client_societe") or "—", "Statut": v.get("statut"), "Mode": v.get("mode_paiement") or "—", "Total TTC": ui.euros(v.get("total_ttc")), "Payé": ui.euros(v.get("paye")) } for v in ventes], use_container_width=True, hide_index=True)

    options = {f"{v['numero']} · {v.get('type')} · {v.get('statut')}": v["id"] for v in ventes}
    defaut = st.session_state.get("vente_selectionnee")
    index = next((i for i, vid in enumerate(options.values()) if vid == defaut), 0)
    choix = st.selectbox("Ouvrir une vente", list(options), index=index)
    doc_id = options[choix]
    st.session_state["vente_selectionnee"] = doc_id
    v = repo.vente(doc_id)
    if not v:
        st.error("Vente introuvable."); return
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
            st.dataframe([{ "Désignation": l.get("designation"), "Type": l.get("type"), "Qté": l.get("quantite"), "P.U. HT": ui.euros(l.get("prix_unitaire")), "TVA": f"{float(l.get('tva') or 20):g} %", "Total HT": ui.euros(float(l.get("quantite") or 0) * float(l.get("prix_unitaire") or 0)) } for l in lignes_vente], use_container_width=True, hide_index=True)
        if v.get("statut") == "Annulée":
            st.warning("Vente annulée : le stock des pièces vendues a été restitué.")
        else:
            with st.expander("Règlement / mise à jour"):
                with st.form(f"regl_vente_{doc_id}"):
                    statut_r = st.selectbox("Statut", STATUTS_VENTE, index=STATUTS_VENTE.index(v.get("statut")) if v.get("statut") in STATUTS_VENTE else 0)
                    paye_r = st.number_input("Montant payé (€)", min_value=0.0, value=float(v.get("paye") or 0), step=1.0)
                    mode_r = st.selectbox("Mode de paiement", MODES_PAIEMENT, index=MODES_PAIEMENT.index(v.get("mode_paiement")) if v.get("mode_paiement") in MODES_PAIEMENT else 0)
                    notes_r = st.text_area("Notes", value=v.get("notes") or "")
                    if st.form_submit_button("Enregistrer", type="primary"):
                        repo.maj_vente(doc_id, statut_r, float(paye_r), mode_r, notes_r)
                        ui.flash("Règlement enregistré.")
            with st.expander("Annuler la vente"):
                st.caption("La vente sera marquée annulée et le stock des pièces vendues sera restitué.")
                motif = st.text_input("Motif (facultatif)", key=f"motif_annul_{doc_id}")
                confirmer = st.checkbox("Je confirme l'annulation", key=f"conf_annul_{doc_id}")
                if st.button(
                    "Annuler la vente", disabled=not confirmer,
                    key=f"btn_annul_{doc_id}", use_container_width=True,
                ):
                    try:
                        repo.annuler_vente(doc_id, motif.strip())
                    except Exception as exc:
                        st.error(f"Annulation impossible : {exc}")
                    else:
                        ui.flash(f"Vente {v['numero']} annulée, stock restitué.")
    with d:
        st.markdown("#### Totaux")
        st.markdown(f"""<div class="pos-total-box"><div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux_vente.get('total_ht',0))}</b></div><div style="display:flex;justify-content:space-between"><span>TVA</span><b>{ui.euros(totaux_vente.get('total_tva',0))}</b></div><div style="display:flex;justify-content:space-between"><span>Remise</span><b>- {ui.euros(totaux_vente.get('remise',0))}</b></div><div style="display:flex;justify-content:space-between;font-size:1.1em"><span>Total TTC</span><b>{ui.euros(totaux_vente.get('total_ttc',0))}</b></div><hr/><div style="display:flex;justify-content:space-between"><span>Payé</span><b>{ui.euros(totaux_vente.get('paye',0))}</b></div><div style="display:flex;justify-content:space-between"><span>Reste</span><b>{ui.euros(totaux_vente.get('reste',0))}</b></div></div>""", unsafe_allow_html=True)
        atelier = atelier_depuis_parametres(parametre)
        try:
            st.download_button("📄 Télécharger le PDF", data=pdf_vente(v, lignes_vente, client or {}, vehicule, atelier, totaux_vente), file_name=f"{v['numero']}.pdf", mime="application/pdf", use_container_width=True)
        except Exception as exc:
            st.caption(f"Génération PDF indisponible : {exc}")


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
ui.entete("Ventes au comptoir (POS)", "Caisse POS superette/classique, panier, débit stock et reçu PDF.")
_css_pos()

modeles_custom = _charger_modeles_custom()
noms_custom = [f"[Perso] {m.get('nom')}" for m in modeles_custom]
layouts_disponibles = LAYOUTS_POS + noms_custom

layout_actuel = parametre("pos_layout", "Superette POS")
if layout_actuel not in layouts_disponibles:
    layout_actuel = "Superette POS"

onglet_caisse, onglet_historique = st.tabs(["Caisse / Nouvelle vente", "Historique des ventes"])

with onglet_caisse:
    c1, c2 = st.columns([1, 3])
    with c1:
        choix_layout = st.selectbox("Modèle d'affichage", layouts_disponibles, index=layouts_disponibles.index(layout_actuel), key="pos_layout_select")
    if choix_layout != layout_actuel:
        definir_parametre("pos_layout", choix_layout)
        st.rerun()

    produits = _produits_actifs()
    cfg = _config_layout_pos(choix_layout)
    prefix = "pos_" + (re.sub(r"[^a-z0-9]+", "_", parts.normaliser(choix_layout)).strip("_")[:40] or "caisse")
    prefix_reinit = st.session_state.pop("_pos_reinit_prefix", None)
    if prefix_reinit:
        for cle in ("remise", "paye", "notes", "paye_manuel", "statut", "client", "mode"):
            st.session_state.pop(f"{prefix_reinit}_{cle}", None)
    _render_layout_config(produits, cfg, prefix=prefix)

with onglet_historique:
    _render_historique()
