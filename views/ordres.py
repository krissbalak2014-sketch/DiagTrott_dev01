"""Ordres de réparation : dépôt, diagnostic, interventions, pièces et documents."""

from __future__ import annotations

import json
import secrets
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from core import opencode_client as ia
from core import parts, repo, ui
from core.db import RACINE, executer, parametre, prochain_numero
from core.pdf import (
    atelier_depuis_parametres,
    calculer_document,
    pdf_attestation,
    pdf_bon_reception,
    pdf_etiquette,
    pdf_prise_en_charge,
)

DOSSIER_PHOTOS = RACINE / "data" / "photos" / "ordres"


def _date_iso(valeur: str | None, defaut: date | None = None) -> date:
    """Convertit une date ISO en objet date, sans jamais faire planter la page."""
    try:
        return date.fromisoformat(str(valeur)[:10]) if valeur else (defaut or date.today())
    except (TypeError, ValueError):
        return defaut or date.today()


def _pdf_safe(fabrique, *args) -> bytes | None:
    """Génère un PDF en isolant les erreurs (données incomplètes, etc.)."""
    try:
        return fabrique(*args)
    except Exception:
        return None


def _bouton_pdf(libelle: str, nom_fichier: str, fabrique, *args) -> None:
    """Affiche un bouton de téléchargement PDF, ou une note si la génération échoue."""
    donnees = _pdf_safe(fabrique, *args)
    if donnees:
        st.download_button(
            libelle,
            data=donnees,
            file_name=nom_fichier,
            mime="application/pdf",
            use_container_width=True,
        )
    else:
        st.caption(f"{libelle} indisponible pour le moment.")

ui.entete("Ordres de réparation", "Du dépôt à la restitution : diagnostic, pièces, main-d'œuvre et documents.")

onglet_suivi, onglet_nouveau = st.tabs(["Suivi & fiches", "Nouveau dossier"])


# ---------------------------------------------------------------------------
# Création
# ---------------------------------------------------------------------------

