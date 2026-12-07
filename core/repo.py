"""Requêtes métier partagées entre les pages."""

from __future__ import annotations

import json
import secrets
from datetime import date, timedelta

from core.db import db, executer, ligne, lignes, parametre, prochain_numero, prochain_numero_pour
from core.pdf import calculer_document


def _taux_tva() -> float:
    """Taux de TVA par défaut, avec repli sûr sur 20 %."""
    try:
        return float(parametre("taux_tva", "20") or 20)
    except (TypeError, ValueError):
        return 20.0


# ---------------------------------------------------------------------------
# Clients / véhicules
# ---------------------------------------------------------------------------

def clients_tous() -> list[dict]:
    return lignes("SELECT * FROM clients ORDER BY nom, prenom")


def client(client_id: int) -> dict | None:
    return ligne("SELECT * FROM clients WHERE id = ?", (client_id,))


def vehicules_tous(client_id: int | None = None) -> list[dict]:
    if client_id:
        return lignes(
            "SELECT * FROM vehicules WHERE client_id = ? ORDER BY marque, modele",
            (client_id,),
        )
    return lignes("SELECT * FROM vehicules ORDER BY marque, modele")


def vehicule(vehicule_id: int) -> dict | None:
    return ligne("SELECT * FROM vehicules WHERE id = ?", (vehicule_id,))


def vehicules_avec_client() -> list[dict]:
    return lignes(
        """SELECT v.*, c.nom AS client_nom, c.prenom AS client_prenom,
                  c.societe AS client_societe
           FROM vehicules v LEFT JOIN clients c ON c.id = v.client_id
           ORDER BY c.nom, c.prenom, v.marque, v.modele"""
    )


def libelle_vehicule_client(v: dict) -> str:
    vehicule_txt = " ".join(x for x in (v.get("marque"), v.get("modele")) if x)
    if v.get("numero_serie"):
        vehicule_txt += f" · {v['numero_serie']}"
    client_txt = " ".join(
        x for x in (v.get("client_prenom"), v.get("client_nom")) if x
    ) or v.get("client_societe") or "Sans client"
    return f"{vehicule_txt} — {client_txt}"


# ---------------------------------------------------------------------------
# Ordres de réparation
# ---------------------------------------------------------------------------

def ordres_tous(statuts: list[str] | None = None, recherche: str = "") -> list[dict]:
    sql = """
        SELECT o.*, c.nom AS client_nom, c.prenom AS client_prenom, c.societe AS client_societe,
               c.telephone AS client_tel,
               v.marque, v.modele, v.numero_serie, v.type_engin
        FROM ordres o
        LEFT JOIN clients c ON c.id = o.client_id
        LEFT JOIN vehicules v ON v.id = o.vehicule_id
    """
    conditions = []
    params: list = []
    if statuts:
        conditions.append(f"o.statut IN ({','.join('?' for _ in statuts)})")
        params.extend(statuts)
    if recherche:
        conditions.append(
            "(o.numero LIKE ? OR c.nom LIKE ? OR c.prenom LIKE ? OR c.societe LIKE ? "
            "OR v.marque LIKE ? OR v.modele LIKE ? OR v.numero_serie LIKE ?)"
        )
        motif = f"%{recherche}%"
        params.extend([motif] * 7)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY CASE o.priorite WHEN 'Urgente' THEN 0 WHEN 'Haute' THEN 1 ELSE 2 END, o.id DESC"
    return lignes(sql, tuple(params))


def ordre(ordre_id: int) -> dict | None:
    return ligne(
        """SELECT o.*, c.nom AS client_nom, c.prenom AS client_prenom,
                  c.societe AS client_societe, c.telephone AS client_tel,
                  c.email AS client_email, c.adresse AS client_adresse,
                  c.code_postal AS client_cp, c.ville AS client_ville,
                  v.marque, v.modele, v.numero_serie, v.type_engin,
                  v.kilometrage, v.tension_batterie, v.annee
           FROM ordres o
           LEFT JOIN clients c ON c.id = o.client_id
           LEFT JOIN vehicules v ON v.id = o.vehicule_id
           WHERE o.id = ?""",
        (ordre_id,),
    )


