"""Planning : rendez-vous, semaine et création de RDV."""
from datetime import date, datetime, time, timedelta

import streamlit as st

from core import repo, ui
from core.db import executer

ui.entete("Planning", "Rendez-vous atelier, semaine et création de créneaux.")

onglet_semaine, onglet_ajout = st.tabs(["Semaine", "Nouveau rendez-vous"])


def _debut_semaine(jour: date) -> date:
    return jour - timedelta(days=jour.weekday())


def _decaler_semaine(delta_jours: int) -> None:
    """Callback : décale la semaine affichée avant l'instanciation du widget."""
    base = st.session_state.get("semaine_ref") or date.today()
    if isinstance(base, datetime):
        base = base.date()
    st.session_state["semaine_ref"] = base + timedelta(days=delta_jours)


with onglet_ajout:
    clients = repo.clients_tous()
    tous_vehicules = repo.vehicules_avec_client()
    if not clients:
        st.warning("Créez d'abord un client.")
    else:
        # Le client est choisi hors du formulaire pour pouvoir filtrer ses
        # véhicules : sinon on peut créer un RDV pour le véhicule d'un autre
        # client sans s'en apercevoir.
        ids_clients = [c["id"] for c in clients]
        libelles_clients = {c["id"]: ui.libelle_client(c) for c in clients}
        client_id = st.selectbox(
            "Client", ids_clients,
            format_func=lambda i: libelles_clients.get(i, str(i)),
            key="rdv_client",
        )
        vehicules = [v for v in tous_vehicules if v.get("client_id") == client_id]
        ids_vehicules = [0] + [v["id"] for v in vehicules]
        libelles_vehicules = {0: "Aucun véhicule"}
        libelles_vehicules.update(
            {v["id"]: repo.libelle_vehicule_client(v) for v in vehicules}
        )
        if not vehicules:
            st.caption("Ce client n'a pas encore de véhicule enregistré.")
        with st.form("form_rdv", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                vehicule_id = st.selectbox(
                    "Véhicule", ids_vehicules,
                    format_func=lambda i: libelles_vehicules.get(i, "Aucun véhicule"),
                )
                jour = st.date_input("Jour", value=date.today())
            with c2:
                heure = st.time_input("Heure", value=time(9, 0))
                duree = st.number_input("Durée (min)", min_value=15, value=60, step=15)
            motif = st.text_input("Motif", placeholder="Dépôt, contrôle, remise…")
            notes = st.text_area("Notes", height=60)
            if st.form_submit_button("Créer le rendez-vous", type="primary"):
                debut = datetime.combine(jour, heure).isoformat(timespec="minutes")
                executer(
                    """INSERT INTO rendez_vous (client_id, vehicule_id, debut, duree_min, motif, statut, notes)
                       VALUES (?,?,?,?,?,?,?)""",
                    (client_id, vehicule_id or None, debut,
                     int(duree), motif.strip(), "Prévu", notes.strip()),
                )
                st.success("Rendez-vous créé.")
                st.rerun()


with onglet_semaine:
    jour_ref = st.date_input("Semaine du", value=date.today(), key="semaine_ref")
    debut = _debut_semaine(jour_ref)
    fin = debut + timedelta(days=6)
    st.caption(f"Du {ui.date_fr(debut.isoformat())} au {ui.date_fr(fin.isoformat())}")
    rdvs = repo.rendez_vous_entre(debut.isoformat(), fin.isoformat())

    c1, c2 = st.columns(2)
    # on_click : le session_state du widget est modifié avant sa création,
    # ce qui évite l'erreur « cannot be modified after the widget ... ».
    c1.button(
        "← Semaine précédente", on_click=_decaler_semaine, args=(-7,),
        use_container_width=True,
    )
    c2.button(
        "Semaine suivante →", on_click=_decaler_semaine, args=(7,),
        use_container_width=True,
    )

    if not rdvs:
        st.info("Aucun rendez-vous cette semaine.")
    else:
        par_jour: dict[str, list] = {}
        for r in rdvs:
            par_jour.setdefault(str(r["debut"])[:10], []).append(r)
        for jour_iso in sorted(par_jour):
            st.markdown(f"#### {ui.date_fr(jour_iso)}")
            for r in par_jour[jour_iso]:
                heure = str(r["debut"])[11:16]
                nom = " ".join(x for x in (r.get("client_prenom"), r.get("client_nom")) if x) or r.get("client_societe") or "—"
                vehicule = " ".join(x for x in (r.get("marque"), r.get("modele")) if x) or ""
                col1, col2 = st.columns([4, 1])
                with col1:
                    st.markdown(
                        f"**{heure}** · {nom} · {r.get('motif') or 'RDV'} · {r.get('duree_min')} min "
                        f"{'· ' + vehicule if vehicule else ''} &nbsp; {ui.badge(r.get('statut'))}",
                        unsafe_allow_html=True,
                    )
                with col2:
                    statut_actuel = r.get("statut")
                    nouveau = st.selectbox(
                        "Statut", ui.STATUTS_RDV,
                        index=ui.STATUTS_RDV.index(statut_actuel)
                        if statut_actuel in ui.STATUTS_RDV else 0,
                        key=f"statut_rdv_{r['id']}",
                    )
                    if nouveau != statut_actuel:
                        executer("UPDATE rendez_vous SET statut = ? WHERE id = ?", (nouveau, r["id"]))
                        st.rerun()
                    if st.button("Supprimer", key=f"del_rdv_{r['id']}"):
                        executer("DELETE FROM rendez_vous WHERE id = ?", (r["id"],))
                        st.rerun()