def _creer_ordre(donnees: dict) -> int:
    numero = prochain_numero("ordres", "OR")
    code = repo.prochain_code_suivi()
    return executer(
        """INSERT INTO ordres (numero, client_id, vehicule_id, statut, priorite,
                               date_reception, date_prevue, symptomes, technicien,
                               accessoires, etat_entree, frais_diagnostic, code_suivi)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (numero, donnees["client_id"], donnees["vehicule_id"], "Reçu", donnees["priorite"],
         donnees["date_reception"], donnees["date_prevue"], donnees["symptomes"],
         donnees["technicien"], json.dumps(donnees["accessoires"], ensure_ascii=False),
         donnees["etat_entree"], donnees["frais_diagnostic"], code),
    )


with onglet_nouveau:
    vehicules = repo.vehicules_avec_client()
    if not vehicules:
        st.warning("Enregistrez d'abord un client et son véhicule.")
    else:
        par_id = {v["id"]: v for v in vehicules}
        libelles = {vid: repo.libelle_vehicule_client(v) for vid, v in par_id.items()}
        with st.form("form_ordre", clear_on_submit=True):
            choix = st.selectbox(
                "Véhicule *", list(par_id), format_func=libelles.get,
                index=None, placeholder="Choisir le véhicule déposé…",
            )
            c1, c2, c3 = st.columns(3)
            with c1:
                priorite = st.selectbox("Priorité", ui.PRIORITES, index=1)
                date_reception = st.date_input("Déposé le", value=date.today())
            with c2:
                date_prevue = st.date_input("Restitution prévue", value=date.today() + timedelta(days=2))
                technicien = st.text_input("Technicien", value=parametre("technicien_courant", ""))
            with c3:
                frais_diag = st.number_input("Frais de diagnostic (€ HT)", min_value=0.0, value=0.0, step=5.0)

            symptomes = st.text_area(
                "Symptômes déclarés *",
                placeholder="Ex : coupure en montée, autonomie effondrée, frein arrière mou…",
                height=90,
            )
            c4, c5 = st.columns(2)
            with c4:
                accessoires = st.multiselect("Accessoires laissés", ui.ACCESSOIRES_DEPOT)
            with c5:
                etat = st.multiselect("État constaté à l'arrivée", ui.ETATS_ENTREE)
            etat_libre = st.text_input("Autre observation sur l'état", placeholder="Rayure sur le garde-boue…")

            valide = st.form_submit_button("Créer l'ordre de réparation", type="primary")

        if valide:
            if not choix:
                st.error("Sélectionnez un véhicule.")
            elif not symptomes.strip():
                st.error("Décrivez les symptômes.")
            else:
                v = par_id[choix]
                etat_complet = ", ".join(etat + ([etat_libre] if etat_libre.strip() else []))
                oid = _creer_ordre({
                    "client_id": v.get("client_id"),
                    "vehicule_id": v["id"],
                    "priorite": priorite,
                    "date_reception": date_reception.isoformat(),
                    "date_prevue": date_prevue.isoformat(),
                    "symptomes": symptomes.strip(),
                    "technicien": technicien.strip(),
                    "accessoires": accessoires,
                    "etat_entree": etat_complet,
                    "frais_diagnostic": float(frais_diag),
                })
                st.session_state["ordre_selectionne"] = oid
                st.success("Ordre créé. Ajoutez les photos et le diagnostic dans la fiche.")
                st.rerun()


# ---------------------------------------------------------------------------
# Suivi
# ---------------------------------------------------------------------------

def _pieces_disponibles_pour(ordre_dict: dict) -> list[dict]:
    """Pièces proposées pour un dossier.

    Les pièces compatibles avec le véhicule passent en premier, mais on
    conserve ensuite tout le catalogue : une pièce nouvellement créée sans
    fiche de compatibilité doit rester sélectionnable.
    """
    marque = ordre_dict.get("marque") or ""
    modele = ordre_dict.get("modele") or ""
    trouvees = parts.rechercher_pieces(marque=marque, modele=modele)
    if not marque and not modele:
        return trouvees
    deja = {p["id"] for p in trouvees}
    for piece in parts.rechercher_pieces():
        if piece["id"] not in deja:
            trouvees.append(piece)
    return trouvees


def _photos(ordre_dict: dict) -> list[str]:
    try:
        valeurs = json.loads(ordre_dict.get("photos") or "[]")
        return valeurs if isinstance(valeurs, list) else []
    except (TypeError, ValueError):
        return []


def _ajouter_photo(ordre_id: int, fichier) -> None:
    dossier = DOSSIER_PHOTOS / str(ordre_id)
    dossier.mkdir(parents=True, exist_ok=True)
    suffixe = Path(fichier.name).suffix.lower() or ".jpg"
    nom = f"{secrets.token_hex(6)}{suffixe}"
    (dossier / nom).write_bytes(fichier.getbuffer())
    courant = _photos(repo.ordre(ordre_id) or {})
    courant.append(nom)
    executer("UPDATE ordres SET photos = ? WHERE id = ?", (json.dumps(courant), ordre_id))


with onglet_suivi:
    recherche = st.text_input("Rechercher un ordre (n°, client, véhicule, n° série)", "")
    filtre_statut = st.multiselect("Filtrer par statut", ui.STATUTS, default=ui.STATUTS_ACTIFS)
    ordres = repo.ordres_tous(statuts=filtre_statut or None, recherche=recherche)

    if not ordres:
        st.info("Aucun ordre ne correspond aux filtres.")
        st.stop()

    st.dataframe(
        [
            {
                "N°": o["numero"],
                "Statut": o["statut"],
                "Priorité": o.get("priorite"),
                "Client": " ".join(x for x in (o.get("client_prenom"), o.get("client_nom")) if x)
                or o.get("client_societe") or "—",
                "Véhicule": " ".join(x for x in (o.get("marque"), o.get("modele")) if x) or "—",
                "Déposé le": ui.date_fr(o.get("date_reception")),
                "Prévu le": ui.date_fr(o.get("date_prevue")),
            }
            for o in ordres
        ],
        use_container_width=True,
        hide_index=True,
    )

    defaut = st.session_state.get("ordre_selectionne")
    # Options indexées par identifiant : les libellés peuvent se ressembler,
    # l'identifiant reste unique.
    options = {
        o["id"]: f"{o['numero']} — {o.get('marque') or ''} {o.get('modele') or ''}".strip()
        for o in ordres
    }
    cle_ordre = "ordre_ouvert"
    etat_ordre = st.session_state.get(cle_ordre)
    if etat_ordre not in options:
        # Sélection absente des filtres courants (ou premier affichage).
        st.session_state[cle_ordre] = (
            defaut if defaut in options else next(iter(options))
        )
    elif defaut in options and etat_ordre != defaut:
        # La sélection a été demandée ailleurs (tableau de bord, création…).
        st.session_state[cle_ordre] = defaut
    oid = st.selectbox(
        "Ouvrir un ordre", list(options), format_func=options.get, key=cle_ordre,
    )
    st.session_state["ordre_selectionne"] = oid
    o = repo.ordre(oid)
    if not o:
        st.error("Ordre introuvable.")
        st.stop()

    st.divider()
    entete_g, entete_d = st.columns([3, 1])
    with entete_g:
        st.markdown(f"### {o['numero']} &nbsp; {ui.badge(o['statut'])}", unsafe_allow_html=True)
        client = repo.client(o["client_id"]) if o.get("client_id") else None
        st.markdown(
            f"**{ui.libelle_client(client) if client else '—'}** · "
            f"{o.get('marque') or ''} {o.get('modele') or ''} "
            f"({o.get('numero_serie') or 'sans n° série'}) · priorité **{o.get('priorite')}**",
        )
    with entete_d:
        totaux = repo.totaux_ordre(oid)
        st.metric("Total estimé TTC", ui.euros(totaux["total_ttc"]))

    tabs = st.tabs(["Synthèse", "Interventions", "Pièces", "Photos & documents", "Paiement & historique"])

    with tabs[0]:
        gauche, droite = st.columns([1, 1])
        with gauche:
            st.markdown("#### Statut")
            _idx = ui.STATUTS.index(o["statut"]) if o["statut"] in ui.STATUTS else 0
            nouveau = st.selectbox("Faire évoluer le statut", ui.STATUTS, index=_idx)
            if st.button("Mettre à jour le statut", type="primary", key=f"statut_{oid}"):
                repo.changer_statut(oid, nouveau)
                # Le drapeau doit suivre le statut dans les deux sens, sinon une
                # attestation d'irréparabilité reste proposée après réouverture.
                executer(
                    "UPDATE ordres SET non_reparable = ? WHERE id = ?",
                    (1 if nouveau == "Non réparable" else 0, oid),
                )
                st.success(f"Statut : {nouveau}")
                st.rerun()

            st.markdown("#### Diagnostic & travaux")
            col_ia, _ = st.columns([1, 2])
            if col_ia.button("Analyser avec OpenCode", key=f"ia_ordre_{oid}"):
                try:
                    with st.spinner("OpenCode analyse le dossier..."):
                        res = ia.analyser_et_enregistrer(
                            {
                                "marque": o.get("marque") or "Toutes marques",
                                "modele": o.get("modele") or "Tous modèles",
                                "type_engin": o.get("type_engin") or "Trottinette",
                                "symptomes": o.get("symptomes") or "",
                                "contexte": o.get("travaux") or "",
                                "recherche_internet": True,
                            },
                            ordre_id=oid,
                            vehicule_id=o.get("vehicule_id"),
                        )
                except Exception as exc:  # binaire absent, réseau, réponse invalide…
                    res = {"erreur": f"Analyse impossible : {exc}"}
                if res.get("erreur"):
                    st.error(res["erreur"])
                else:
                    rep = res["reponse"]
                    executer(
                        "UPDATE ordres SET diagnostic = ? WHERE id = ?",
                        (rep.get("resume") or rep.get("solution") or rep.get("titre") or "", oid),
                    )
                    st.success(
                        f"Diagnostic enregistré (panne #{res.get('panne_id')}, "
                        f"{'nouvelle' if res.get('panne_creee') else 'connue'})."
                    )
                    st.rerun()
            with st.form(f"edit_ordre_{oid}"):
                diagnostic = st.text_area("Diagnostic", value=o.get("diagnostic") or "", height=90)
                travaux = st.text_area("Travaux réalisés / à réaliser", value=o.get("travaux") or "", height=90)
                c1, c2 = st.columns(2)
                mo = c1.number_input("Main-d'œuvre HT (€)", min_value=0.0,
                                     value=float(o.get("main_oeuvre_ht") or 0), step=5.0)
                remise = c2.number_input("Remise (€)", min_value=0.0,
                                         value=float(o.get("remise") or 0), step=5.0)
                frais = c1.number_input("Frais de diagnostic HT (€)", min_value=0.0,
                                        value=float(o.get("frais_diagnostic") or 0), step=5.0)
                technicien = c2.text_input("Technicien", value=o.get("technicien") or "")
                c3, c4 = st.columns(2)
                date_prevue = c3.date_input(
                    "Restitution prévue",
                    value=_date_iso(o.get("date_prevue")),
                )
                priorite_actuelle = (
                    o.get("priorite") if o.get("priorite") in ui.PRIORITES else "Normale"
                )
                priorite = c4.selectbox(
                    "Priorité", ui.PRIORITES,
                    index=ui.PRIORITES.index(priorite_actuelle),
                )
                if st.form_submit_button("Enregistrer la fiche", type="primary"):
                    executer(
                        """UPDATE ordres SET diagnostic=?, travaux=?, main_oeuvre_ht=?, remise=?,
                           frais_diagnostic=?, technicien=?, date_prevue=?, priorite=? WHERE id=?""",
                        (diagnostic, travaux, float(mo), float(remise), float(frais),
                         technicien, date_prevue.isoformat(), priorite, oid),
                    )
                    st.success("Fiche mise à jour.")
                    st.rerun()

            st.markdown("#### Dépôt")
            accessoires_actuels = repo.accessoires_liste(o)
            with st.form(f"depot_{oid}"):
                acc = st.multiselect(
                    "Accessoires laissés", ui.ACCESSOIRES_DEPOT,
                    default=[a for a in accessoires_actuels if a in ui.ACCESSOIRES_DEPOT],
                )
                etat = st.text_area("État à l'arrivée", value=o.get("etat_entree") or "", height=70)
                if st.form_submit_button("Enregistrer le dépôt"):
                    # Conserve les accessoires libres saisis hors liste standard.
                    inconnus = [a for a in accessoires_actuels if a not in ui.ACCESSOIRES_DEPOT]
                    executer(
                        "UPDATE ordres SET accessoires = ?, etat_entree = ? WHERE id = ?",
                        (json.dumps(acc + inconnus, ensure_ascii=False), etat, oid),
                    )
                    st.success("Dépôt enregistré.")
                    st.rerun()

        with droite:
            st.markdown("#### Récapitulatif")
            st.markdown(
                f"""<div style="background:#ffffff08;border:1px solid #ffffff14;border-radius:14px;padding:14px">
                <div style="display:flex;justify-content:space-between"><span>Main-d'œuvre</span><b>{ui.euros(totaux['main_oeuvre'])}</b></div>
                <div style="display:flex;justify-content:space-between"><span>Pièces</span><b>{ui.euros(totaux['pieces'])}</b></div>
                <div style="display:flex;justify-content:space-between"><span>Frais de diagnostic</span><b>{ui.euros(totaux['frais'])}</b></div>
                <hr style="border-color:#ffffff14">
                <div style="display:flex;justify-content:space-between"><span>Total HT</span><b>{ui.euros(totaux['total_ht'])}</b></div>
                <div style="display:flex;justify-content:space-between"><span>Total TTC</span><b>{ui.euros(totaux['total_ttc'])}</b></div>
                </div>""",
                unsafe_allow_html=True,
            )
            st.caption(f"Code de suivi client : `{o.get('code_suivi') or '—'}`")
            st.markdown("#### Symptômes")
            st.write(o.get("symptomes") or "—")
            st.markdown("#### Accessoires")
            st.write(", ".join(repo.accessoires_liste(o)) or "Aucun")
            if o.get("etat_entree"):
                st.markdown("#### État constaté")
                st.write(o["etat_entree"])

            atelier = atelier_depuis_parametres(parametre)
            client_dict = {
                "nom": o.get("client_nom"), "prenom": o.get("client_prenom"),
                "societe": o.get("client_societe"), "telephone": o.get("client_tel"),
                "email": o.get("client_email"), "adresse": o.get("client_adresse"),
                "code_postal": o.get("client_cp"), "ville": o.get("client_ville"),
            }
            vehicule_dict = {
                "marque": o.get("marque"), "modele": o.get("modele"),
                "numero_serie": o.get("numero_serie"), "type_engin": o.get("type_engin"),
                "kilometrage": o.get("kilometrage"),
            }
            accessoires = repo.accessoires_liste(o)
            _bouton_pdf(
                "📄 Bon de prise en charge (PDF)",
                f"prise_en_charge_{o['numero']}.pdf",
                pdf_prise_en_charge, o, client_dict, vehicule_dict, atelier, accessoires,
            )
            _bouton_pdf(
                "🏷️ Étiquette à coller sur le scooter (PDF)",
                f"etiquette_{o['numero']}.pdf",
                pdf_etiquette, o, client_dict, vehicule_dict, atelier,
            )
            _bouton_pdf(
                "🧾 Bon de réception client (PDF)",
                f"bon_reception_{o['numero']}.pdf",
                pdf_bon_reception, o, client_dict, vehicule_dict, atelier, accessoires,
            )
            if o.get("non_reparable") or o["statut"] == "Non réparable":
                _bouton_pdf(
                    "📄 Attestation d'irréparabilité (PDF)",
                    f"attestation_{o['numero']}.pdf",
                    pdf_attestation, o, client_dict, vehicule_dict, atelier,
                )

    with tabs[1]:
        st.markdown("#### Interventions")
        for it in repo.interventions(oid):
            st.markdown(
                f"**{ui.date_fr(it.get('date'))}** — {it.get('description')}  \n"
                f"<span style='color:#94a3b8;font-size:.8rem'>{it.get('duree_min') or 0} min · "
                f"{it.get('technicien') or '—'}</span>",
                unsafe_allow_html=True,
            )
        with st.form(f"add_inter_{oid}", clear_on_submit=True):
            description = st.text_area("Description de l'intervention", height=70)
            c1, c2, c3 = st.columns(3)
            duree = c1.number_input("Durée (min)", min_value=0, value=30, step=5)
            tech = c2.text_input("Technicien", value=o.get("technicien") or "")
            jour = c3.date_input("Date", value=date.today())
            if st.form_submit_button("Ajouter l'intervention", type="primary"):
                if not description.strip():
                    st.error("Décrivez l'intervention.")
                else:
                    executer(
                        "INSERT INTO interventions (ordre_id, date, description, duree_min, technicien) "
                        "VALUES (?,?,?,?,?)",
                        (oid, jour.isoformat(), description.strip(), int(duree), tech.strip()),
                    )
                    st.success("Intervention ajoutée.")
                    st.rerun()

    with tabs[2]:
        st.markdown("#### Pièces utilisées")
        lignes_pieces = repo.pieces_ordre(oid)
        if lignes_pieces:
            st.dataframe(
                [
                    {
                        "Référence": p["reference"],
                        "Désignation": p["designation"],
                        "Qté": p["quantite"],
                        "P.U. HT": ui.euros(p["prix_unitaire"]),
                        "Total HT": ui.euros(float(p["quantite"] or 0) * float(p["prix_unitaire"] or 0)),
                    }
                    for p in lignes_pieces
                ],
                use_container_width=True,
                hide_index=True,
            )
            for p in lignes_pieces:
                if st.button(f"Retirer {p['reference']} (remise en stock)", key=f"del_piece_{p['id']}"):
                    executer("DELETE FROM ordre_pieces WHERE id = ?", (p["id"],))
                    repo.mouvement_stock(p["piece_id"], "Entrée", int(p["quantite"] or 0),
                                         f"Retrait ordre {o['numero']}", oid)
                    st.success("Pièce retirée et remise en stock.")
                    st.rerun()
        else:
            st.caption("Aucune pièce associée.")

        st.markdown("#### Ajouter une pièce compatible")
        pieces = _pieces_disponibles_pour(o)
        if not pieces:
            st.info("Aucune pièce en catalogue.")
        else:
            labels = {
                p["id"]: f"{p['designation']} · {p['reference']} · "
                         f"{ui.euros(p['prix_vente'])} · stock {p['stock']}"
                for p in pieces
            }
            with st.form(f"add_piece_{oid}"):
                choix_piece = st.selectbox("Pièce", list(labels), format_func=labels.get)
                c1, c2 = st.columns(2)
                qte = c1.number_input("Quantité", min_value=1, value=1, step=1)
                prix = c2.number_input("Prix de vente HT", min_value=0.0, value=0.0, step=1.0)
                if st.form_submit_button("Ajouter au dossier", type="primary"):
                    piece = next(p for p in pieces if p["id"] == choix_piece)
                    prix_final = float(prix) if prix > 0 else float(piece["prix_vente"] or 0)
                    if int(qte) > int(piece["stock"] or 0):
                        st.error(
                            f"Stock insuffisant : {piece['stock']} disponible(s). "
                            "Enregistrez une entrée de stock ou commandez la pièce."
                        )
                    else:
                        executer(
                            "INSERT INTO ordre_pieces (ordre_id, piece_id, quantite, prix_unitaire) "
                            "VALUES (?,?,?,?)",
                            (oid, piece["id"], int(qte), prix_final),
                        )
                        repo.mouvement_stock(piece["id"], "Sortie", -int(qte),
                                             f"Ordre {o['numero']}", oid)
                        st.success("Pièce ajoutée, stock mis à jour.")
                        st.rerun()

        st.markdown("#### Suggestions issues du diagnostic")
        if o.get("diagnostic"):
            st.caption(o["diagnostic"])

    with tabs[3]:
        st.markdown("#### Photos du véhicule")
        photos = _photos(o)
        if photos:
            colonnes = st.columns(4)
            for i, nom in enumerate(photos):
                chemin = DOSSIER_PHOTOS / str(oid) / nom
                with colonnes[i % 4]:
                    if chemin.exists():
                        st.image(str(chemin), use_container_width=True)
                    else:
                        st.caption("Photo manquante")
                    if st.button("Supprimer", key=f"del_photo_{oid}_{nom}"):
                        restantes = [p for p in photos if p != nom]
                        executer("UPDATE ordres SET photos = ? WHERE id = ?",
                                 (json.dumps(restantes), oid))
                        if chemin.exists():
                            chemin.unlink()
                        st.rerun()
        else:
            st.caption("Aucune photo. Photographiez l'état du véhicule au dépôt.")

        televersees = st.file_uploader(
            "Ajouter des photos", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True,
            key=f"upload_{oid}",
        )
        if televersees and st.button("Enregistrer les photos", key=f"save_photos_{oid}"):
            for fichier in televersees:
                _ajouter_photo(oid, fichier)
            st.success(f"{len(televersees)} photo(s) enregistrée(s).")
            st.rerun()

        st.markdown("#### Documents liés")
        docs = repo.documents_ordre(oid)
        if docs:
            for d in docs:
                totaux_doc = calculer_document(d, repo.lignes_document(d["id"]))
                st.markdown(
                    f"{ui.badge(d['statut'])} **{d['numero']}** · {d['type'].capitalize()} · "
                    f"{ui.euros(totaux_doc['total_ttc'])} TTC"
                )
        else:
            st.caption("Aucun devis ni facture.")

        c1, c2 = st.columns(2)
        if c1.button("Créer un devis", key=f"creer_devis_{oid}", use_container_width=True):
            doc_id = repo.creer_document_depuis_ordre(oid, "devis")
            st.session_state["document_selectionne"] = doc_id
            st.success("Devis créé (brouillon).")
            st.switch_page("views/documents.py")
        if c2.button("Créer une facture", key=f"creer_fact_{oid}", use_container_width=True):
            doc_id = repo.creer_document_depuis_ordre(oid, "facture")
            st.session_state["document_selectionne"] = doc_id
            st.success("Facture créée (brouillon).")
            st.switch_page("views/documents.py")

    with tabs[4]:
        st.markdown("#### Paiements et documents")
        docs = repo.documents_ordre(oid)
        if not docs:
            st.info("Créez un devis ou une facture pour enregistrer un paiement.")
        for d in docs:
            totaux_doc = calculer_document(d, repo.lignes_document(d["id"]))
            with st.expander(f"{d['numero']} · {d['type']} · {d['statut']} · {ui.euros(totaux_doc['total_ttc'])} TTC"):
                st.write(
                    f"Total HT {ui.euros(totaux_doc['total_ht'])} · TVA {ui.euros(totaux_doc['total_tva'])} "
                    f"· Acompte {ui.euros(totaux_doc['acompte'])} · Payé {ui.euros(totaux_doc['paye'])} "
                    f"· Reste {ui.euros(totaux_doc['reste'])}"
                )
                with st.form(f"paiement_{d['id']}"):
                    c1, c2 = st.columns(2)
                    acompte = c1.number_input("Acompte (€)", min_value=0.0,
                                             value=float(d.get("acompte") or 0), step=10.0)
                    paye = c2.number_input("Montant payé (€)", min_value=0.0,
                                           value=float(d.get("paye") or 0), step=10.0)
                    modes = ["Non renseigné", "CB", "Espèces", "Virement", "Chèque"]
                    mode_actuel = d.get("mode_paiement") or "Non renseigné"
                    mode = st.selectbox(
                        "Mode de paiement", modes,
                        index=modes.index(mode_actuel) if mode_actuel in modes else 0,
                    )
                    if st.form_submit_button("Enregistrer le paiement"):
                        executer(
                            "UPDATE documents SET acompte=?, paye=?, mode_paiement=? WHERE id=?",
                            (float(acompte), float(paye),
                             "" if mode == "Non renseigné" else mode, d["id"]),
                        )
                        st.success("Paiement enregistré.")
                        st.rerun()

        st.markdown("#### Historique du dossier")
        st.markdown(
            f"- Créé le **{ui.date_fr(o.get('cree_le'), True)}**\n"
            f"- Déposé le **{ui.date_fr(o.get('date_reception'))}**\n"
            f"- Restitution prévue le **{ui.date_fr(o.get('date_prevue'))}**\n"
            f"- Clôturé le **{ui.date_fr(o.get('date_cloture'))}**"
        )
        if st.button("Supprimer le dossier", key=f"del_ordre_{oid}"):
            st.session_state["confirmation_suppression"] = oid
        if st.session_state.get("confirmation_suppression") == oid:
            st.warning("Cette action supprime l'ordre, ses interventions et ses lignes de pièces.")
            if st.button("Confirmer la suppression", type="primary", key=f"conf_del_{oid}"):
                executer("DELETE FROM ordres WHERE id = ?", (oid,))
                st.session_state.pop("confirmation_suppression", None)
                st.session_state.pop("ordre_selectionne", None)
                st.success("Dossier supprimé.")
                st.rerun()