def ordres_vehicule(vehicule_id: int) -> list[dict]:
    return lignes(
        "SELECT * FROM ordres WHERE vehicule_id = ? ORDER BY date_reception DESC",
        (vehicule_id,),
    )


def ordres_client(client_id: int) -> list[dict]:
    return lignes(
        "SELECT * FROM ordres WHERE client_id = ? ORDER BY date_reception DESC",
        (client_id,),
    )


def interventions(ordre_id: int) -> list[dict]:
    return lignes(
        "SELECT * FROM interventions WHERE ordre_id = ? ORDER BY date, id", (ordre_id,)
    )


def pieces_ordre(ordre_id: int) -> list[dict]:
    return lignes(
        """SELECT op.*, p.reference, p.designation, p.categorie, p.image,
                  p.numero_serie, p.photo_url
           FROM ordre_pieces op JOIN pieces p ON p.id = op.piece_id
           WHERE op.ordre_id = ? ORDER BY op.id""",
        (ordre_id,),
    )


def totaux_ordre(ordre_id: int) -> dict:
    o = ligne("SELECT main_oeuvre_ht, remise, frais_diagnostic FROM ordres WHERE id = ?", (ordre_id,))
    if not o:
        return {"main_oeuvre": 0, "pieces": 0, "frais": 0, "total_ht": 0, "total_ttc": 0}
    mo = float(o["main_oeuvre_ht"] or 0)
    frais = float(o["frais_diagnostic"] or 0)
    pieces_total = sum(
        float(p["quantite"] or 0) * float(p["prix_unitaire"] or 0) for p in pieces_ordre(ordre_id)
    )
    total_ht = max(0.0, mo + frais + pieces_total - float(o["remise"] or 0))
    taux = _taux_tva()
    return {
        "main_oeuvre": round(mo, 2),
        "pieces": round(pieces_total, 2),
        "frais": round(frais, 2),
        "total_ht": round(total_ht, 2),
        "total_ttc": round(total_ht * (1 + taux / 100.0), 2),
    }


def changer_statut(ordre_id: int, statut: str) -> None:
    if statut in ("Terminé", "Restitué", "Non réparable", "Annulé"):
        executer(
            "UPDATE ordres SET statut = ?, date_cloture = COALESCE(date_cloture, ?) WHERE id = ?",
            (statut, date.today().isoformat(), ordre_id),
        )
    else:
        executer("UPDATE ordres SET statut = ?, date_cloture = NULL WHERE id = ?", (statut, ordre_id))


def prochain_code_suivi() -> str:
    """Génère un code de suivi unique et non devinable.

    Le suffixe est aléatoire : un code séquentiel permettrait d'énumérer les
    dossiers des autres clients depuis la page publique de suivi. On vérifie
    en base qu'il n'est pas déjà utilisé (aucun doublon possible, y compris
    après suppression d'un dossier).
    """
    annee = date.today().year
    for _ in range(50):
        code = f"SUIVI-{annee}-{secrets.token_hex(3).upper()}"
        if not ligne("SELECT 1 AS x FROM ordres WHERE code_suivi = ?", (code,)):
            return code
    # Repli quasi impossible : suffixe horodaté pour garantir l'unicité.
    return f"SUIVI-{annee}-{int(date.today().strftime('%j'))}{secrets.randbelow(900) + 100}"


def accessoires_liste(ordre_dict: dict | None) -> list[str]:
    if not ordre_dict:
        return []
    try:
        valeur = json.loads(ordre_dict.get("accessoires") or "[]")
        return valeur if isinstance(valeur, list) else []
    except (TypeError, ValueError):
        return []


