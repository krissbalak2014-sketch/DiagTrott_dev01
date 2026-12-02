"""Diagnostic & pannes : assistant IA, diagnostic guidé, codes constructeur, base."""
import html
import json

import streamlit as st

from core import diagnostic as diag, opencode_client as ia, parts, repo, ui
from core.db import definir_parametre, parametre
from core.parts import image_data_uri

ui.entete("Diagnostic & pannes", "Assistant IA OpenCode, diagnostic guidé et base de connaissances.")

etat = ia.etat_connexion()
ia_actif = parametre("opencode_actif", "1") == "1"
col_toggle, col_statut = st.columns([1, 3])
with col_toggle:
    nouvel_etat = st.toggle("Assistant IA actif", value=ia_actif, key="toggle_ia_diag")
    if nouvel_etat != ia_actif:
        definir_parametre("opencode_actif", "1" if nouvel_etat else "0")
        st.rerun()
if etat["disponible"] and nouvel_etat:
    st.success(f"OpenCode connecté — {etat['version']} · agent {etat['agent']} · modèle {etat['modele']}")
elif not nouvel_etat:
    st.info("L'assistant IA est désactivé. Activez-le pour utiliser le diagnostic automatique.")
else:
    st.warning(etat["message"])

onglet_assistant, onglet_guide, onglet_codes, onglet_base = st.tabs(
    ["Assistant IA", "Diagnostic guidé", "Codes d'erreur", "Base de pannes"]
)


# ---------------------------------------------------------------------------
# Utilitaires d'affichage
# ---------------------------------------------------------------------------

def _liste(valeur) -> list:
    """Normalise une valeur (None, str, dict, liste) en liste exploitable."""
    if valeur is None or valeur == "":
        return []
    if isinstance(valeur, (list, tuple)):
        return list(valeur)
    if isinstance(valeur, dict):
        return [valeur]
    return [valeur]


