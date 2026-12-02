"""Fiches clients : recherche, création, modification et historique."""

import streamlit as st

from core import repo, ui
from core.db import executer
from core.pdf import calculer_document

ui.entete("Clients", "Coordonnées, historique des véhicules et des réparations.")

onglet_liste, onglet_ajout = st.tabs(["Liste & fiches", "Nouveau client"])

with onglet_ajout:
    with st.form("form_client", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            nom = st.text_input("Nom *", placeholder="Martin")
            prenom = st.text_input("Prénom", placeholder="Julie")
            societe = st.text_input("Société", placeholder="Scoot'Express")
            email = st.text_input("E-mail")
        with c2:
            telephone = st.text_input("Téléphone")
            adresse = st.text_input("Adresse")
            cp = st.text_input("Code postal")
            ville = st.text_input("Ville")
        notes = st.text_area("Notes", placeholder="Préférences de contact, informations utiles…")
        valide = st.form_submit_button("Créer le client", type="primary")
    if valide:
        if not nom.strip():
            st.error("Le nom est obligatoire.")
        else:
            executer(
                """INSERT INTO clients (nom, prenom, societe, email, telephone, adresse,
                                        code_postal, ville, notes)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (nom.strip(), prenom.strip(), societe.strip(), email.strip(), telephone.strip(),
                 adresse.strip(), cp.strip(), ville.strip(), notes.strip()),
            )
            st.success(f"Client {prenom} {nom} créé.")
            st.rerun()

with onglet_liste:
    recherche = st.text_input("Rechercher (nom, société, téléphone, e-mail)", "")
    clients = repo.clients_tous()
    if recherche:
        motif = recherche.lower()
        clients = [
            c for c in clients
            if motif in " ".join(str(c.get(k) or "") for k in
                                 ("nom", "prenom", "societe", "telephone", "email", "ville")).lower()
        ]

    if not clients:
        st.info("Aucun client ne correspond à la recherche.")
    else:
        tableau = [
            {
                "Nom": " ".join(x for x in (c.get("prenom"), c.get("nom")) if x),
                "Société": c.get("societe") or "",
                "Téléphone": c.get("telephone") or "",
                "E-mail": c.get("email") or "",
                "Ville": c.get("ville") or "",
                "Véhicules": len(repo.vehicules_tous(c["id"])),
            }
            for c in clients
        ]
        st.dataframe(tableau, use_container_width=True, hide_index=True)

        # Options indexées par identifiant : deux clients homonymes de la même
        # ville ne peuvent pas se masquer mutuellement dans la liste.
        options = {
            c["id"]: f"{c['nom']} {c.get('prenom') or ''} — {c.get('ville') or ''}".strip()
            for c in clients
        }
        choix = st.selectbox(
            "Ouvrir une fiche", list(options), format_func=options.get,
            index=None, placeholder="Choisir un client…",
        )
        if choix is not None:
            cid = choix
            client = repo.client(cid)
            if not client:
                st.error("Client introuvable.")
                st.stop()

            st.divider()
            vehicules = repo.vehicules_tous(cid)
            ordres = repo.ordres_client(cid)
            docs = [d for d in repo.documents_tous() if d.get("client_id") == cid]
            ca = sum(
                calculer_document(d, repo.lignes_document(d["id"]))["total_ttc"]
                for d in docs if d["type"] == "facture" and d["statut"] not in ("Brouillon", "Annulé")
            )

            k1, k2, k3 = st.columns(3)
            k1.metric("Véhicules", len(vehicules))
            k2.metric("Ordres", len(ordres))
            k3.metric("CA facturé", ui.euros(ca))

            gauche, droite = st.columns([1, 1])
            with gauche:
                st.markdown("#### Coordonnées")
                st.markdown(
                    f"**{client['prenom'] or ''} {client['nom']}**  \n"
                    f"{client.get('societe') or ''}  \n"
                    f"{client.get('adresse') or ''}  \n"
                    f"{client.get('code_postal') or ''} {client.get('ville') or ''}  \n"
                    f"📞 {client.get('telephone') or '—'}  \n"
                    f"✉️ {client.get('email') or '—'}"
                )
                if client.get("notes"):
                    st.info(client["notes"])

                with st.expander("Modifier la fiche"):
                    with st.form(f"edit_client_{cid}"):
                        nom = st.text_input("Nom", value=client["nom"])
                        prenom = st.text_input("Prénom", value=client.get("prenom") or "")
                        societe = st.text_input("Société", value=client.get("societe") or "")
                        email = st.text_input("E-mail", value=client.get("email") or "")
                        telephone = st.text_input("Téléphone", value=client.get("telephone") or "")
                        adresse = st.text_input("Adresse", value=client.get("adresse") or "")
                        cp = st.text_input("Code postal", value=client.get("code_postal") or "")
                        ville = st.text_input("Ville", value=client.get("ville") or "")
                        notes = st.text_area("Notes", value=client.get("notes") or "")
                        if st.form_submit_button("Enregistrer", type="primary"):
                            executer(
                                """UPDATE clients SET nom=?, prenom=?, societe=?, email=?, telephone=?,
                                   adresse=?, code_postal=?, ville=?, notes=? WHERE id=?""",
                                (nom, prenom, societe, email, telephone, adresse, cp, ville, notes, cid),
                            )
                            st.success("Fiche mise à jour.")
                            st.rerun()

                with st.expander("Supprimer le client"):
                    st.warning(
                        "La suppression efface aussi les véhicules du client. "
                        "Les ordres et l'historique de facturation sont conservés mais détachés du client."
                    )
                    confirme = st.checkbox("Je confirme la suppression", key=f"del_{cid}")
                    if st.button("Supprimer définitivement", disabled=not confirme, key=f"btn_del_{cid}"):
                        executer("DELETE FROM clients WHERE id = ?", (cid,))
                        st.success("Client supprimé.")
                        st.rerun()

            with droite:
                st.markdown("#### Véhicules")
                if vehicules:
                    for v in vehicules:
                        st.markdown(
                            f"**{v['marque']} {v.get('modele') or ''}** · {v.get('type_engin')}  \n"
                            f"<span style='color:#94a3b8;font-size:.8rem'>N° {v.get('numero_serie') or '—'} · "
                            f"{v.get('kilometrage') or 0} km</span>",
                            unsafe_allow_html=True,
                        )
                else:
                    st.caption("Aucun véhicule enregistré.")
                if st.button("Ajouter un véhicule", key=f"add_veh_{cid}"):
                    st.session_state["client_pour_vehicule"] = cid
                    st.switch_page("views/vehicules.py")

                st.markdown("#### Derniers ordres")
                if ordres:
                    for o in ordres[:8]:
                        st.markdown(
                            f"{ui.badge(o['statut'])} **{o['numero']}** — {ui.date_fr(o.get('date_reception'))}  \n"
                            f"<span style='color:#94a3b8;font-size:.8rem'>"
                            f"{(o.get('symptomes') or '')[:90]}</span>",
                            unsafe_allow_html=True,
                        )
                else:
                    st.caption("Aucune intervention.")