# ---------------------------------------------------------------------------
# Stock
# ---------------------------------------------------------------------------

def mouvement_stock(piece_id: int, type_mvt: str, quantite: int, motif: str = "",
                    ordre_id: int | None = None) -> bool:
    """Enregistre un mouvement et met à jour le stock (quantité signée).

    Les deux écritures sont faites dans une même transaction pour éviter un
    mouvement orphelin si la mise à jour du stock échoue. La mise à jour est
    conditionnée au stock disponible : deux sessions simultanées ne peuvent
    pas rendre le stock négatif. Retourne ``False`` si la sortie est refusée.
    """
    with db() as conn:
        modifie = conn.execute(
            "UPDATE pieces SET stock = stock + ? WHERE id = ? AND stock + ? >= 0",
            (quantite, piece_id, quantite),
        )
        if modifie.rowcount == 0:
            return False
        conn.execute(
            "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) "
            "VALUES (?,?,?,?,?)",
            (piece_id, type_mvt, quantite, motif, ordre_id),
        )
    return True


def ajouter_piece_ordre(ordre_id: int, piece_id: int, quantite: int,
                        prix_unitaire: float) -> bool:
    """Ajoute une pièce à un dossier et sort le stock dans la même transaction.

    Retourne ``False`` si le stock est insuffisant : la ligne n'est alors pas
    créée, ce qui évite un dossier facturé sans pièce réellement disponible.
    """
    with db() as conn:
        modifie = conn.execute(
            "UPDATE pieces SET stock = stock - ? WHERE id = ? AND stock >= ?",
            (quantite, piece_id, quantite),
        )
        if modifie.rowcount == 0:
            return False
        conn.execute(
            "INSERT INTO ordre_pieces (ordre_id, piece_id, quantite, prix_unitaire) "
            "VALUES (?,?,?,?)",
            (ordre_id, piece_id, quantite, prix_unitaire),
        )
        numero = conn.execute(
            "SELECT numero FROM ordres WHERE id = ?", (ordre_id,)
        ).fetchone()
        motif = f"Ordre {numero['numero']}" if numero else f"Ordre {ordre_id}"
        conn.execute(
            "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) "
            "VALUES (?,?,?,?,?)",
            (piece_id, "Sortie", -quantite, motif, ordre_id),
        )
    return True


def retirer_piece_ordre(ligne_id: int) -> bool:
    """Retire une ligne de pièce d'un dossier et remet la quantité en stock."""
    with db() as conn:
        ligne_piece = conn.execute(
            "SELECT * FROM ordre_pieces WHERE id = ?", (ligne_id,)
        ).fetchone()
        if not ligne_piece:
            return False
        quantite = int(ligne_piece["quantite"] or 0)
        conn.execute("DELETE FROM ordre_pieces WHERE id = ?", (ligne_id,))
        conn.execute(
            "UPDATE pieces SET stock = stock + ? WHERE id = ?",
            (quantite, ligne_piece["piece_id"]),
        )
        numero = conn.execute(
            "SELECT numero FROM ordres WHERE id = ?", (ligne_piece["ordre_id"],)
        ).fetchone()
        motif = f"Retrait ordre {numero['numero']}" if numero else "Retrait pièce"
        conn.execute(
            "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) "
            "VALUES (?,?,?,?,?)",
            (ligne_piece["piece_id"], "Entrée", quantite, motif, ligne_piece["ordre_id"]),
        )
    return True


def alertes_stock() -> list[dict]:
    return lignes(
        "SELECT * FROM pieces WHERE actif = 1 AND stock <= stock_min ORDER BY (stock - stock_min), designation"
    )


def mouvements_recents(limite: int = 30) -> list[dict]:
    return lignes(
        """SELECT m.*, p.designation, p.reference
           FROM mouvements_stock m JOIN pieces p ON p.id = m.piece_id
           ORDER BY m.id DESC LIMIT ?""",
        (limite,),
    )


