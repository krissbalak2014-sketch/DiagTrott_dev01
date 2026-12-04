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
# Modèles POS (créateur)
# ---------------------------------------------------------------------------
with onglet_modeles_pos:
    st.caption("Créez et gérez des modèles d'affichage personnalisés pour le module Ventes au comptoir (POS).")

    def _charger_modeles_pos() -> list[dict]:
        raw = parametre("pos_modeles_custom", "[]")
        try:
            data = json.loads(raw) if raw else []
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _sauver_modeles_pos(modeles: list[dict]) -> None:
        definir_parametre("pos_modeles_custom", json.dumps(modeles, ensure_ascii=False))

    modeles = _charger_modeles_pos()

    st.markdown("#### Modèles existants")
    if not modeles:
        st.info("Aucun modèle personnalisé. Créez-en un ci-dessous.")
    else:
        for i, m in enumerate(modeles):
            with st.expander(f"{m.get('nom','(sans nom)')}  —  {m.get('disposition','gauche_droite')}"):
                with st.form(f"edit_modele_pos_{i}"):
                    nom = st.text_input("Nom du modèle", value=m.get("nom", ""), key=f"mp_nom_{i}")
                    disposition = st.selectbox(
                        "Disposition", ["gauche_droite", "droite_gauche", "vertical"],
                        index=["gauche_droite","droite_gauche","vertical"].index(m.get("disposition","gauche_droite")) if m.get("disposition") in ["gauche_droite","droite_gauche","vertical"] else 0,
                        key=f"mp_disp_{i}"
                    )
                    ratio = st.selectbox("Ratio colonnes", ["1.7/1", "1/1", "1/1.7", "2/1", "1/2"], index=["1.7/1","1/1","1/1.7","2/1","1/2"].index(m.get("ratio","1.7/1")) if m.get("ratio") in ["1.7/1","1/1","1/1.7","2/1","1/2"] else 0, key=f"mp_ratio_{i}")
                    produits_rapides = st.checkbox("Afficher produits rapides", value=bool(m.get("produits_rapides", True)), key=f"mp_pr_{i}")
                    recherche = st.checkbox("Afficher recherche/ajout produit", value=bool(m.get("recherche", True)), key=f"mp_rech_{i}")
                    infos_caisse = st.checkbox("Afficher infos caisse", value=bool(m.get("infos_caisse", True)), key=f"mp_info_{i}")
                    c1, c2 = st.columns(2)
                    if c1.form_submit_button("Enregistrer", type="primary"):
                        modeles[i] = {**m, "nom": nom.strip() or m.get("nom","Modèle"), "disposition": disposition, "ratio": ratio, "produits_rapides": produits_rapides, "recherche": recherche, "infos_caisse": infos_caisse}
                        _sauver_modeles_pos(modeles)
                        ui.flash("Modèle POS mis à jour.")
                    if c2.form_submit_button("Supprimer"):
                        modeles.pop(i)
                        _sauver_modeles_pos(modeles)
                        ui.flash("Modèle POS supprimé.")

    st.markdown("#### Créer un nouveau modèle")
    with st.form("form_nouveau_modele_pos"):
        nom_n = st.text_input("Nom du modèle", key="mp_new_nom", placeholder="Ex: Ma caisse compacte")
        disp_n = st.selectbox("Disposition", ["gauche_droite", "droite_gauche", "vertical"], key="mp_new_disp")
        ratio_n = st.selectbox("Ratio colonnes", ["1.7/1", "1/1", "1/1.7", "2/1", "1/2"], key="mp_new_ratio")
        pr_n = st.checkbox("Afficher produits rapides", value=True, key="mp_new_pr")
        rech_n = st.checkbox("Afficher recherche/ajout produit", value=True, key="mp_new_rech")
        info_n = st.checkbox("Afficher infos caisse", value=True, key="mp_new_info")
        if st.form_submit_button("Créer le modèle", type="primary"):
            nom_final = nom_n.strip()
            if not nom_final:
                st.error("Le nom du modèle est obligatoire.")
            elif any(m.get("nom") == nom_final for m in modeles):
                st.error("Un modèle avec ce nom existe déjà.")
            else:
                modeles.append({
                    "id": uuid.uuid4().hex[:10] if 'uuid' in globals() else str(len(modeles)+1),
                    "nom": nom_final,
                    "disposition": disp_n,
                    "ratio": ratio_n,
                    "produits_rapides": pr_n,
                    "recherche": rech_n,
                    "infos_caisse": info_n,
                    "custom": True,
                })
                _sauver_modeles_pos(modeles)
                ui.flash("Modèle POS créé.")
