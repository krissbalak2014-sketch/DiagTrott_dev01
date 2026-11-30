"""Planning : rendez-vous, semaine et création de RDV."""
from datetime import date, timedelta, datetime

import streamlit as st

from core import repo, ui
from core.db import executer

ui.entete("Planning", "Rendez-vous atelier, semaine et création de créneaux.")

onglet_semaine, onglet_ajout = st.tabs(["Semaine", "Nouveau rendez-vous"])


def _debut_semaine(jour: date) -> date:
    return jour - timedelta(days=jour.weekday())


with onglet_ajout:
    clients = repo.clients_tous()
    vehicules = repo.vehicules_avec_client()
    if not clients:
        st.warning("Créez d'abord un client.")
    else:
        options_clients = {f"{c['nom']} {c.get('prenom') or ''}": c["id"] for c in clients}
        options_vehicules = {"Aucun": None}
        options_vehicules.update({repo.libelle_vehicule_client(v): v["id"] for v in vehicules})
        with st.form("form_rdv", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                client_label = st.selectbox("Client", list(options_clients))
                vehicule_label = st.selectbox("Véhicule", list(options_vehicules))
                jour = st.date_input("Jour", value=date.today())
            with c2:
                heure = st.time_input("Heure", value=datetime.strptime("09:00", "%H:%M").time())
                duree = st.number_input("Durée (min)", min_value=15, value=60, step=15)
            motif = st.text_input("Motif", placeholder="Dépôt, contrôle, remise…")
            notes = st.text_area("Notes", height=60)
            if st.form_submit_button("Créer le rendez-vous", type="primary"):
                debut = datetime.combine(jour, heure).isoformat(timespec="minutes")
                executer(
                    """INSERT INTO rendez_vous (client_id, vehicule_id, debut, duree_min, motif, statut, notes)
                       VALUES (?,?,?,?,?,?,?)""",
                    (options_clients[client_label], options_vehicules[vehicule_label], debut,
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
    if c1.button("← Semaine précédente"):
        st.session_state["semaine_ref"] = debut - timedelta(days=7)
        st.rerun()
    if c2.button("Semaine suivante →"):
        st.session_state["semaine_ref"] = debut + timedelta(days=7)
        st.rerun()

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
                        f"{'· ' + vehicule if vehicule else ''} &nbsp; {ui.badge(r['statut'])}",
                        unsafe_allow_html=True,
                    )
                with col2:
                    nouveau = st.selectbox(
                        "Statut", ["Prévu", "Confirmé", "Honoré", "Absent", "Annulé"],
                        index=["Prévu", "Confirmé", "Honoré", "Absent", "Annulé"].index(r["statut"]) if r["statut"] in ["Prévu", "Confirmé", "Honoré", "Absent", "Annulé"] else 0,
                        key=f"statut_rdv_{r['id']}",
                    )
                    if nouveau != r["statut"]:
                        executer("UPDATE rendez_vous SET statut = ? WHERE id = ?", (nouveau, r["id"]))
                        st.rerun()
                    if st.button("Supprimer", key=f"del_rdv_{r['id']}"):
                        executer("DELETE FROM rendez_vous WHERE id = ?", (r["id"],))
                        st.rerun()