# ---------------------------------------------------------------------------
# Ventes au comptoir
# ---------------------------------------------------------------------------

def ventes_tous() -> list[dict]:
    return lignes(
        """SELECT v.*, c.nom AS client_nom, c.prenom AS client_prenom, c.societe AS client_societe,
                  veh.marque, veh.modele, veh.numero_serie, veh.type_engin
           FROM ventes v
           LEFT JOIN clients c ON c.id = v.client_id
           LEFT JOIN vehicules veh ON veh.id = v.vehicule_id
           ORDER BY v.id DESC"""
    )


def vente(vente_id: int) -> dict | None:
    return ligne("SELECT * FROM ventes WHERE id = ?", (vente_id,))


def vente_lignes(vente_id: int) -> list[dict]:
    return lignes(
        """SELECT vl.*, p.designation AS piece_designation, p.reference AS piece_reference, p.categorie
           FROM vente_lignes vl LEFT JOIN pieces p ON p.id = vl.piece_id
           WHERE vl.vente_id = ? ORDER BY vl.id""",
        (vente_id,),
    )


def creer_vente(type_vente: str, client_id: int | None, vehicule_id: int | None,
                lignes: list[dict], mode_paiement: str, statut: str,
                remise: float, notes: str, paye: float = 0.0) -> int:
    """Enregistre une vente au comptoir et débite le stock des pièces vendues.

    Une seule transaction couvre la vente, ses lignes et le débit du stock :
    si le stock est insuffisant, la vente entière est annulée (rollback).
    Retourne l'identifiant de la vente créée.
    """
    lignes = lignes or []
    with db() as conn:
        numero = prochain_numero_pour(conn, "ventes", "VEN")
        totaux = calculer_document({"remise": remise, "paye": paye}, lignes)
        vente_id = conn.execute(
            """INSERT INTO ventes (numero, date, type, client_id, vehicule_id, statut, mode_paiement, total_ttc, remise, paye, notes)
               VALUES (?,?,?,?,?, ?,?,?,?, ?,?)""",
            (
                numero, date.today().isoformat(), type_vente, client_id, vehicule_id, statut,
                mode_paiement, float(totaux.get("total_ttc") or 0), float(remise or 0),
                float(paye or 0), notes or "",
            ),
        ).lastrowid or 0
        for l in lignes:
            conn.execute(
                """INSERT INTO vente_lignes (vente_id, type, piece_id, designation, quantite, prix_unitaire, tva)
                   VALUES (?,?,?,?,?,?,?)""",
                (
                    vente_id, l.get("type") or type_vente, l.get("piece_id") or None,
                    l.get("designation") or "", float(l.get("quantite") or 1),
                    float(l.get("prix_unitaire") or 0), float(l.get("tva") or 20),
                ),
            )
            piece_id = l.get("piece_id")
            if piece_id:
                quantite = float(l.get("quantite") or 1)
                modifie = conn.execute(
                    "UPDATE pieces SET stock = stock - ? WHERE id = ? AND stock >= ?",
                    (quantite, piece_id, quantite),
                )
                if modifie.rowcount == 0:
                    raise ValueError(
                        f"Stock insuffisant pour « {l.get('designation')} » : {quantite} pièce(s) disponible(s)."
                    )
                conn.execute(
                    "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) VALUES (?,?,?,?,?)",
                    (piece_id, "Vente", -quantite, f"Vente au comptoir {numero}", None),
                )
    return int(vente_id)


def maj_vente(vente_id: int, statut: str, paye: float, mode_paiement: str, notes: str) -> None:
    """Met à jour le règlement d'une vente enregistrée au comptoir."""
    executer(
        "UPDATE ventes SET statut=?, paye=?, mode_paiement=?, notes=? WHERE id=?",
        (statut, float(paye or 0), mode_paiement, notes or "", vente_id),
    )


