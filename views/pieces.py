"""Pièces & compatibilité : recherche, photos, compatibilités et fiches."""
import html

import streamlit as st

from core import parts, repo, ui
from core.db import executer
from core.parts import image_data_uri

ui.entete("Pièces & compatibilité", "Catalogue, compatibilités marque/modèle et photos.")

onglet_recherche, onglet_ajout, onglet_fiche = st.tabs(["Recherche & compatibilité", "Ajouter une pièce", "Fiche & photo"])


# ---------------------------------------------------------------------------
# Recherche
# ---------------------------------------------------------------------------

def _carte_piece(p: dict) -> str:
    uri = image_data_uri(p)
    compat = ", ".join(
        f"{c['marque']} {c['modele']}" for c in (p.get("compatibilites") or [])
    )
    if not compat:
        compat = p.get("compatibilite") or ""
    stock = int(p.get("stock") or 0)
    alerte = stock <= int(p.get("stock_min") or 0)
    couleur_stock = "#f87171" if alerte else "#34d399"
    uri_html = f'<img src="{uri}" alt="">' if uri else ""
    return (
        f'<div class="carte-piece">'
        f'{uri_html}'
        f'<div class="piece-titre">{html.escape(p.get("designation") or "")}</div>'
        f'<div class="piece-ref">{html.escape(p.get("reference") or "")}</div>'
        f'<div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px">'
        f'<span class="piece-prix">{ui.euros(p.get("prix_vente"))}</span>'
        f'<span style="color:{couleur_stock};font-size:.78rem">stock {stock}</span>'
        f'</div>'
        f'<div class="piece-compat">{html.escape((p.get("categorie") or "") + " · " + compat[:120])}</div>'
        f'</div>'
    )


with onglet_recherche:
    c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1])
    with c1:
        texte = st.text_input(
            "Recherche libre", "",
            placeholder="Désignation, référence, équivalence…",
        )
    with c2:
        toutes = "Toutes les catégories"
        categorie = st.selectbox("Catégorie", [toutes] + parts.CATEGORIES)
        if categorie == toutes:
            categorie = ""
    with c3:
        marque = st.text_input("Marque", "")
    with c4:
        modele = st.text_input("Modèle", "")
    c5, c6 = st.columns([1, 1])
    with c5:
        en_stock = st.checkbox("En stock uniquement")
    with c6:
        st.caption("Compatibilité : la pièce doit être référencée pour le modèle ou être générique.")
    pieces = parts.rechercher_pieces(
        texte=texte, categorie=categorie, marque=marque, modele=modele, en_stock=en_stock
    )
    st.caption(f"{len(pieces)} pièce(s) trouvée(s).")
    if not pieces:
        st.info("Aucune pièce ne correspond. Élargissez la recherche ou ajoutez-la au catalogue.")
    else:
        colonnes = st.columns(3)
        for index, p in enumerate(pieces):
            with colonnes[index % 3]:
                st.markdown(_carte_piece(p), unsafe_allow_html=True)
                if st.button("Ouvrir la fiche", key=f"ouvrir_piece_{p['id']}"):
                    st.session_state["piece_selectionnee"] = p["id"]
                    # Le selectbox de l'onglet « Fiche » a une clé : on met à jour
                    # sa valeur pour que la sélection soit réellement appliquée.
                    st.session_state["piece_fiche"] = f"{p['designation']} — {p['reference']}"
                    st.rerun()

    st.markdown("#### Pièces compatibles avec un véhicule")
    vehicules = repo.vehicules_avec_client()
    if vehicules:
        # Clé = identifiant : deux véhicules strictement identiques restent
        # tous les deux sélectionnables.
        options = {v["id"]: repo.libelle_vehicule_client(v) for v in vehicules}
        choix = st.selectbox(
            "Véhicule", list(options), format_func=options.get,
            index=None, placeholder="Choisir un véhicule…", key="veh_compat",
        )
        if choix:
            v = next(x for x in vehicules if x["id"] == choix)
            compatibles = parts.rechercher_pieces(marque=v.get("marque") or "", modele=v.get("modele") or "")
            if compatibles:
                for p in compatibles[:12]:
                    st.markdown(
                        f"**{p['designation']}** · `{p['reference']}` · {p['categorie']} · "
                        f"{ui.euros(p['prix_vente'])} · stock {p['stock']}"
                    )
            else:
                st.caption("Aucune compatibilité référencée pour ce modèle.")


# ---------------------------------------------------------------------------
# Ajout
# ---------------------------------------------------------------------------

