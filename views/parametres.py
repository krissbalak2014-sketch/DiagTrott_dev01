"""Paramètres de l'atelier, de l'assistant IA et sauvegarde."""
import os
import shutil
from pathlib import Path

import streamlit as st

from core import ui, opencode_client as ia
from core.db import CHEMIN_DB, definir_parametre, parametre

ui.entete("Paramètres & sauvegarde", "Identité de l'atelier, assistant IA et données.")

onglet_atelier, onglet_intl, onglet_ia, onglet_donnees, onglet_erreurs, onglet_mise_en_page = st.tabs(
    ["Atelier", "Langue & taxes", "Assistant IA (OpenCode)", "Données", "Journal des erreurs", "Mise en page des formulaires"]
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
            st.success("Paramètres enregistrés.")
            st.rerun()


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
            index=ui.PAYS.index(pays_actuel) if pays_actuel in ui.PAYS else 0,
        )
        langue = st.selectbox(
            "Langue d'affichage",
            i18n.LANGUES,
            index=i18n.LANGUES.index(parametre("langue", "Français"))
            if parametre("langue", "Français") in i18n.LANGUES else 0,
        )
        # Devise par défaut selon le pays (modifiable manuellement)
        devise_par_pays = ui.PAYS_DEVISE.get(pays, ("EUR", "€"))[0]
        devise_actuelle = parametre("devise", "EUR")
        devise = st.selectbox(
            "Devise",
            [c for c, _ in ui.DEVISES],
            index=[c for c, _ in ui.DEVISES].index(
                devise_actuelle if pays == pays_actuel else devise_par_pays
            ) if (devise_actuelle if pays == pays_actuel else devise_par_pays) in [c for c, _ in ui.DEVISES] else 0,
        )
        symbole_par_pays = ui.PAYS_DEVISE.get(pays, ("EUR", "€"))[1]
        symbole_actuel = parametre("symbole_devise", "€")
        symbole = st.text_input(
            "Symbole monétaire (libre)",
            value=symbole_actuel if pays == pays_actuel else symbole_par_pays,
        )
        taux_tva = st.number_input(
            "Taux de TVA par défaut (%)", min_value=0.0, max_value=100.0,
            value=float(parametre("taux_tva", "20") or 20), step=0.5,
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
            st.success("Paramètres enregistrés. Rechargez la page pour appliquer la langue.")
            st.rerun()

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
        timeout = st.number_input("Délai maximum (secondes)", min_value=30, max_value=900,
                                  value=int(parametre("opencode_timeout", "240") or 240), step=30)
        internet = st.checkbox("Autoriser la recherche Internet", value=parametre("opencode_internet", "1") == "1")
        if st.form_submit_button("Enregistrer", type="primary"):
            definir_parametre("opencode_actif", "1" if actif else "0")
            definir_parametre("opencode_bin", binaire.strip())
            definir_parametre("opencode_agent", agent.strip() or "plan")
            definir_parametre("opencode_modele", modele.strip())
            definir_parametre("opencode_timeout", str(int(timeout)))
            definir_parametre("opencode_internet", "1" if internet else "0")
            st.success("Paramètres IA enregistrés.")
            st.rerun()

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
    if CHEMIN_DB.exists():
        st.download_button(
            "Télécharger la base (SQLite)",
            data=CHEMIN_DB.read_bytes(),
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
    definir_parametre("auto_maj_pannes", "1" if auto else "0")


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
        st.success("Journal effacé.")
        st.rerun()

# ---------------------------------------------------------------------------
# Mise en page des formulaires (constructeur de modèle)
# ---------------------------------------------------------------------------
with onglet_mise_en_page:
    st.caption("Configurez l'affichage des formulaires et des PDFs.")
    from core.db import parametre, definir_parametre

    # Champs disponibles par catégorie
    categories = {
        "Client": ["nom", "prenom", "tel", "email", "adresse", "cp", "ville", "siret", "tva"],
        "Véhicule": ["marque", "modele", "annee", "numero_serie", "kilometrage", "type_engin", "couleur"],
        "Dossier": ["date_reception", "date_prevue", "symptomes", "etat_entree", "code_suivi",
                     "prix_diagnostic", "non_reparable", "accesoires"],
        "Paiement": ["acompte", "reste_a_payer", "mode_reglement", "reference_reglement"],
    }

    # Charger la configuration actuelle (colonnes ordonnées par catégorie)
    config_courante = {}
    for cat in categories:
        key = "form_%s_cols" % cat
        raw = parametre(key, "")
        # raw peut être une chaîne "col1;col2;col3" ou vide
        if raw:
            config_courante[cat] = [c.strip() for c in raw.split(";") if c.strip()]
        else:
            config_courante[cat] = list(categories[cat])  # par défaut tous les champs

    st.write("#### Ordre des champs par catégorie")
    nouveaux_ordres = {}
    for cat, champs_defaut in categories.items():
        st.write("**%s** (actuel : %s)" % (cat, " / ".join(config_courante.get(cat, []))))
        # Permettre de réorderner via sélection multiple
        options_disponibles = [c for c in champs_defaut if c not in config_courante.get(cat, [])]
        options_actuels = [c for c in config_courante.get(cat, []) if c in champs_defaut]
        # Multi-select avec les actuels pré-sélectionnés
        nouveaux_ordres[cat] = st.multiselect(
            "Champs à afficher pour %s" % cat,
            options=options_disponibles + options_actuels,
            default=[c for c in config_courante.get(cat, []) if c in (options_disponibles + options_actuels)],
            key="mise_en_page_%s" % cat,
        )
        # On s'assure de l'ordre tel que l'utilisateur l'a choisi
        # On garde d'abord les actuels dans leur ordre, puis les nouveaux

    if st.button("Enregistrer la mise en page", type="primary"):
        for cat, ordre in nouveaux_ordres.items():
            # On filtre uniquement les champs valides
            champs_valides = [c for c in ordre if c in categories.get(cat, [])]
            definir_parametre("form_%s_cols" % cat, ";".join(champs_valides))
        st.success("Mise en page enregistrée !")
        st.rerun()

    if st.button("Restaurer par défaut"):
        for cat in categories:
            definir_parametre("form_%s_cols" % cat, "")
        st.success("Paramètres restaurés par défaut.")
        st.rerun()