def annuler_vente(vente_id: int, motif: str = "") -> None:
    """Annule une vente au comptoir et restitue le stock des pièces vendues.

    Une vente déjà annulée lève ``ValueError`` : le stock ne peut pas être
    restitué deux fois. Le statut, les restitutions et les mouvements de stock
    sont écrits dans une seule transaction.
    """
    with db() as conn:
        vente = conn.execute("SELECT * FROM ventes WHERE id = ?", (vente_id,)).fetchone()
        if not vente:
            raise ValueError("Vente introuvable.")
        if (vente["statut"] or "") == "Annulée":
            raise ValueError("Cette vente est déjà annulée.")
        lignes_vente = conn.execute(
            "SELECT piece_id, quantite FROM vente_lignes WHERE vente_id = ?",
            (vente_id,),
        ).fetchall()
        for l in lignes_vente:
            piece_id = l["piece_id"]
            quantite = float(l["quantite"] or 0)
            if not piece_id or quantite <= 0:
                continue
            # La pièce peut avoir été supprimée : dans ce cas il n'y a rien à
            # restituer (la contrainte ON DELETE SET NULL a déjà vidé piece_id).
            existe = conn.execute("SELECT 1 FROM pieces WHERE id = ?", (piece_id,)).fetchone()
            if not existe:
                continue
            conn.execute("UPDATE pieces SET stock = stock + ? WHERE id = ?", (quantite, piece_id))
            conn.execute(
                "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) VALUES (?,?,?,?,?)",
                (
                    piece_id, "Annulation vente", quantite,
                    f"Annulation {vente['numero']}" + (f" — {motif}" if motif else ""),
                    None,
                ),
            )
        note = (vente["notes"] or "").strip()
        if motif:
            note = (note + "\n" if note else "") + f"Annulée : {motif}"
        conn.execute(
            "UPDATE ventes SET statut = 'Annulée', notes = ? WHERE id = ?",
            (note, vente_id),
        )


def ventes_mois() -> list[dict]:
    """Ventes du mois en cours (pour les indicateurs)."""
    return lignes(
        "SELECT * FROM ventes WHERE date >= ? ORDER BY date DESC",
        (date.today().replace(day=1).isoformat(),),
    )


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

def documents_tous(type_doc: str | None = None) -> list[dict]:
    sql = """SELECT d.*, c.nom AS client_nom, c.prenom AS client_prenom,
                    c.societe AS client_societe, o.numero AS ordre_numero
             FROM documents d
             LEFT JOIN clients c ON c.id = d.client_id
             LEFT JOIN ordres o ON o.id = d.ordre_id"""
    params: tuple = ()
    if type_doc:
        sql += " WHERE d.type = ?"
        params = (type_doc,)
    sql += " ORDER BY d.id DESC"
    return lignes(sql, params)


def document(doc_id: int) -> dict | None:
    return ligne("SELECT * FROM documents WHERE id = ?", (doc_id,))


def lignes_document(doc_id: int) -> list[dict]:
    return lignes(
        "SELECT * FROM document_lignes WHERE document_id = ? ORDER BY id", (doc_id,)
    )


def documents_ordre(ordre_id: int) -> list[dict]:
    return lignes("SELECT * FROM documents WHERE ordre_id = ? ORDER BY id DESC", (ordre_id,))


