"""Paramètres de l'atelier, de l'assistant IA et sauvegarde."""

import json
import uuid
import sqlite3

import streamlit as st

from core import ui, opencode_client as ia
from core.db import CHEMIN_DB, definir_parametre, parametre, sauvegarde_sqlite


def _index(valeurs: list, cible, defaut: int = 0) -> int:
    """Index de ``cible`` dans ``valeurs``, ou ``defaut`` si absent."""
    try:
        return valeurs.index(cible)
    except (ValueError, AttributeError):
        return defaut


def _parametre_float(cle: str, defaut: float, mini: float | None = None,
                     maxi: float | None = None) -> float:
    """Lit un paramètre numérique en bornant la valeur pour les widgets."""
    try:
        valeur = float(parametre(cle, str(defaut)) or defaut)
    except (TypeError, ValueError):
        valeur = float(defaut)
    if mini is not None:
        valeur = max(mini, valeur)
    if maxi is not None:
        valeur = min(maxi, valeur)
    return valeur


def _parametre_int(cle: str, defaut: int, mini: int | None = None,
                   maxi: int | None = None) -> int:
    return int(round(_parametre_float(cle, float(defaut), mini, maxi)))


ui.entete("Paramètres & sauvegarde", "Identité de l'atelier, assistant IA et données.")

onglet_atelier, onglet_intl, onglet_ia, onglet_donnees, onglet_erreurs, onglet_mise_en_page, onglet_modeles_pos = st.tabs(
    ["Atelier", "Langue & taxes", "Assistant IA (OpenCode)", "Données", "Journal des erreurs", "Mise en page des formulaires", "Modèles POS"]
)


# ---------------------------------------------------------------------------
# Atelier
# ---------------------------------------------------------------------------

with onglet_atelier:
    with st.form("form_atelier"):
        nom = st.text_input("Nom de l'atelier", value=parametre("atelier_nom", "Atelier EDPM"))
        adresse = st.text_input("Adresse", value=parametre("atelier_adresse", ""))
        cp = st.text_input("Code postal", value=parametre("atelier_cp", ""))
        ville = st.text_input("Ville", value=parametre("atelier_ville", ""))
        tel = st.text_input("Téléphone", value=parametre("atelier_tel", ""))
        email = st.text_input("E-mail", value=parametre("atelier_email", ""))
        siret = st.text_input("SIRET", value=parametre("atelier_siret", ""))
        tva = st.text_input("N° TVA", value=parametre("atelier_tva", ""))
        iban = st.text_input("IBAN", value=parametre("atelier_iban", ""))
        mentions_devis = st.text_area("Mentions devis", value=parametre("mentions_devis", ""), height=80)
        mentions_facture = st.text_area("Mentions facture", value=parametre("mentions_facture", ""), height=80)
        if st.form_submit_button("Enregistrer", type="primary"):
            definir_parametre("atelier_nom", nom)
            definir_parametre("atelier_adresse", adresse)
            definir_parametre("atelier_cp", cp)
            definir_parametre("atelier_ville", ville)
            definir_parametre("atelier_tel", tel)
            definir_parametre("atelier_email", email)
            definir_parametre("atelier_siret", siret)
            definir_parametre("atelier_tva", tva)
            definir_parametre("atelier_iban", iban)
            definir_parametre("mentions_devis", mentions_devis)
            definir_parametre("mentions_facture", mentions_facture)
            ui.flash("Paramètres enregistrés.")


# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------

