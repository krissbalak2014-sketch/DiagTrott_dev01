"""Parc de véhicules : fiche, historique et rattachement client."""

import streamlit as st

from core import parts, repo, ui
from core.db import executer


def _float(valeur, defaut: float = 0.0) -> float:
    """Convertit une valeur (str, None, nombre) en float sans lever d'exception."""
    try:
        return float(valeur)
    except (TypeError, ValueError):
        return defaut


ui.entete("Véhicules", "Trottinettes, gyroroues, hoverboards et autres EDPM du parc client.")

onglet_liste, onglet_ajout = st.tabs(["Parc & fiches", "Nouveau véhicule"])

clients = repo.clients_tous()
# Options indexées par identifiant pour éviter les collisions de libellés
# (deux clients homonymes, deux véhicules identiques du même client).
options_clients = {
    c["id"]: f"{c['nom']} {c.get('prenom') or ''}".strip()
    + (f" — {c['societe']}" if c.get("societe") else "")
    for c in clients
}

with onglet_ajout:
    if not clients:
        st.warning("Créez d'abord un client.")
    else:
        predef = st.session_state.pop("client_pour_vehicule", None)
        cle_client = "form_vehicule_client"
        etat_client = st.session_state.get(cle_client)
        if etat_client not in options_clients:
            # La valeur mémorisée n'existe plus (client supprimé) : on repart
            # sur le client demandé par la page Clients, sinon le premier.
            st.session_state[cle_client] = (
                predef if predef in options_clients else next(iter(options_clients))
            )
        elif predef in options_clients:
            st.session_state[cle_client] = predef
        with st.form("form_vehicule", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            with c1:
                client_id = st.selectbox(
                    "Client *", list(options_clients),
                    format_func=options_clients.get, key=cle_client,
                )
                type_engin = st.selectbox("Type d'engin", ui.TYPES_ENGIN)
                marque = st.text_input("Marque *", placeholder="Xiaomi")
            with c2:
                modele = st.text_input("Modèle", placeholder="M365")
                numero_serie = st.text_input("Numéro de série")
                immatriculation = st.text_input("Immatriculation (si applicable)")
            with c3:
                annee = st.number_input("Année", min_value=2000, max_value=2100, value=2023, step=1)
                kilometrage = st.number_input("Kilométrage", min_value=0, value=0, step=100)
                tension = st.number_input("Tension batterie (V)", min_value=0.0, value=36.0, step=1.0)
            couleur = st.text_input("Couleur")
            notes = st.text_area("Notes / état particulier")
            valide = st.form_submit_button("Enregistrer le véhicule", type="primary")
        if valide:
            if not marque.strip():
                st.error("La marque est obligatoire.")
            else:
                executer(
                    """INSERT INTO vehicules (client_id, marque, modele, type_engin, numero_serie,
                                              immatriculation, annee, couleur, kilometrage,
                                              tension_batterie, notes)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (client_id, marque.strip(), modele.strip(), type_engin,
                     numero_serie.strip(), immatriculation.strip(), int(annee), couleur.strip(),
                     int(kilometrage), float(tension), notes.strip()),
                )
                st.success("Véhicule enregistré.")
                st.rerun()

with onglet_liste:
    recherche = st.text_input("Rechercher (marque, modèle, n° série, client)", "")
    vehicules = repo.vehicules_avec_client()
    if recherche:
        motif = recherche.lower()
        vehicules = [
            v for v in vehicules
            if motif in " ".join(str(v.get(k) or "") for k in
                                 ("marque", "modele", "numero_serie", "client_nom", "client_prenom",
                                  "client_societe")).lower()
        ]

    if not vehicules:
        st.info("Aucun véhicule trouvé.")
    else:
        st.dataframe(
            [
                {
                    "Marque": v["marque"],
                    "Modèle": v.get("modele") or "",
                    "Type": v.get("type_engin") or "",
                    "N° série": v.get("numero_serie") or "",
                    "Client": " ".join(x for x in (v.get("client_prenom"), v.get("client_nom")) if x)
                    or v.get("client_societe") or "—",
                    "Km": v.get("kilometrage") or 0,
                }
                for v in vehicules
            ],
            use_container_width=True,
            hide_index=True,
        )

        options = {v["id"]: repo.libelle_vehicule_client(v) for v in vehicules}
        choix = st.selectbox(
            "Ouvrir une fiche véhicule", list(options), format_func=options.get,
            index=None, placeholder="Choisir…",
        )
        if choix is not None:
            vid = choix
            v = repo.vehicule(vid)
            if not v:
                st.error("Véhicule introuvable.")
                st.stop()
            client = repo.client(v["client_id"]) if v.get("client_id") else None
            ordres = repo.ordres_vehicule(vid)

            st.divider()
            k1, k2, k3 = st.columns(3)
            k1.metric("Interventions", len(ordres))
            k2.metric("Kilométrage", f"{v.get('kilometrage') or 0} km")
            k3.metric("Batterie", f"{_float(v.get('tension_batterie')):g} V")

            gauche, droite = st.columns([1, 1])
            with gauche:
                st.markdown("#### Fiche technique")
                st.markdown(
                    f"**{v['marque']} {v.get('modele') or ''}**  \n"
                    f"Type : {v.get('type_engin')}  \n"
                    f"N° série : `{v.get('numero_serie') or '—'}`  \n"
                    f"Année : {v.get('annee') or '—'} · Couleur : {v.get('couleur') or '—'}  \n"
                    f"Client : {ui.libelle_client(client) if client else '—'}"
                )
                if v.get("notes"):
                    st.info(v["notes"])

                with st.expander("Modifier le véhicule"):
                    with st.form(f"edit_veh_{vid}"):
                        c1, c2 = st.columns(2)
                        marque = c1.text_input("Marque", value=v["marque"])
                        modele = c2.text_input("Modèle", value=v.get("modele") or "")
                        serie = c1.text_input("N° de série", value=v.get("numero_serie") or "")
                        immat = c2.text_input("Immatriculation", value=v.get("immatriculation") or "")
                        type_engin = c1.selectbox(
                            "Type", ui.TYPES_ENGIN,
                            index=ui.TYPES_ENGIN.index(v.get("type_engin")) if v.get("type_engin") in ui.TYPES_ENGIN else 0,
                        )
                        annee = c2.number_input(
                            "Année", 2000, 2100,
                            min(2100, max(2000, int(_float(v.get("annee"), 2023)))),
                        )
                        km = c1.number_input(
                            "Kilométrage", 0, 500000,
                            min(500000, max(0, int(_float(v.get("kilometrage"))))), step=100,
                        )
                        tension = c2.number_input(
                            "Tension (V)", 0.0, 120.0,
                            min(120.0, max(0.0, _float(v.get("tension_batterie"), 36.0))),
                        )
                        couleur = c1.text_input("Couleur", value=v.get("couleur") or "")
                        notes = st.text_area("Notes", value=v.get("notes") or "")
                        if st.form_submit_button("Enregistrer", type="primary"):
                            executer(
                                """UPDATE vehicules SET marque=?, modele=?, type_engin=?, numero_serie=?,
                                   immatriculation=?, annee=?, kilometrage=?, tension_batterie=?,
                                   couleur=?, notes=? WHERE id=?""",
                                (marque, modele, type_engin, serie, immat, int(annee), int(km),
                                 float(tension), couleur, notes, vid),
                            )
                            st.success("Véhicule mis à jour.")
                            st.rerun()

            with droite:
                st.markdown("#### Historique des interventions")
                if ordres:
                    for o in ordres:
                        st.markdown(
                            f"{ui.badge(o['statut'])} **{o['numero']}** — {ui.date_fr(o.get('date_reception'))}  \n"
                            f"<span style='color:#94a3b8;font-size:.8rem'>{(o.get('symptomes') or '')[:110]}</span>",
                            unsafe_allow_html=True,
                        )
                else:
                    st.caption("Aucune intervention pour ce véhicule.")

                st.markdown("#### Pièces compatibles")
                if v.get("marque"):
                    pieces = parts.rechercher_pieces(marque=v["marque"], modele=v.get("modele") or "")
                    if pieces:
                        for p in pieces[:5]:
                            st.markdown(
                                f"<span style='font-size:.84rem'>**{p['designation']}** "
                                f"<span style='color:#7dd3fc'>{p['reference']}</span> — "
                                f"{ui.euros(p['prix_vente'])} · stock {p['stock']}</span>",
                                unsafe_allow_html=True,
                            )
                    else:
                        st.caption("Aucune compatibilité référencée pour ce modèle.")