def creer_document_depuis_ordre(ordre_id: int, type_doc: str) -> int:
    """Crée un brouillon de devis/facture à partir de l'ordre et de ses lignes."""
    o = ordre(ordre_id)
    if not o:
        raise ValueError("Ordre introuvable")
    prefixe = "DEV" if type_doc == "devis" else "FAC"
    numero = prochain_numero("documents", prefixe)
    echeance = (date.today() + timedelta(days=30 if type_doc == "devis" else 0)).isoformat()
    notes = parametre(
        "mentions_devis" if type_doc == "devis" else "mentions_facture",
        "",
    )
    tva_defaut = _taux_tva()
    doc_id = executer(
        """INSERT INTO documents (numero, type, ordre_id, client_id, date, echeance,
                                  statut, tva, remise, notes)
           VALUES (?,?,?,?,?,?, 'Brouillon', ?, ?, ?)""",
        (numero, type_doc, ordre_id, o.get("client_id"), date.today().isoformat(),
         echeance, tva_defaut, float(o.get("remise") or 0), notes),
    )
    libelle = o.get("travaux") or o.get("diagnostic") or "Diagnostic et intervention"
    if float(o.get("main_oeuvre_ht") or 0) > 0:
        executer(
            "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
            "VALUES (?,?,?,?,?)",
            (doc_id, f"Main d'œuvre — {libelle}", 1, float(o["main_oeuvre_ht"]), tva_defaut),
        )
    if float(o.get("frais_diagnostic") or 0) > 0:
        executer(
            "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
            "VALUES (?,?,?,?,?)",
            (doc_id, "Frais de diagnostic", 1, float(o["frais_diagnostic"]), tva_defaut),
        )
    for p in pieces_ordre(ordre_id):
        executer(
            "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
            "VALUES (?,?,?,?,?)",
            (doc_id, f"{p['designation']} ({p['reference']})", p["quantite"],
             float(p["prix_unitaire"] or 0), tva_defaut),
        )
    return doc_id


def convertir_devis(facture_devis_id: int) -> int:
    """Transforme un devis accepté en facture (copie des lignes et règlements)."""
    devis = document(facture_devis_id)
    if not devis or devis["type"] != "devis":
        raise ValueError("Devis introuvable")
    if devis.get("statut") != "Accepté":
        raise ValueError("Seul un devis accepté peut être converti en facture.")
    existante = ligne(
        "SELECT numero FROM documents WHERE type = 'facture' AND origine_id = ?",
        (devis["id"],),
    )
    if existante:
        raise ValueError(
            f"Ce devis a déjà été converti en facture ({existante['numero']})."
        )
    numero = prochain_numero("documents", "FAC")
    facture_id = executer(
        """INSERT INTO documents (numero, type, ordre_id, client_id, date, echeance,
                                  statut, tva, remise, bonus, acompte, paye,
                                  mode_paiement, notes, origine_id)
           VALUES (?, 'facture', ?, ?, ?, ?, 'Brouillon', ?, ?, ?, ?, ?, ?, ?, ?)""",
        (numero, devis.get("ordre_id"), devis.get("client_id"), date.today().isoformat(),
         date.today().isoformat(), devis.get("tva") or 20, devis.get("remise") or 0,
         devis.get("bonus") or 0, devis.get("acompte") or 0,
         devis.get("paye") or 0, devis.get("mode_paiement") or "",
         devis.get("notes") or "", devis["id"]),
    )
    for ligne_doc in lignes_document(facture_devis_id):
        executer(
            "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
            "VALUES (?,?,?,?,?)",
            (facture_id, ligne_doc["designation"], ligne_doc["quantite"],
             ligne_doc["prix_unitaire"], ligne_doc["tva"]),
        )
    executer("UPDATE documents SET statut = 'Accepté' WHERE id = ?", (facture_devis_id,))
    return facture_id


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------

def rendez_vous_entre(debut: str, fin: str) -> list[dict]:
    return lignes(
        """SELECT r.*, c.nom AS client_nom, c.prenom AS client_prenom,
                  c.societe AS client_societe, c.telephone AS client_tel,
                  v.marque, v.modele, v.numero_serie
           FROM rendez_vous r
           LEFT JOIN clients c ON c.id = r.client_id
           LEFT JOIN vehicules v ON v.id = r.vehicule_id
           WHERE date(r.debut) BETWEEN date(?) AND date(?)
           ORDER BY r.debut""",
        (debut, fin),
    )


def rendez_vous_jour(jour: str | None = None) -> list[dict]:
    jour = jour or date.today().isoformat()
    return rendez_vous_entre(jour, jour)