with onglet_intl:
    from core import i18n

    with st.form("form_intl"):
        pays_actuel = parametre("pays", "France")
        pays = st.selectbox(
            "Pays",
            ui.PAYS,
            index=_index(ui.PAYS, pays_actuel),
        )
        langues = i18n.LANGUES
        langue = st.selectbox(
            "Langue d'affichage",
            langues,
            index=_index(langues, parametre("langue", "Français")),
        )
        # Devise par défaut selon le pays (modifiable manuellement)
        devise_par_pays = ui.PAYS_DEVISE.get(pays, ("EUR", "€"))[0]
        devise_actuelle = parametre("devise", "EUR")
        codes_devise = [c for c, _ in ui.DEVISES]
        devise_cible = devise_actuelle if pays == pays_actuel else devise_par_pays
        devise = st.selectbox(
            "Devise",
            codes_devise,
            index=_index(codes_devise, devise_cible),
        )
        symbole_par_pays = ui.PAYS_DEVISE.get(pays, ("EUR", "€"))[1]
        symbole_actuel = parametre("symbole_devise", "€")
        symbole = st.text_input(
            "Symbole monétaire (libre)",
            value=symbole_actuel if pays == pays_actuel else symbole_par_pays,
        )
        taux_tva = st.number_input(
            "Taux de TVA par défaut (%)", min_value=0.0, max_value=100.0,
            value=_parametre_float("taux_tva", 20.0, 0.0, 100.0), step=0.5,
        )
        if st.form_submit_button("Enregistrer", type="primary"):
            definir_parametre("pays", pays)
            definir_parametre("langue", langue)
            # Si le pays a changé, on applique la devise du pays
            if pays != pays_actuel:
                definir_parametre("devise", devise_par_pays)
                definir_parametre("symbole_devise", symbole_par_pays)
            else:
                definir_parametre("devise", devise)
                definir_parametre("symbole_devise", symbole.strip() or ui.symbole_devise())
            definir_parametre("taux_tva", str(taux_tva))
            ui.flash("Paramètres enregistrés. Rechargez la page pour appliquer la langue.")

    st.caption(
        "La TVA est également modifiable par document dans Devis & factures. "
        "Le changement de langue s'applique à la navigation et aux libellés principaux."
    )


# ---------------------------------------------------------------------------
# Assistant IA
# ---------------------------------------------------------------------------

with onglet_ia:
    etat = ia.etat_connexion()
    if etat["disponible"]:
        st.success(f"OpenCode connecté — {etat['version']} ({etat['binaire']})")
    else:
        st.warning(etat["message"])
    c1, c2 = st.columns(2)
    if c1.button("Tester la connexion", type="primary"):
        test = ia.tester_connexion()
        if test["ok"]:
            st.success(test["message"])
        else:
            st.error(test["message"])
    if c2.button("Réinitialiser la détection"):
        definir_parametre("opencode_bin", "")
        st.rerun()

    with st.form("form_ia"):
        actif = st.checkbox("Activer l'assistant IA", value=parametre("opencode_actif", "1") == "1")
        binaire = st.text_input(
            "Chemin du binaire OpenCode (vide = détection automatique)",
            value=parametre("opencode_bin", ""),
        )
        agent = st.text_input("Agent OpenCode", value=parametre("opencode_agent", "plan"))
        modele = st.text_input("Modèle (vide = défaut de la config OpenCode)", value=parametre("opencode_modele", ""))
        timeout = st.number_input(
            "Délai maximum (secondes)", min_value=30, max_value=900,
            value=_parametre_int("opencode_timeout", 240, 30, 900), step=30,
        )
        internet = st.checkbox("Autoriser la recherche Internet", value=parametre("opencode_internet", "1") == "1")
        if st.form_submit_button("Enregistrer", type="primary"):
            definir_parametre("opencode_actif", "1" if actif else "0")
            definir_parametre("opencode_bin", binaire.strip())
            definir_parametre("opencode_agent", agent.strip() or "plan")
            definir_parametre("opencode_modele", modele.strip())
            definir_parametre("opencode_timeout", str(int(timeout)))
            definir_parametre("opencode_internet", "1" if internet else "0")
            ui.flash("Paramètres IA enregistrés.")

    st.caption(
        "L'assistant utilise le binaire OpenCode installé sur la machine. "
        "En mode `plan`, il est en lecture seule et ne modifie aucun fichier. "
        "Les pannes inconnues sont automatiquement ajoutées à la base locale."
    )


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------

