"""Stock & mouvements : alertes, entrées/sorties et réapprovisionnement."""
import csv
import io

import streamlit as st

from core import parts, repo, ui

ui.entete("Stock & commandes", "Niveaux de stock, mouvements et réapprovisionnement.")

onglet_etat, onglet_mouvements, onglet_commande = st.tabs(["État du stock", "Mouvements", "Réapprovisionnement"])


# ---------------------------------------------------------------------------
# État du stock
# ---------------------------------------------------------------------------

with onglet_etat:
    pieces = parts.toutes_les_pieces()
    alertes = repo.alertes_stock()
    k1, k2, k3 = st.columns(3)
    k1.metric("Pièces référencées", len(pieces))
    k2.metric("Alertes", len(alertes))
    k3.metric("Valeur stock HT", ui.euros(sum(float(p.get("prix_achat") or 0) * int(p.get("stock") or 0) for p in pieces)))

    toutes_categories = "Toutes les catégories"
    filtre_cat = st.selectbox("Catégorie", [toutes_categories] + parts.CATEGORIES, key="stock_cat")
    if filtre_cat == toutes_categories:
        filtre_cat = ""
    seulement_alertes = st.checkbox("Seulement les alertes")
    liste = pieces
    if filtre_cat:
        liste = [p for p in liste if p.get("categorie") == filtre_cat]
    if seulement_alertes:
        liste = [p for p in liste if int(p.get("stock") or 0) <= int(p.get("stock_min") or 0)]

    st.dataframe(
        [
            {
                "Référence": p["reference"],
                "Désignation": p["designation"],
                "Catégorie": p.get("categorie"),
                "Stock": p.get("stock"),
                "Seuil": p.get("stock_min"),
                "Statut": "⚠️ Alerte" if int(p.get("stock") or 0) <= int(p.get("stock_min") or 0) else "OK",
                "Prix achat HT": ui.euros(p.get("prix_achat")),
                "Emplacement": p.get("emplacement"),
            }
            for p in liste
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Entrée / sortie rapide")
    if not pieces:
        st.info("Aucune pièce active : ajoutez une pièce au catalogue pour saisir un mouvement.")
    else:
        with st.form("mvt_stock", clear_on_submit=True):
            labels = {f"{p['designation']} · {p['reference']} (stock {p['stock']})": p["id"] for p in pieces}
            choix = st.selectbox("Pièce", list(labels), key="mvt_piece")
            c1, c2, c3 = st.columns(3)
            type_mvt = c1.selectbox("Type", ["Entrée", "Sortie"], key="mvt_type")
            quantite = c2.number_input("Quantité", min_value=1, value=1, step=1, key="mvt_quantite")
            motif = c3.text_input("Motif", placeholder="Réception fournisseur, casse, inventaire…", key="mvt_motif")
            if st.form_submit_button("Enregistrer le mouvement", type="primary"):
                piece_id = labels[choix]
                piece = next((x for x in pieces if x["id"] == piece_id), None)
                signed = int(quantite) if type_mvt == "Entrée" else -int(quantite)
                stock_actuel = int((piece or {}).get("stock") or 0)
                if signed < 0 and stock_actuel + signed < 0:
                    st.error(
                        f"Stock insuffisant : {stock_actuel} disponible(s), "
                        f"impossible de sortir {abs(signed)}."
                    )
                elif repo.mouvement_stock(piece_id, type_mvt, signed, motif.strip()):
                    st.success("Mouvement enregistré.")
                    st.rerun()
                else:
                    st.error(
                        "Stock insuffisant : le stock a changé entre-temps. "
                        "Vérifiez la quantité disponible et réessayez."
                    )


# ---------------------------------------------------------------------------
# Mouvements
# ---------------------------------------------------------------------------

with onglet_mouvements:
    mouvements = repo.mouvements_recents(100)
    if not mouvements:
        st.info("Aucun mouvement enregistré.")
    else:
        st.dataframe(
            [
                {
                    "Date": ui.date_fr(m.get("date"), True),
                    "Pièce": m.get("designation"),
                    "Référence": m.get("reference"),
                    "Type": m.get("type"),
                    "Quantité": m.get("quantite"),
                    "Motif": m.get("motif"),
                    "Ordre": m.get("ordre_id"),
                }
                for m in mouvements
            ],
            use_container_width=True,
            hide_index=True,
        )


# ---------------------------------------------------------------------------
# Réapprovisionnement
# ---------------------------------------------------------------------------

with onglet_commande:
    alertes = repo.alertes_stock()
    if not alertes:
        st.success("Aucune pièce sous le seuil d'alerte.")
    else:
        st.caption("Quantité proposée = seuil × 2 − stock actuel (minimum 1).")
        tableau = []
        for p in alertes:
            propose = max(1, int(p.get("stock_min") or 0) * 2 - int(p.get("stock") or 0))
            tableau.append(
                {
                    "Référence": p["reference"],
                    "Désignation": p["designation"],
                    "Fournisseur": p.get("fournisseur"),
                    "Stock": p.get("stock"),
                    "Seuil": p.get("stock_min"),
                    "À commander": propose,
                    "Coût estimé HT": ui.euros(float(p.get("prix_achat") or 0) * propose),
                }
            )
        st.dataframe(tableau, use_container_width=True, hide_index=True)
        total = sum(
            float(p.get("prix_achat") or 0) * max(1, int(p.get("stock_min") or 0) * 2 - int(p.get("stock") or 0))
            for p in alertes
        )
        st.markdown(f"**Coût total estimé : {ui.euros(total)} HT**")
        tampon = io.StringIO()
        writer = csv.writer(tampon, delimiter=";")
        writer.writerow(["Référence", "Désignation", "Fournisseur", "Quantité"])
        for ligne_csv in tableau:
            writer.writerow([ligne_csv["Référence"], ligne_csv["Désignation"], ligne_csv["Fournisseur"], ligne_csv["À commander"]])
        st.download_button(
            "Exporter la liste (CSV)",
            # BOM UTF-8 : Excel affiche correctement les accents en double-cliquant.
            data=tampon.getvalue().encode("utf-8-sig"),
            file_name="reapprovisionnement.csv",
            mime="text/csv",
        )