with onglet_ajout:
    with st.form("ajout_piece", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            reference = st.text_input("Référence *", placeholder="PNEU-85", key="ajout_ref")
            designation = st.text_input("Désignation *", placeholder="Pneu 8,5 x 2", key="ajout_designation")
        with c2:
            categorie = st.selectbox("Catégorie", parts.CATEGORIES, key="ajout_categorie")
            compatibilite = st.text_input("Compatibilité synthétique", placeholder="Xiaomi M365 / 1S", key="ajout_compat")
        with c3:
            stock = st.number_input("Stock", min_value=0, value=0, step=1, key="ajout_stock")
            stock_min = st.number_input("Seuil d'alerte", min_value=0, value=2, step=1, key="ajout_stock_min")
        c4, c5 = st.columns(2)
        with c4:
            prix_achat = st.number_input("Prix d'achat HT (€)", min_value=0.0, value=0.0, step=1.0, key="ajout_prix_achat")
            prix_vente = st.number_input("Prix de vente HT (€)", min_value=0.0, value=0.0, step=1.0, key="ajout_prix_vente")
        with c5:
            emplacement = st.text_input("Emplacement", placeholder="F1", key="ajout_emplacement")
            fournisseur = st.text_input("Fournisseur", key="ajout_fournisseur")
        equivalences = st.text_input("Équivalences / tailles", placeholder="8,5 x 2 — 50-139", key="ajout_equivalences")
        numero_serie = st.text_input("Numéro de série (si pièce tracée)", placeholder="SN-...", key="ajout_numero_serie")
        url_source = st.text_input("URL source (optionnel)", key="ajout_url_source")
        photo_url = st.text_input("URL photo réelle (optionnel)", placeholder="https://.../photo.jpg", key="ajout_photo_url")
        valide = st.form_submit_button("Ajouter la pièce", type="primary")
    if valide:
        if not reference.strip() or not designation.strip():
            st.error("La référence et la désignation sont obligatoires.")
        elif parts.reference_existe(reference.strip()):
            st.error("Cette référence existe déjà.")
        else:
            from core.seed_data import IMAGE_PAR_CATEGORIE

            image = IMAGE_PAR_CATEGORIE.get(categorie, "divers.svg")
            piece_id = executer(
                """INSERT INTO pieces (reference, designation, categorie, compatibilite, stock,
                                      stock_min, prix_achat, prix_vente, emplacement, fournisseur,
                                      image, equivalences, url_source, numero_serie, photo_url)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    reference.strip(), designation.strip(), categorie, compatibilite.strip(),
                    int(stock), int(stock_min), float(prix_achat), float(prix_vente),
                    emplacement.strip(), fournisseur.strip(), image,
                    equivalences.strip(), url_source.strip(), numero_serie.strip(), photo_url.strip(),
                ),
            )
            st.success(f"Pièce {reference} ajoutée (#{piece_id}).")
            st.rerun()


# ---------------------------------------------------------------------------
# Fiche & photo
# ---------------------------------------------------------------------------

with onglet_fiche:
    pieces = parts.toutes_les_pieces()
    if not pieces:
        st.info("Aucune pièce au catalogue.")
        st.stop()
    options = {f"{p['designation']} — {p['reference']}": p["id"] for p in pieces}
    defaut = st.session_state.get("piece_selectionnee")
    index = next((i for i, pid in enumerate(options.values()) if pid == defaut), 0)
    # Le sélecteur a une clé : on initialise cette clé au lieu de passer
    # `index`. Sinon Streamlit signale un conflit quand une fiche est ouverte
    # depuis la recherche (valeur par défaut + valeur via session_state).
    if st.session_state.get("piece_fiche") not in options:
        st.session_state["piece_fiche"] = list(options)[index]
    choix = st.selectbox("Pièce", list(options), key="piece_fiche")
    piece_id = options[choix]
    p = next(x for x in pieces if x["id"] == piece_id)
    compat = parts.compatibilites_piece(piece_id)

    gauche, droite = st.columns([1, 1.4])
    with gauche:
        uri = image_data_uri(p)
        if uri:
            st.markdown(f'<img src="{uri}" style="width:100%;border-radius:12px" alt="">', unsafe_allow_html=True)
        else:
            st.caption("Pas d'illustration.")
        fichier = st.file_uploader(
            "Remplacer par une photo réelle",
            type=["jpg", "jpeg", "png", "webp"],
            key=f"photo_piece_{piece_id}",
        )
        if fichier is not None and st.button("Enregistrer la photo", key=f"save_photo_piece_{piece_id}"):
            try:
                parts.enregistrer_photo(piece_id, fichier.name, fichier.getbuffer())
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.success("Photo enregistrée.")
                st.rerun()

    with droite:
        st.markdown(f"### {p.get('designation')}")
        st.markdown(
            f"`{p.get('reference') or '—'}` · {p.get('categorie') or '—'} · {p.get('emplacement') or '—'}"
        )
        k1, k2, k3 = st.columns(3)
        k1.metric("Stock", p.get("stock"))
        k2.metric("Prix de vente HT", ui.euros(p.get("prix_vente")))
        k3.metric("Prix d'achat HT", ui.euros(p.get("prix_achat")))
        if p.get("equivalences"):
            st.caption(f"Équivalences : {p['equivalences']}")
        if p.get("numero_serie"):
            st.caption(f"Numéro de série : {p['numero_serie']}")
        if p.get("photo_url"):
            st.caption(f"Photo URL : {p['photo_url']}")
        if p.get("compatibilite"):
            st.caption(f"Compatibilité synthétique : {p['compatibilite']}")
        if p.get("fournisseur"):
            st.caption(f"Fournisseur : {p['fournisseur']}")
        if p.get("url_source"):
            st.markdown(f"[Source]({p['url_source']})")

        st.markdown("#### Modèles compatibles")
        if compat:
            st.dataframe(
                [{"Marque": c["marque"], "Modèle": c["modele"], "Note": c.get("note") or ""} for c in compat],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption("Aucune compatibilité référencée.")

        with st.expander("Modifier les compatibilités"):
            with st.form(f"compat_piece_{piece_id}"):
                lignes_texte = "\n".join(f"{c['marque']}|{c['modele']}|{c.get('note') or ''}" for c in compat)
                nouveau = st.text_area(
                    "Une ligne par compatibilité : Marque|Modèle|Note", value=lignes_texte, height=120
                )
                if st.form_submit_button("Enregistrer les compatibilités"):
                    lignes_compat = []
                    for ligne_texte in nouveau.splitlines():
                        if not ligne_texte.strip():
                            continue
                        morceaux = [x.strip() for x in ligne_texte.split("|")]
                        if len(morceaux) >= 2:
                            lignes_compat.append((morceaux[0], morceaux[1], morceaux[2] if len(morceaux) > 2 else ""))
                    parts.reecrire_compatibilites(piece_id, lignes_compat)
                    st.success("Compatibilités mises à jour.")
                    st.rerun()

        with st.expander("Modifier la pièce"):
            with st.form(f"edit_piece_{piece_id}"):
                designation = st.text_input("Désignation", value=p.get("designation") or "", key=f"edit_designation_{piece_id}")
                categorie = st.selectbox(
                    "Catégorie", parts.CATEGORIES,
                    index=parts.CATEGORIES.index(p["categorie"]) if p.get("categorie") in parts.CATEGORIES else 0,
                    key=f"edit_categorie_{piece_id}",
                )
                compatibilite = st.text_input("Compatibilité synthétique", value=p.get("compatibilite") or "", key=f"edit_compat_{piece_id}")
                stock = st.number_input("Stock", min_value=0, value=int(p.get("stock") or 0), step=1, key=f"edit_stock_{piece_id}")
                stock_min = st.number_input("Seuil", min_value=0, value=int(p.get("stock_min") or 0), step=1, key=f"edit_stock_min_{piece_id}")
                prix_achat = st.number_input("Prix d'achat HT", min_value=0.0, value=float(p.get("prix_achat") or 0), step=1.0, key=f"edit_prix_achat_{piece_id}")
                prix_vente = st.number_input("Prix de vente HT", min_value=0.0, value=float(p.get("prix_vente") or 0), step=1.0, key=f"edit_prix_vente_{piece_id}")
                emplacement = st.text_input("Emplacement", value=p.get("emplacement") or "", key=f"edit_emplacement_{piece_id}")
                fournisseur = st.text_input("Fournisseur", value=p.get("fournisseur") or "", key=f"edit_fournisseur_{piece_id}")
                equivalences = st.text_input("Équivalences", value=p.get("equivalences") or "", key=f"edit_equivalences_{piece_id}")
                numero_serie = st.text_input("Numéro de série", value=p.get("numero_serie") or "", key=f"edit_numero_serie_{piece_id}")
                url_source = st.text_input("URL source", value=p.get("url_source") or "", key=f"edit_url_source_{piece_id}")
                photo_url = st.text_input("URL photo réelle", value=p.get("photo_url") or "", key=f"edit_photo_url_{piece_id}")
                if st.form_submit_button("Enregistrer", type="primary"):
                    executer(
                        """UPDATE pieces SET designation=?, categorie=?, compatibilite=?, stock=?, stock_min=?,
                           prix_achat=?, prix_vente=?, emplacement=?, fournisseur=?, equivalences=?,
                           url_source=?, numero_serie=?, photo_url=? WHERE id=?""",
                        (
                            designation, categorie, compatibilite, int(stock), int(stock_min),
                            float(prix_achat), float(prix_vente), emplacement, fournisseur,
                            equivalences, url_source, numero_serie.strip(), photo_url.strip(), piece_id,
                        ),
                    )
                    st.success("Pièce mise à jour.")
                    st.rerun()

        if st.button("Désactiver la pièce", key=f"desact_{piece_id}"):
            executer("UPDATE pieces SET actif = 0 WHERE id = ?", (piece_id,))
            st.session_state.pop("piece_selectionnee", None)
            st.session_state.pop("piece_fiche", None)
            st.success("Pièce désactivée.")
            st.rerun()