with onglet_donnees:
    st.markdown("#### Base de données")
    st.caption(f"Chemin : {CHEMIN_DB}")
    try:
        copie = sauvegarde_sqlite()
    except (OSError, sqlite3.Error) as exc:
        st.warning(f"Sauvegarde indisponible pour le moment : {exc}")
    else:
        st.download_button(
            "Télécharger la base (SQLite)",
            data=copie,
            file_name="atelier.db",
            mime="application/octet-stream",
        )
    st.markdown("#### Statistiques")
    from core import diagnostic as diag

    stats = diag.statistiques()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Pannes", stats["pannes"])
    c2.metric("Codes d'erreur", stats["codes"])
    c3.metric("Diagnostics IA", stats["diagnostics_ia"])
    c4.metric("Pannes créées par l'IA", stats["pannes_ia"])
    st.info(
        "La base est créée et mise à jour automatiquement au démarrage. "
        "Les données de démonstration ne sont insérées qu'une fois."
    )

    st.markdown("#### Mise à jour de la base de pannes depuis Internet")
    st.caption(
        "L'assistant IA recherche sur le web de nouvelles pannes et solutions pour les "
        "trottinettes et VAE, puis les ajoute automatiquement à la base locale "
        "(dédupliquées). Peut prendre 2 à 5 minutes."
    )
    dernier = parametre("derniere_maj_pannes", "")
    if dernier:
        st.caption(f"Dernière mise à jour : {ui.date_fr(dernier)}")
    else:
        st.caption("Aucune mise à jour automatique effectuée pour l'instant.")

    marques_maj = st.multiselect(
        "Marques à couvrir",
        ["Xiaomi", "Ninebot", "Niu", "Dualtron", "Kaabo", "Oxelo",
         "Bosch", "Shimano", "Bafang", "Toutes marques"],
        default=["Xiaomi", "Ninebot", "Niu", "Bosch", "Toutes marques"],
        key="maj_marques",
    )
    inclure_vae = st.checkbox("Inclure les vélos électriques (VAE)", value=True, key="maj_vae")
    limite = st.slider("Nombre max de fiches à ajouter", 5, 30, 12, key="maj_limite")
    if st.button("Lancer la mise à jour", type="primary", key="btn_maj_pannes"):
        with st.spinner("Recherche en cours…"):
            res = ia.mettre_a_jour_base_pannes(
                marques=marques_maj, inclure_vae=inclure_vae, limite=limite
            )
        if res.get("erreur"):
            st.error(res["erreur"])
            if res.get("texte"):
                with st.expander("Réponse brute"):
                    st.text(res["texte"])
        else:
            st.success(
                f"{res['crees']} nouvelle(s) panne(s) ajoutée(s), "
                f"{res['existants']} déjà connue(s), sur {res['total']} proposée(s)."
            )
            if res.get("erreurs"):
                st.warning("Erreurs : " + "; ".join(res["erreurs"]))

    auto = st.checkbox(
        "Proposer une mise à jour automatique si la base a plus de 7 jours",
        value=parametre("auto_maj_pannes", "0") == "1",
        key="auto_maj",
    )
    valeur_auto = "1" if auto else "0"
    if parametre("auto_maj_pannes", "0") != valeur_auto:
        definir_parametre("auto_maj_pannes", valeur_auto)


# ---------------------------------------------------------------------------
# Journal des erreurs
# ---------------------------------------------------------------------------

with onglet_erreurs:
    from core import errors

    st.caption("Erreurs capturées automatiquement pendant l'utilisation.")
    erreurs = errors.erreurs_recentes(100)
    if not erreurs:
        st.success("Aucune erreur enregistrée.")
    else:
        st.dataframe(
            [
                {
                    "Date": e.get("date"),
                    "Source": e.get("source"),
                    "Message": (e.get("message") or "")[:120],
                }
                for e in erreurs
            ],
            use_container_width=True,
            hide_index=True,
        )
        for e in erreurs[:10]:
            with st.expander(f"{e.get('date')} — {e.get('source')} — {(e.get('message') or '')[:60]}"):
                st.text(e.get("details") or "")
                if e.get("contexte"):
                    st.caption(f"Contexte : {e.get('contexte')}")
    col1, col2 = st.columns(2)
    if col1.button("Actualiser", key="err_refresh"):
        st.rerun()
    if col2.button("Effacer le journal", key="err_clear"):
        errors.effacer_erreurs()
        ui.flash("Journal effacé.")