def _afficher_pieces_compatibles(marque: str, modele: str, type_panne: str = ""):
    pieces = parts.pieces_pour_panne(marque, modele, type_panne) if type_panne else parts.rechercher_pieces(marque=marque, modele=modele)
    if not pieces:
        st.caption("Aucune pièce compatible référencée.")
        return
    colonnes = st.columns(3)
    for index, p in enumerate(pieces[:6]):
        with colonnes[index % 3]:
            uri = image_data_uri(p)
            img = f'<img src="{uri}" alt="" style="width:100%;border-radius:10px">' if uri else ""
            st.markdown(
                f'<div class="carte-piece">{img}'
                f'<div class="piece-titre">{html.escape(p.get("designation") or "")}</div>'
                f'<div class="piece-ref">{html.escape(p.get("reference") or "")}</div>'
                f'<div class="piece-compat">{html.escape(p.get("categorie") or "")} · '
                f'{ui.euros(p.get("prix_vente"))} · stock {p.get("stock")}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


def _afficher_resultat_ia(resultat: dict, marque: str, modele: str):
    rep = resultat.get("reponse") or {}
    st.markdown(f"### {rep.get('titre') or 'Diagnostic'}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Confiance", f"{rep.get('confiance') or 0} %")
    c2.metric("Gravité", rep.get("gravite") or "—")
    c3.metric("Difficulté", rep.get("difficulte") or "—")
    c4.metric("Durée", rep.get("duree_estimee") or "—")
    if resultat.get("panne_creee"):
        st.success(f"Panne inconnue ajoutée automatiquement à la base locale (fiche #{resultat.get('panne_id')}).")
    else:
        st.info(f"Panne déjà connue dans la base locale (fiche #{resultat.get('panne_id')}).")
    st.markdown(f"**Synthèse** — {rep.get('resume') or ''}")
    if rep.get("symptomes"):
        with st.expander("Symptômes analysés"):
            st.write(rep["symptomes"])
    codes = _liste(rep.get("codes_erreur"))
    if codes:
        st.markdown("**Codes d'erreur** : " + ", ".join(str(x) for x in codes))
    causes = _liste(rep.get("causes_probables"))
    if causes:
        st.markdown("#### Causes probables")
        st.table(
            [
                {
                    "Cause": c.get("cause", "") if isinstance(c, dict) else (c[0] if isinstance(c, (list, tuple)) and c else c),
                    "Probabilité": c.get("probabilite", "") if isinstance(c, dict) else (c[1] if isinstance(c, (list, tuple)) and len(c) > 1 else ""),
                    "Vérification": c.get("verification", "") if isinstance(c, dict) else (c[2] if isinstance(c, (list, tuple)) and len(c) > 2 else ""),
                }
                for c in causes
            ]
        )
    tests = _liste(rep.get("procedure_test"))
    if tests:
        st.markdown("#### Procédure de test")
        for index, test in enumerate(tests, 1):
            if isinstance(test, dict):
                st.markdown(
                    f"{index}. **{test.get('test', '')}** — attendu : {test.get('attendu', '')} "
                    f"_(indice : {test.get('indice', '')})_"
                )
            elif isinstance(test, (list, tuple)):
                valeurs = list(test) + ["", "", ""]
                st.markdown(
                    f"{index}. **{valeurs[0]}** — attendu : {valeurs[1]} _(indice : {valeurs[2]})_"
                )
            else:
                st.markdown(f"{index}. {test}")
    if rep.get("solution"):
        st.info(rep["solution"])
    pieces_ia = _liste(rep.get("pieces_conseillees"))
    if pieces_ia:
        st.markdown("#### Pièces à prévoir")
        for piece in pieces_ia:
            st.markdown(f"- {piece}")
    tags = _liste(rep.get("tags"))
    if rep.get("cout_estime"):
        st.caption(f"Coût estimé : {rep['cout_estime']} · Tags : {', '.join(str(t) for t in tags)}")
    for avertissement in _liste(rep.get("avertissements")):
        st.warning(avertissement)
    sources = _liste(rep.get("sources"))
    if sources:
        st.markdown("#### Sources")
        for source in sources:
            if isinstance(source, str) and source.startswith(("http://", "https://")):
                st.markdown(f"- [{source}]({source})")
            else:
                st.markdown(f"- {source}")
    with st.expander("Réponse brute / contexte"):
        st.code(json.dumps(rep, ensure_ascii=False, indent=2), language="json")
        if resultat.get("texte"):
            st.caption("Texte brut renvoyé par OpenCode")
            st.text(resultat["texte"][:4000])
    st.markdown("#### Pièces compatibles en stock")
    _afficher_pieces_compatibles(marque, modele, rep.get("type_panne") or "")


# ---------------------------------------------------------------------------
# Assistant IA
# ---------------------------------------------------------------------------

with onglet_assistant:
    vehicules = repo.vehicules_avec_client()
    options_vehicules = {"Saisie libre": None}
    options_vehicules.update({repo.libelle_vehicule_client(v): v for v in vehicules})
    ordres = repo.ordres_tous(statuts=ui.STATUTS_ACTIFS)
    options_ordres = {"Aucun": None}
    options_ordres.update({f"{o['numero']} — {o.get('marque') or ''} {o.get('modele') or ''}": o for o in ordres})

    with st.form("form_ia_diag"):
        c1, c2 = st.columns(2)
        with c1:
            vehicule_label = st.selectbox("Véhicule concerné", list(options_vehicules), key="ia_vehicule")
            marque = st.text_input("Marque", placeholder="Xiaomi, Bosch, Bafang…", key="ia_marque")
            modele = st.text_input("Modèle", placeholder="M365, Active Line, BBS02…", key="ia_modele")
            type_engin = st.selectbox("Type d'engin", ui.TYPES_ENGIN, index=0, key="ia_type_engin")
        with c2:
            code_erreur = st.text_input("Code d'erreur affiché (optionnel)", placeholder="E02, 504, 10…", key="ia_code")
            ordre_label = st.selectbox("Rattacher à un ordre", list(options_ordres), key="ia_ordre")
            recherche_internet = st.checkbox(
                "Rechercher sur Internet (recommandé)", value=True, key="ia_internet"
            )
        symptomes = st.text_area(
            "Symptômes observés *",
            placeholder="Ex : l'assistance coupe en côte au bout de 5 minutes, voyant moteur allumé, "
            "code 504 à l'écran. Bruit de cliquetis à l'arrêt.",
            height=110,
            key="ia_symptomes",
        )
        contexte = st.text_area(
            "Contexte complémentaire",
            placeholder="Kilométrage, conditions (pluie, côte), historique, bruits, odeurs, "
            "modifications récentes…",
            height=80,
            key="ia_contexte",
        )
        lancer = st.form_submit_button("Analyser avec OpenCode", type="primary", disabled=not nouvel_etat)

    if lancer:
        v = options_vehicules[vehicule_label]
        o = options_ordres[ordre_label]
        if v and not marque.strip():
            marque = v.get("marque") or marque
        if v and not modele.strip():
            modele = v.get("modele") or modele
        if v and not type_engin:
            type_engin = v.get("type_engin") or type_engin
        if not symptomes.strip():
            st.error("Décrivez les symptômes.")
        else:
            requete = {
                "marque": marque.strip() or "Toutes marques",
                "modele": modele.strip() or "Tous modèles",
                "type_engin": type_engin,
                "type_panne": "",
                "symptomes": symptomes.strip(),
                "contexte": contexte.strip(),
                "code_erreur": code_erreur.strip(),
                "kilometrage": v.get("kilometrage") if v else None,
                "tension_batterie": v.get("tension_batterie") if v else None,
                "recherche_internet": bool(recherche_internet),
            }
            try:
                with st.spinner("OpenCode analyse la panne… (peut prendre 1 à 3 min)"):
                    resultat = ia.analyser_et_enregistrer(
                        requete, ordre_id=o["id"] if o else None, vehicule_id=v["id"] if v else None
                    )
                st.session_state["ia_resultat"] = resultat
                st.session_state["ia_requete"] = requete
                if resultat.get("erreur"):
                    from core import errors

                    errors.log_erreur("diagnostic_ia", resultat["erreur"], contexte=f"{marque} {modele}")
                else:
                    st.success("Analyse terminée.")
            except Exception as exc:
                from core import errors

                errors.log_erreur("diagnostic_ia", str(exc), contexte=f"{marque} {modele}")
                st.session_state["ia_resultat"] = {"erreur": f"Erreur inattendue : {exc}"}

    resultat = st.session_state.get("ia_resultat")
    if resultat and resultat.get("erreur"):
        st.error(resultat["erreur"])
    elif resultat:
        requete = st.session_state.get("ia_requete", {})
        _afficher_resultat_ia(resultat, requete.get("marque", ""), requete.get("modele", ""))
        if resultat.get("diagnostic_id"):
            st.caption(f"Diagnostic enregistré dans l'historique (#{resultat['diagnostic_id']}).")

    st.markdown("#### Historique des diagnostics IA")
    historique = diag.diagnostics_recents(limite=12, origine="opencode")
    if historique:
        st.dataframe(
            [
                {
                    "Date": ui.date_fr(h.get("date"), True),
                    "Véhicule": f"{h.get('marque') or ''} {h.get('modele') or ''}",
                    "Résultat": (h.get("resultat") or "")[:90],
                    "Confiance": h.get("confiance"),
                    "Nouvelle": "Oui" if h.get("nouvelle_panne") else "Non",
                    "Ordre": h.get("ordre_numero") or "—",
                }
                for h in historique
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("Aucun diagnostic IA enregistré pour l'instant.")


# ---------------------------------------------------------------------------
# Diagnostic guidé
# ---------------------------------------------------------------------------

with onglet_guide:
    c1, c2, c3 = st.columns(3)
    with c1:
        marque = st.text_input("Marque", key="guide_marque")
    with c2:
        modele = st.text_input("Modèle", key="guide_modele")
    with c3:
        type_panne = st.selectbox("Type de panne", ["Tous les types"] + ui.TYPES_PANNE, key="guide_type")
        if type_panne == "Tous les types":
            type_panne = ""
    texte = st.text_input("Recherche libre", key="guide_texte", placeholder="symptôme, code, mot-clé…")
    pannes = diag.rechercher_pannes(marque=marque, modele=modele, type_panne=type_panne, texte=texte)
    st.caption(f"{len(pannes)} fiche(s).")
    if not pannes:
        st.info("Aucune fiche ne correspond. Utilisez l'assistant IA pour enrichir la base.")
    else:
        options = {f"{p['titre']} — {p.get('marque') or ''} {p.get('modele') or ''}": p["id"] for p in pannes}
        choix = st.selectbox("Fiche", list(options), key="guide_choix")
        p = next(x for x in pannes if x["id"] == options[choix])
        st.markdown(f"### {p['titre']}")
        st.caption(f"{p.get('marque') or ''} {p.get('modele') or ''} · {p.get('type_panne') or ''} · difficulté {p.get('difficulte') or '—'} · {p.get('duree_estimee') or '—'}")
        if p.get("symptomes"):
            st.markdown("**Symptômes**")
            st.write(p["symptomes"])
        if p.get("codes_erreur"):
            st.markdown(f"**Codes d'erreur** : {p['codes_erreur']}")
        causes = _liste(p.get("causes"))
        if causes:
            st.markdown("#### Causes probables")
            st.table([
                {
                    "Cause": c.get("cause", "") if isinstance(c, dict) else (c[0] if isinstance(c, (list, tuple)) and c else c),
                    "Probabilité": c.get("probabilite", "") if isinstance(c, dict) else (c[1] if isinstance(c, (list, tuple)) and len(c) > 1 else ""),
                    "Vérification": c.get("verification", "") if isinstance(c, dict) else (c[2] if isinstance(c, (list, tuple)) and len(c) > 2 else ""),
                }
                for c in causes
            ])
        procedure = _liste(p.get("procedure"))
        if procedure:
            st.markdown("#### Procédure de test")
            for index, test in enumerate(procedure, 1):
                if isinstance(test, dict):
                    st.markdown(
                        f"{index}. **{test.get('test', '')}** — attendu : {test.get('attendu', '')} "
                        f"_(indice : {test.get('indice', '')})_"
                    )
                elif isinstance(test, (list, tuple)):
                    valeurs = list(test) + ["", "", ""]
                    st.markdown(f"{index}. **{valeurs[0]}** — attendu : {valeurs[1]} _(indice : {valeurs[2]})_")
                else:
                    st.markdown(f"{index}. {test}")
        if p.get("solution"):
            st.info(p["solution"])
        if p.get("pieces_conseillees"):
            st.caption(f"Pièces conseillées : {p['pieces_conseillees']}")
        if p.get("cout_estime"):
            st.caption(f"Coût estimé : {p['cout_estime']} · durée {p.get('duree_estimee')}")

        st.markdown("#### Pièces compatibles")
        _afficher_pieces_compatibles(p.get("marque") or "", p.get("modele") or "", p.get("type_panne") or "")

        st.markdown("#### Enregistrer ce diagnostic pour un ordre")
        ordres = repo.ordres_tous(statuts=ui.STATUTS_ACTIFS)
        if ordres:
            options_ordres = {f"{o['numero']} — {o.get('marque') or ''} {o.get('modele') or ''}": o for o in ordres}
            choix_ordre = st.selectbox("Ordre", list(options_ordres), key="guide_ordre")
            if st.button("Enregistrer le diagnostic", key="guide_enregistrer"):
                o = options_ordres[choix_ordre]
                diag.enregistrer_diagnostic(
                    ordre_id=o["id"],
                    vehicule_id=o.get("vehicule_id"),
                    panne_id=p["id"],
                    marque=p.get("marque") or "",
                    modele=p.get("modele") or "",
                    type_panne=p.get("type_panne") or "",
                    reponses={"panne_id": p["id"], "source": "guidé"},
                    resultat=p.get("titre") or "",
                    origine="local",
                )
                st.success("Diagnostic enregistré.")

    st.markdown("#### Historique des diagnostics")
    historique = diag.diagnostics_recents(limite=15)
    if historique:
        st.dataframe(
            [
                {
                    "Date": ui.date_fr(h.get("date"), True),
                    "Origine": h.get("origine"),
                    "Véhicule": f"{h.get('marque') or ''} {h.get('modele') or ''}",
                    "Résultat": (h.get("resultat") or "")[:90],
                    "Confiance": h.get("confiance"),
                }
                for h in historique
            ],
            use_container_width=True,
            hide_index=True,
        )


# ---------------------------------------------------------------------------
# Codes d'erreur
# ---------------------------------------------------------------------------

with onglet_codes:
    c1, c2, c3 = st.columns(3)
    with c1:
        marque = st.text_input("Marque", key="code_marque")
    with c2:
        modele = st.text_input("Modèle", key="code_modele")
    with c3:
        code = st.text_input("Code", key="code_code")
    texte = st.text_input("Recherche libre", key="code_texte")
    codes = diag.codes_erreur_pour(marque=marque, modele=modele, code=code, texte=texte)
    st.caption(f"{len(codes)} code(s).")
    if codes:
        st.dataframe(
            [
                {
                    "Marque": c["marque"],
                    "Modèle": c.get("modele") or "—",
                    "Code": c["code"],
                    "Libellé": c["libelle"],
                    "Gravité": c.get("gravite"),
                }
                for c in codes
            ],
            use_container_width=True,
            hide_index=True,
        )
        options = {f"{c['marque']} {c.get('modele') or ''} · {c['code']} — {c['libelle']}": c for c in codes}
        choix = st.selectbox("Détail", list(options), key="code_detail")
        c = options[choix]
        st.markdown(f"### {c['marque']} {c.get('modele') or ''} — code {c['code']}")
        st.markdown(f"**{c['libelle']}** · gravité {c.get('gravite')}")
        if c.get("description"):
            st.write(c["description"])
        if c.get("action"):
            st.info(c["action"])
        if c.get("source"):
            st.caption(f"Source : {c['source']}")

    st.markdown("#### Utiliser ce code dans l'assistant IA")
    st.caption("Copiez le code dans le champ « Code d'erreur affiché » de l'onglet Assistant IA.")


# ---------------------------------------------------------------------------
# Base de pannes (édition)
# ---------------------------------------------------------------------------

with onglet_base:
    c1, c2, c3 = st.columns(3)
    with c1:
        marque = st.text_input("Marque", key="base_marque")
    with c2:
        modele = st.text_input("Modèle", key="base_modele")
    with c3:
        type_panne = st.selectbox("Type", ["Tous les types"] + ui.TYPES_PANNE, key="base_type")
        if type_panne == "Tous les types":
            type_panne = ""
    texte = st.text_input("Recherche", key="base_texte")
    pannes = diag.rechercher_pannes(marque=marque, modele=modele, type_panne=type_panne, texte=texte)
    st.caption(f"{len(pannes)} fiche(s).")
    if pannes:
        options = {f"{p['titre']} — {p.get('marque') or ''} {p.get('modele') or ''}": p["id"] for p in pannes}
        choix = st.selectbox("Fiche", list(options), key="base_choix")
        p = next(x for x in pannes if x["id"] == options[choix])
        with st.expander("Modifier la fiche", expanded=False):
            with st.form(f"edit_panne_{p['id']}"):
                marque_e = st.text_input("Marque", value=p.get("marque") or "", key=f"edit_panne_marque_{p['id']}")
                modele_e = st.text_input("Modèle", value=p.get("modele") or "", key=f"edit_panne_modele_{p['id']}")
                type_e = st.text_input("Type de panne", value=p.get("type_panne") or "", key=f"edit_panne_type_{p['id']}")
                titre_e = st.text_input("Titre", value=p.get("titre") or "", key=f"edit_panne_titre_{p['id']}")
                symptomes_e = st.text_area("Symptômes", value=p.get("symptomes") or "", height=80, key=f"edit_panne_symptomes_{p['id']}")
                codes_e = st.text_input("Codes d'erreur", value=p.get("codes_erreur") or "", key=f"edit_panne_codes_{p['id']}")
                causes_e = st.text_area("Causes (JSON)", value=json.dumps(_liste(p.get("causes")), ensure_ascii=False), height=100, key=f"edit_panne_causes_{p['id']}")
                procedure_e = st.text_area("Procédure (JSON)", value=json.dumps(_liste(p.get("procedure")), ensure_ascii=False), height=100, key=f"edit_panne_procedure_{p['id']}")
                solution_e = st.text_area("Solution", value=p.get("solution") or "", height=100, key=f"edit_panne_solution_{p['id']}")
                pieces_e = st.text_input("Pièces conseillées", value=p.get("pieces_conseillees") or "", key=f"edit_panne_pieces_{p['id']}")
                difficulte_e = st.text_input("Difficulté", value=p.get("difficulte") or "Moyenne", key=f"edit_panne_difficulte_{p['id']}")
                duree_e = st.text_input("Durée estimée", value=p.get("duree_estimee") or "", key=f"edit_panne_duree_{p['id']}")
                cout_e = st.text_input("Coût estimé", value=p.get("cout_estime") or "", key=f"edit_panne_cout_{p['id']}")
                tags_e = st.text_input("Tags", value=p.get("tags") or "", key=f"edit_panne_tags_{p['id']}")
                if st.form_submit_button("Enregistrer", type="primary"):
                    causes_json, procedure_json = [], []
                    json_valide = True
                    try:
                        causes_json = json.loads(causes_e) if causes_e.strip() else []
                    except json.JSONDecodeError:
                        json_valide = False
                        st.error("Le champ « Causes (JSON) » n'est pas un JSON valide.")
                    try:
                        procedure_json = json.loads(procedure_e) if procedure_e.strip() else []
                    except json.JSONDecodeError:
                        json_valide = False
                        st.error("Le champ « Procédure (JSON) » n'est pas un JSON valide.")
                    if json_valide:
                        diag.mettre_a_jour_panne(
                            p["id"],
                            {
                                "marque": marque_e,
                                "modele": modele_e,
                                "type_panne": type_e,
                                "titre": titre_e,
                                "symptomes": symptomes_e,
                                "codes_erreur": codes_e,
                                "causes_probables": causes_json,
                                "procedure_test": procedure_json,
                                "solution": solution_e,
                                "pieces_conseillees": pieces_e,
                                "difficulte": difficulte_e,
                                "duree_estimee": duree_e,
                                "cout_estime": cout_e,
                                "tags": tags_e,
                                "source": p.get("source") or "OpenCode",
                                "verifie_le": p.get("verifie_le") or "",
                            },
                        )
                        st.success("Fiche mise à jour.")
                        st.rerun()

    st.markdown("#### Ajouter une panne manuellement")
    with st.form("ajout_panne", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            marque_a = st.text_input("Marque *", placeholder="Xiaomi, Bosch…", key="ajout_panne_marque")
            modele_a = st.text_input("Modèle", placeholder="M365, Active Line…", key="ajout_panne_modele")
            type_a = st.text_input("Type de panne", placeholder="Batterie / BMS", key="ajout_panne_type")
            titre_a = st.text_input("Titre *", placeholder="Autonomie effondrée", key="ajout_panne_titre")
        with c2:
            difficulte_a = st.selectbox("Difficulté", ["Facile", "Moyenne", "Difficile"], key="ajout_panne_difficulte")
            duree_a = st.text_input("Durée estimée", placeholder="1 à 2 h", key="ajout_panne_duree")
            cout_a = st.text_input("Coût estimé", placeholder="60 à 160 €", key="ajout_panne_cout")
            tags_a = st.text_input("Tags", placeholder="autonomie, batterie", key="ajout_panne_tags")
        symptomes_a = st.text_area("Symptômes", height=80, key="ajout_panne_symptomes")
        codes_a = st.text_input("Codes d'erreur", placeholder="10, 21, E02…", key="ajout_panne_codes")
        solution_a = st.text_area("Solution", height=80, key="ajout_panne_solution")
        pieces_a = st.text_input("Pièces conseillées", placeholder="Batterie 36 V 7,8 Ah, BMS 10S", key="ajout_panne_pieces")
        if st.form_submit_button("Ajouter la panne", type="primary"):
            if not marque_a.strip() or not titre_a.strip():
                st.error("La marque et le titre sont obligatoires.")
            else:
                panne_id, creee = diag.enregistrer_panne(
                    {
                        "marque": marque_a.strip(),
                        "modele": modele_a.strip() or "Tous modèles",
                        "type_panne": type_a.strip() or "À qualifier",
                        "titre": titre_a.strip(),
                        "symptomes": symptomes_a.strip(),
                        "codes_erreur": [c.strip() for c in codes_a.split(",") if c.strip()],
                        "solution": solution_a.strip(),
                        "pieces_conseillees": [p.strip() for p in pieces_a.split(",") if p.strip()],
                        "difficulte": difficulte_a,
                        "duree_estimee": duree_a.strip(),
                        "cout_estime": cout_a.strip(),
                        "tags": [t.strip() for t in tags_a.split(",") if t.strip()],
                    },
                    source="Manuel",
                )
                if creee:
                    st.success(f"Panne ajoutée (fiche #{panne_id}).")
                else:
                    st.info(f"Panne déjà existante (fiche #{panne_id}).")
                st.rerun()


# ---------------------------------------------------------------------------
# Mise à jour de la base de pannes depuis Internet
# ---------------------------------------------------------------------------

st.divider()
st.markdown("### Mise à jour de la base de pannes depuis Internet")
st.caption(
    "L'assistant IA recherche sur le web de nouvelles pannes et solutions pour les "
    "trottinettes et VAE, puis les ajoute automatiquement (dédupliquées). "
    "Peut prendre 2 à 5 minutes."
)
_dernier = parametre("derniere_maj_pannes", "")
if _dernier:
    st.caption(f"Dernière mise à jour : {ui.date_fr(_dernier)}")

_maj_marques = st.multiselect(
    "Marques à couvrir",
    ["Xiaomi", "Ninebot", "Niu", "Dualtron", "Kaabo", "Oxelo",
     "Bosch", "Shimano", "Bafang", "Toutes marques"],
    default=["Xiaomi", "Ninebot", "Niu", "Toutes marques"],
    key="diag_maj_marques",
)
_maj_vae = st.checkbox("Inclure les vélos électriques (VAE)", value=True, key="diag_maj_vae")
_maj_limite = st.slider("Nombre max de fiches", 5, 30, 10, key="diag_maj_limite")
if st.button("Lancer la mise à jour", type="primary", key="diag_btn_maj", disabled=not nouvel_etat):
    try:
        with st.spinner("Recherche en cours…"):
            _res = ia.mettre_a_jour_base_pannes(
                marques=_maj_marques, inclure_vae=_maj_vae, limite=_maj_limite
            )
        if _res.get("erreur"):
            st.error(_res["erreur"])
            from core import errors

            errors.log_erreur("mise_a_jour_pannes", _res["erreur"])
            if _res.get("texte"):
                with st.expander("Réponse brute"):
                    st.text(_res["texte"])
        else:
            st.success(
                f"{_res.get('crees', 0)} nouvelle(s) panne(s) ajoutée(s), "
                f"{_res.get('existants', 0)} déjà connue(s), sur {_res.get('total', 0)}."
            )
            if _res.get("erreurs"):
                st.warning("Erreurs : " + "; ".join(_res["erreurs"]))
            st.rerun()
    except Exception as exc:
        from core import errors

        errors.log_erreur("mise_a_jour_pannes", str(exc))
        st.error(f"Erreur inattendue : {exc}")