# ---------------------------------------------------------------------------
# Mise en page des formulaires (constructeur de modèle)
# ---------------------------------------------------------------------------
with onglet_mise_en_page:
    st.caption("Configurez l'ordre des champs affichés dans les formulaires et les PDFs.")

    # Champs disponibles par catégorie (noms alignés sur les colonnes SQL)
    categories = {
        "Client": ["nom", "prenom", "telephone", "email", "adresse", "code_postal",
                   "ville", "societe", "siret", "tva"],
        "Véhicule": ["marque", "modele", "annee", "numero_serie", "kilometrage",
                     "type_engin", "couleur"],
        "Dossier": ["date_reception", "date_prevue", "symptomes", "etat_entree",
                    "code_suivi", "frais_diagnostic", "non_reparable", "accessoires"],
        "Paiement": ["acompte", "reste_a_payer", "mode_reglement"],
    }

    # Anciens noms enregistrés par les versions précédentes → colonnes actuelles.
    ALIASES_CHAMPS = {
        "tel": "telephone",
        "cp": "code_postal",
        "prix_diagnostic": "frais_diagnostic",
        "accesoires": "accessoires",
    }

    # Charger la configuration actuelle (colonnes ordonnées par catégorie)
    config_courante: dict[str, list[str]] = {}
    for cat, champs_defaut in categories.items():
        raw = parametre("form_%s_cols" % cat, "")
        champs: list[str] = []
        for brut in raw.split(";") if raw else []:
            nom = ALIASES_CHAMPS.get(brut.strip(), brut.strip())
            if nom and nom in champs_defaut and nom not in champs:
                champs.append(nom)
        config_courante[cat] = champs or list(champs_defaut)

    st.write("#### Ordre des champs par catégorie")
    nouveaux_ordres: dict[str, list[str]] = {}
    for cat, champs_defaut in categories.items():
        st.write("**%s** (actuel : %s)" % (cat, " / ".join(config_courante.get(cat, []))))
        choisis = st.multiselect(
            "Champs à afficher pour %s" % cat,
            options=champs_defaut,
            default=[c for c in config_courante.get(cat, []) if c in champs_defaut],
            key="mise_en_page_%s" % cat,
        )
        # Conserver l'ordre précédent, puis ajouter les nouveaux champs à la fin.
        ordre = [c for c in config_courante.get(cat, []) if c in choisis]
        ordre += [c for c in choisis if c not in ordre]
        nouveaux_ordres[cat] = ordre

    if st.button("Enregistrer la mise en page", type="primary"):
        for cat, ordre in nouveaux_ordres.items():
            champs_valides = [c for c in ordre if c in categories.get(cat, [])]
            definir_parametre("form_%s_cols" % cat, ";".join(champs_valides))
        ui.flash("Mise en page enregistrée !")

    if st.button("Restaurer par défaut"):
        for cat in categories:
            definir_parametre("form_%s_cols" % cat, "")
            # Réinitialiser aussi le widget, sinon il garde l'ancienne sélection.
            st.session_state.pop("mise_en_page_%s" % cat, None)
        ui.flash("Paramètres restaurés par défaut.")


# ---------------------------------------------------------------------------
# Modèles POS (créateur mode libre + modification modèles existants)
# ---------------------------------------------------------------------------
with onglet_modeles_pos:
    st.caption("Mode libre : créez des modèles POS personnalisés et modifiez les modèles intégrés (overrides sauvegardés).")

    LAYOUTS_BUILTIN = ["Superette POS", "Classique", "Comptoir inversé", "Tactile Kiosque", "Compact vertical", "Épicerie catalogue", "Split 50/50", "Caisse 3 zones", "Kiosque plein écran", "Comptoir bas"]
    DISPOSITIONS = ["gauche_droite", "droite_gauche", "vertical", "3zones", "haut_bas"]
    RATIOS = ["1.7/1", "1/1", "1/1.7", "2/1", "1/2", "1.9/1.1", "1.3/1", "1.8/1", "2.2/0.9"]
    BLOCS_VERT = ["encaissement","panier","catalogue","recherche","produits_rapides","infos_caisse"]
    DEFAULT_CFG = {
        "disposition":"gauche_droite","ratio":"1.7/1","recherche":True,"catalogue":False,"panier":True,
        "encaissement":True,"produits_rapides":False,"infos_caisse":False,"quick_cols":4,"quick_count":8,
        "catalogue_cols":4,"catalogue_count":12,"ordre_vertical":["encaissement","recherche","panier"]
    }
    DEFAULTS_BUILTIN = {
        "Superette POS":      {**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"1.7/1","recherche":True,"catalogue":False,"panier":True,"encaissement":True,"produits_rapides":True,"infos_caisse":True},
        "Classique":          {**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"1.7/1"},
        "Comptoir inversé":   {**DEFAULT_CFG, "disposition":"droite_gauche","ratio":"1.7/1"},
        "Tactile Kiosque":    {**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"1.8/1","recherche":False,"catalogue":True,"catalogue_cols":4,"catalogue_count":16},
        "Compact vertical":   {**DEFAULT_CFG, "disposition":"vertical","ratio":"1/1","ordre_vertical":["encaissement","recherche","panier"]},
        "Épicerie catalogue": {**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"1.9/1.1","catalogue":True,"catalogue_cols":4,"catalogue_count":20},
        "Split 50/50":        {**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"1/1","infos_caisse":True},
        "Caisse 3 zones":     {**DEFAULT_CFG, "disposition":"3zones","ratio":"1.3/1","catalogue":True,"catalogue_cols":6,"catalogue_count":12},
        "Kiosque plein écran":{**DEFAULT_CFG, "disposition":"gauche_droite","ratio":"2.2/0.9","recherche":False,"catalogue":True,"catalogue_cols":5,"catalogue_count":25},
        "Comptoir bas":       {**DEFAULT_CFG, "disposition":"haut_bas","ratio":"1/1","produits_rapides":True,"quick_cols":4,"quick_count":8},
    }

    def _load_custom():
        try:
            data = json.loads(parametre("pos_modeles_custom", "[]") or "[]")
            return [m for m in data if isinstance(m, dict) and m.get("nom")]
        except Exception:
            return []

    def _save_custom(modeles):
        definir_parametre("pos_modeles_custom", json.dumps(modeles, ensure_ascii=False))

    def _load_overrides():
        try:
            data = json.loads(parametre("pos_layout_overrides", "{}") or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_overrides(ov):
        definir_parametre("pos_layout_overrides", json.dumps(ov, ensure_ascii=False))

    def _cfg_form(prefix, cfg, nom_modele, is_builtin=False):
        cfg = {**DEFAULT_CFG, **(cfg or {})}
        c1, c2 = st.columns(2)
        disposition = c1.selectbox("Disposition", DISPOSITIONS, index=DISPOSITIONS.index(cfg.get("disposition","gauche_droite")) if cfg.get("disposition") in DISPOSITIONS else 0, key=f"{prefix}_disp")
        ratio = c2.selectbox("Ratio colonnes/zones", RATIOS, index=RATIOS.index(cfg.get("ratio","1.7/1")) if cfg.get("ratio") in RATIOS else 0, key=f"{prefix}_ratio")
        st.markdown("**Blocs visibles**")
        b1,b2,b3 = st.columns(3)
        recherche = b1.checkbox("Recherche / ajout produit", value=bool(cfg.get("recherche",True)), key=f"{prefix}_rech")
        catalogue = b2.checkbox("Catalogue grille", value=bool(cfg.get("catalogue",False)), key=f"{prefix}_cat")
        panier = b3.checkbox("Panier", value=bool(cfg.get("panier",True)), key=f"{prefix}_pan")
        b4,b5,b6 = st.columns(3)
        encaissement = b4.checkbox("Encaissement", value=bool(cfg.get("encaissement",True)), key=f"{prefix}_enc")
        produits_rapides = b5.checkbox("Produits rapides", value=bool(cfg.get("produits_rapides",False)), key=f"{prefix}_pr")
        infos_caisse = b6.checkbox("Infos caisse", value=bool(cfg.get("infos_caisse",False)), key=f"{prefix}_info")
        g1,g2,g3,g4 = st.columns(4)
        quick_cols = g1.number_input("Cols produits rapides", 1, 8, int(cfg.get("quick_cols",4)), key=f"{prefix}_qcols")
        quick_count = g2.number_input("Nb produits rapides", 1, 30, int(cfg.get("quick_count",8)), key=f"{prefix}_qcount")
        catalogue_cols = g3.number_input("Cols catalogue", 1, 8, int(cfg.get("catalogue_cols",4)), key=f"{prefix}_ccols")
        catalogue_count = g4.number_input("Nb catalogue", 1, 30, int(cfg.get("catalogue_count",12)), key=f"{prefix}_ccount")
        ordre = st.multiselect("Ordre blocs (mode vertical)", BLOCS_VERT, default=[x for x in (cfg.get("ordre_vertical") or DEFAULT_CFG["ordre_vertical"]) if x in BLOCS_VERT], key=f"{prefix}_ordre")
        if not ordre: ordre = list(DEFAULT_CFG["ordre_vertical"])
        return {
            "disposition": disposition, "ratio": ratio, "recherche": recherche, "catalogue": catalogue, "panier": panier,
            "encaissement": encaissement, "produits_rapides": produits_rapides, "infos_caisse": infos_caisse,
            "quick_cols": int(quick_cols), "quick_count": int(quick_count), "catalogue_cols": int(catalogue_cols),
            "catalogue_count": int(catalogue_count), "ordre_vertical": ordre,
        }

    modeles = _load_custom()
    overrides = _load_overrides()

    st.markdown("### Modifier un modèle existant (intégré)")
    nom_builtin = st.selectbox("Modèle intégré à modifier", LAYOUTS_BUILTIN, key="mp_builtin_sel")
    base_builtin = DEFAULTS_BUILTIN.get(nom_builtin, DEFAULT_CFG)
    cfg_builtin = {**base_builtin, **(overrides.get(nom_builtin) or {})}
    with st.form(f"form_builtin_{nom_builtin.replace(' ','_')}"):
        st.write(f"Édition de **{nom_builtin}**")
        new_cfg = _cfg_form(f"bi_{nom_builtin}", cfg_builtin, nom_builtin, is_builtin=True)
        c1, c2 = st.columns(2)
        if c1.form_submit_button("Enregistrer la modification", type="primary"):
            overrides[nom_builtin] = new_cfg
            _save_overrides(overrides)
            ui.flash(f"Modèle '{nom_builtin}' modifié (override sauvegardé).")
        if c2.form_submit_button("Réinitialiser ce modèle"):
            overrides.pop(nom_builtin, None)
            _save_overrides(overrides)
            ui.flash(f"Modèle '{nom_builtin}' réinitialisé par défaut.")

    st.divider()
    st.markdown("### Modèles personnalisés (mode libre)")
    if not modeles:
        st.info("Aucun modèle personnalisé.")
    for i, m in enumerate(modeles):
        with st.expander(f"{m.get('nom','(sans nom)')}  —  {m.get('disposition','')}"):
            with st.form(f"form_custom_{i}"):
                nom = st.text_input("Nom", value=m.get("nom",""), key=f"mc_nom_{i}")
                cfg = _cfg_form(f"mc_{i}", m, m.get("nom",""))
                c1, c2 = st.columns(2)
                if c1.form_submit_button("Enregistrer", type="primary"):
                    nomf = nom.strip() or m.get("nom","Modèle")
                    modeles[i] = {**m, **cfg, "nom": nomf, "custom": True}
                    _save_custom(modeles)
                    ui.flash("Modèle personnalisé mis à jour.")
                if c2.form_submit_button("Supprimer"):
                    modeles.pop(i)
                    _save_custom(modeles)
                    ui.flash("Modèle personnalisé supprimé.")

    st.markdown("#### Créer un modèle (mode libre)")
    with st.form("form_new_custom_free"):
        nom_n = st.text_input("Nom du modèle", key="mcf_nom", placeholder="Ex: Ma caisse libre")
        cfg_n = _cfg_form("mcf", DEFAULT_CFG, "nouveau")
        if st.form_submit_button("Créer le modèle", type="primary"):
            nom_final = nom_n.strip()
            if not nom_final:
                st.error("Le nom du modèle est obligatoire.")
            elif any(m.get("nom") == nom_final for m in modeles):
                st.error("Un modèle avec ce nom existe déjà.")
            else:
                modeles.append({"id": uuid.uuid4().hex[:10], "nom": nom_final, "custom": True, **cfg_n})
                _save_custom(modeles)
                ui.flash("Modèle POS créé.")
