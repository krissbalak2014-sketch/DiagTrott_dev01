"""Calcul des totaux et génération des PDF (devis, facture, prise en charge)."""

from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.ui import euros, date_fr

BLEU = colors.HexColor("#0f172a")
ACCENT = colors.HexColor("#0ea5e9")
GRIS = colors.HexColor("#64748b")
LIGNE = colors.HexColor("#e2e8f0")
FOND = colors.HexColor("#f8fafc")


# ---------------------------------------------------------------------------
# Calculs
# ---------------------------------------------------------------------------

def calculer_document(doc: dict, lignes: list[dict]) -> dict:
    total_ht = 0.0
    total_tva = 0.0
    for ligne in lignes:
        base = float(ligne.get("quantite") or 0) * float(ligne.get("prix_unitaire") or 0)
        total_ht += base
        total_tva += base * float(ligne.get("tva") or 0) / 100.0
    remise = float(doc.get("remise") or 0)
    bonus = float(doc.get("bonus") or 0)
    total_ttc = max(0.0, total_ht + total_tva - remise - bonus)
    paye = float(doc.get("paye") or 0)
    acompte = float(doc.get("acompte") or 0)
    return {
        "total_ht": round(total_ht, 2),
        "total_tva": round(total_tva, 2),
        "remise": round(remise, 2),
        "bonus": round(bonus, 2),
        "total_ttc": round(total_ttc, 2),
        "paye": round(paye, 2),
        "acompte": round(acompte, 2),
        "reste": round(max(0.0, total_ttc - paye), 2),
    }


def statut_paiement(total_ttc: float, paye: float, statut_actuel: str) -> str:
    if statut_actuel in ("Brouillon", "Refusé", "Annulé"):
        return statut_actuel
    if total_ttc <= 0:
        return statut_actuel
    if paye >= total_ttc - 0.01:
        return "Payée"
    if paye > 0:
        return "Partiel"
    return statut_actuel


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("TitreDoc", parent=styles["Title"], fontName="Helvetica-Bold",
                              fontSize=22, textColor=BLEU, spaceAfter=2, alignment=0))
    styles.add(ParagraphStyle("SousTitre", parent=styles["Normal"], fontSize=9,
                              textColor=GRIS, spaceAfter=10))
    styles.add(ParagraphStyle("Section", parent=styles["Normal"], fontName="Helvetica-Bold",
                              fontSize=9, textColor=ACCENT, spaceBefore=10, spaceAfter=4))
    styles.add(ParagraphStyle("Petit", parent=styles["Normal"], fontSize=8, leading=11,
                              textColor=GRIS))
    styles.add(ParagraphStyle("Cellule", parent=styles["Normal"], fontSize=9, leading=12))
    styles.add(ParagraphStyle("CelluleDroite", parent=styles["Normal"], fontSize=9, leading=12,
                              alignment=2))
    styles.add(ParagraphStyle("Mention", parent=styles["Normal"], fontSize=7.5, leading=10,
                              textColor=GRIS))
    return styles


def _pied(canvas, doc, atelier: dict, titre: str):
    canvas.saveState()
    largeur, _ = A4
    canvas.setStrokeColor(LIGNE)
    canvas.setLineWidth(0.6)
    canvas.line(18 * mm, 18 * mm, largeur - 18 * mm, 18 * mm)
    canvas.setFillColor(GRIS)
    canvas.setFont("Helvetica", 7.5)
    pied = (
        f"{atelier.get('nom', 'Atelier EDPM')} · {atelier.get('adresse', '')} "
        f"{atelier.get('cp', '')} {atelier.get('ville', '')} · "
        f"SIRET {atelier.get('siret', '')} · TVA {atelier.get('tva', '')}"
    )
    canvas.drawString(18 * mm, 13 * mm, pied[:150])
    canvas.drawRightString(largeur - 18 * mm, 13 * mm, f"{titre} — page {doc.page}")
    canvas.restoreState()


def _entete_atelier(atelier: dict, styles) -> Table:
    gauche = [
        Paragraph(f"<b>{escape(atelier.get('nom', 'Atelier EDPM'))}</b>", styles["Cellule"]),
        Paragraph(escape(atelier.get("adresse", "")), styles["Petit"]),
        Paragraph(
            f"{escape(atelier.get('cp', ''))} {escape(atelier.get('ville', ''))}",
            styles["Petit"],
        ),
        Paragraph(
            f"Tél. {escape(atelier.get('tel', ''))} · {escape(atelier.get('email', ''))}",
            styles["Petit"],
        ),
        Paragraph(
            f"SIRET {escape(atelier.get('siret', ''))} · TVA {escape(atelier.get('tva', ''))}",
            styles["Petit"],
        ),
    ]
    droite = [
        Paragraph("", styles["Petit"]),
        Paragraph(f"<b>{escape(atelier.get('nom', ''))}</b>", styles["Cellule"]),
        Paragraph("Réparation trottinettes & EDPM", styles["Petit"]),
    ]
    table = Table([[gauche, droite]], colWidths=[110 * mm, 64 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def _bloc_client(client: dict, vehicule: dict | None, styles) -> Table:
    infos = [
        Paragraph("<b>CLIENT</b>", styles["Section"]),
        Paragraph(escape(_nom_client(client)), styles["Cellule"]),
        Paragraph(escape(client.get("adresse") or ""), styles["Petit"]),
        Paragraph(
            escape(" ".join(x for x in (client.get("code_postal"), client.get("ville")) if x)),
            styles["Petit"],
        ),
        Paragraph(
            escape(" · ".join(x for x in (client.get("telephone"), client.get("email")) if x)),
            styles["Petit"],
        ),
    ]
    if vehicule:
        infos_v = [
            Paragraph("<b>VÉHICULE</b>", styles["Section"]),
            Paragraph(
                escape(" ".join(x for x in (vehicule.get("marque"), vehicule.get("modele")) if x)),
                styles["Cellule"],
            ),
            Paragraph(
                escape(
                    f"N° série : {vehicule.get('numero_serie') or '—'}"
                ),
                styles["Petit"],
            ),
            Paragraph(
                escape(
                    f"{vehicule.get('type_engin') or ''} · {vehicule.get('kilometrage') or 0} km"
                ),
                styles["Petit"],
            ),
        ]
    else:
        infos_v = [Paragraph("", styles["Petit"])]
    table = Table([[infos, infos_v]], colWidths=[100 * mm, 74 * mm])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def _nom_client(client: dict) -> str:
    nom = " ".join(x for x in (client.get("prenom"), client.get("nom")) if x)
    return f"{client.get('societe')} — {nom}" if client.get("societe") else nom


# ---------------------------------------------------------------------------
# Devis / facture
# ---------------------------------------------------------------------------

def pdf_document(doc: dict, lignes: list[dict], client: dict, vehicule: dict | None,
                 atelier: dict, totaux: dict | None = None) -> bytes:
    styles = _styles()
    totaux = totaux or calculer_document(doc, lignes)
    buffer = BytesIO()
    est_devis = doc.get("type") == "devis"
    titre = "DEVIS" if est_devis else "FACTURE"
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=24 * mm,
        title=f"{titre} {doc.get('numero', '')}",
    )
    elements = [
        _entete_atelier(atelier, styles),
        Spacer(1, 10 * mm),
        Paragraph(f"{titre} N° {escape(doc.get('numero', ''))}", styles["TitreDoc"]),
        Paragraph(
            f"Émis le {date_fr(doc.get('date'))}"
            + (f" · Échéance le {date_fr(doc.get('echeance'))}" if doc.get("echeance") else "")
            + f" · Statut : {escape(doc.get('statut', ''))}",
            styles["SousTitre"],
        ),
        _bloc_client(client or {}, vehicule, styles),
        Spacer(1, 6 * mm),
    ]

    donnees = [[
        Paragraph("<b>Désignation</b>", styles["Cellule"]),
        Paragraph("<b>Qté</b>", styles["CelluleDroite"]),
        Paragraph("<b>P.U. HT</b>", styles["CelluleDroite"]),
        Paragraph("<b>TVA</b>", styles["CelluleDroite"]),
        Paragraph("<b>Total HT</b>", styles["CelluleDroite"]),
    ]]
    for ligne in lignes:
        q = float(ligne.get("quantite") or 0)
        pu = float(ligne.get("prix_unitaire") or 0)
        donnees.append([
            Paragraph(escape(str(ligne.get("designation") or "")), styles["Cellule"]),
            Paragraph(f"{q:g}", styles["CelluleDroite"]),
            Paragraph(euros(pu), styles["CelluleDroite"]),
            Paragraph(f"{float(ligne.get('tva') or 0):g} %", styles["CelluleDroite"]),
            Paragraph(euros(q * pu), styles["CelluleDroite"]),
        ])
    if not lignes:
        donnees.append([Paragraph("Aucune ligne", styles["Cellule"]), "", "", "", ""])

    table = Table(donnees, colWidths=[88 * mm, 14 * mm, 24 * mm, 16 * mm, 32 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FOND]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LIGNE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 5 * mm))

    lignes_totaux = [
        ("Total HT", euros(totaux["total_ht"])),
        ("TVA", euros(totaux["total_tva"])),
    ]
    if totaux["remise"]:
        lignes_totaux.append(("Remise", f"- {euros(totaux['remise'])}"))
    if totaux["bonus"]:
        lignes_totaux.append(("Bonus réparation", f"- {euros(totaux['bonus'])}"))
    lignes_totaux.append(("Total TTC", euros(totaux["total_ttc"])))
    if not est_devis:
        if totaux["acompte"]:
            lignes_totaux.append(("Acompte versé", euros(totaux["acompte"])))
        lignes_totaux.append(("Déjà payé", euros(totaux["paye"])))
        lignes_totaux.append(("Reste à payer", euros(totaux["reste"])))

    bloc = Table(
        [[Paragraph(f"<b>{label}</b>", styles["CelluleDroite"]),
          Paragraph(f"<b>{valeur}</b>" if label.startswith("Total") or label.startswith("Reste") else valeur,
                    styles["CelluleDroite"])] for label, valeur in lignes_totaux],
        colWidths=[52 * mm, 40 * mm],
    )
    bloc.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, LIGNE),
        ("LINEBELOW", (0, -1), (-1, -1), 1.2, BLEU),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(bloc)
    elements.append(Spacer(1, 6 * mm))

    if doc.get("notes"):
        elements.append(Paragraph("Notes", styles["Section"]))
        elements.append(Paragraph(escape(doc["notes"]).replace("\n", "<br/>"), styles["Mention"]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(
        "Document généré par l'application DiagTrott. "
        "Les pièces et la main-d'œuvre sont détaillées ci-dessus. "
        "Bon pour accord : signature du client précédée de la mention « lu et approuvé ».",
        styles["Mention"],
    ))

    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Bon de prise en charge
# ---------------------------------------------------------------------------

def pdf_prise_en_charge(ordre: dict, client: dict, vehicule: dict | None, atelier: dict,
                        accessoires: list[str] | None = None) -> bytes:
    styles = _styles()
    buffer = BytesIO()
    titre = "BON DE PRISE EN CHARGE"
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=24 * mm,
        title=f"Prise en charge {ordre.get('numero', '')}",
    )
    elements = [
        _entete_atelier(atelier, styles),
        Spacer(1, 10 * mm),
        Paragraph(f"Prise en charge N° {escape(ordre.get('numero', ''))}", styles["TitreDoc"]),
        Paragraph(
            f"Déposé le {date_fr(ordre.get('date_reception'))} · "
            f"Restitution prévue le {date_fr(ordre.get('date_prevue'))}",
            styles["SousTitre"],
        ),
        _bloc_client(client or {}, vehicule, styles),
        Spacer(1, 6 * mm),
        Paragraph("État et accessoires au dépôt", styles["Section"]),
    ]
    accessoires = accessoires or []
    etat = ordre.get("etat_entree") or "Non renseigné"
    tableau = Table([
        [Paragraph("<b>Accessoires laissés</b>", styles["Cellule"]),
         Paragraph(escape(", ".join(accessoires) or "Aucun"), styles["Cellule"])],
        [Paragraph("<b>État constaté</b>", styles["Cellule"]),
         Paragraph(escape(etat), styles["Cellule"])],
        [Paragraph("<b>Symptômes déclarés</b>", styles["Cellule"]),
         Paragraph(escape(ordre.get("symptomes") or "—").replace("\n", "<br/>"), styles["Cellule"])],
    ], colWidths=[45 * mm, 129 * mm])
    tableau.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, LIGNE),
        ("BACKGROUND", (0, 0), (0, -1), FOND),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(tableau)
    elements.append(Spacer(1, 8 * mm))
    elements.append(Paragraph(
        "Le client reconnaît avoir déposé le véhicule dans l'état décrit ci-dessus et accepte "
        "que l'atelier réalise un diagnostic. Toute intervention sera soumise à un devis préalable. "
        "Les frais de diagnostic peuvent être facturés si le devis est refusé.",
        styles["Mention"],
    ))
    elements.append(Spacer(1, 14 * mm))
    signature = Table([
        [Paragraph("Signature du client<br/><br/><br/>", styles["Petit"]),
         Paragraph("Signature de l'atelier<br/><br/><br/>", styles["Petit"])],
    ], colWidths=[87 * mm, 87 * mm])
    signature.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.4, LIGNE),
        ("BOX", (1, 0), (1, 0), 0.4, LIGNE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(signature)

    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Attestation d'irréparabilité
# ---------------------------------------------------------------------------

def pdf_attestation(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:
    styles = _styles()
    buffer = BytesIO()
    titre = "ATTESTATION D'IRRÉPARABILITÉ"
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=24 * mm,
        title=f"Attestation {ordre.get('numero', '')}",
    )
    elements = [
        _entete_atelier(atelier, styles),
        Spacer(1, 14 * mm),
        Paragraph("ATTESTATION D'IRRÉPARABILITÉ", styles["TitreDoc"]),
        Paragraph(f"Réf. dossier : {escape(ordre.get('numero', ''))}", styles["SousTitre"]),
        _bloc_client(client or {}, vehicule, styles),
        Spacer(1, 8 * mm),
        Paragraph(
            "Je soussigné, responsable de l'atelier, atteste que le véhicule désigné ci-dessus, "
            "déposé par le client, a fait l'objet d'un diagnostic et ne peut pas être réparé dans "
            "des conditions économiquement et techniquement raisonnables.",
            styles["Cellule"],
        ),
        Spacer(1, 4 * mm),
        Paragraph("Motif du diagnostic", styles["Section"]),
        Paragraph(
            escape(ordre.get("diagnostic") or ordre.get("travaux") or "Pièce introuvable ou "
                   "réparation supérieure à la valeur du véhicule.").replace("\n", "<br/>"),
            styles["Cellule"],
        ),
        Spacer(1, 4 * mm),
        Paragraph("Observations", styles["Section"]),
        Paragraph(
            escape(ordre.get("symptomes") or "—").replace("\n", "<br/>"),
            styles["Cellule"],
        ),
        Spacer(1, 16 * mm),
        Paragraph(
            f"Fait à {escape(atelier.get('ville', ''))}, le {date_fr(ordre.get('date_cloture'))}.",
            styles["Cellule"],
        ),
        Spacer(1, 20 * mm),
        Paragraph("Signature et cachet de l'atelier<br/><br/><br/>", styles["Petit"]),
    ]
    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------\n# Étiquette à coller sur le scooter\n# ---------------------------------------------------------------------------\n\ndef pdf_etiquette(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:\n    from reportlab.lib.pagesizes import landscape\n    from reportlab.lib.units import mm as _mm\n\n    styles = _styles()\n    largeur, hauteur = 100 * _mm, 60 * _mm\n    buffer = BytesIO()\n    doc_pdf = SimpleDocTemplate(\n        buffer, pagesize=(largeur, hauteur),\n        leftMargin=6 * _mm, rightMargin=6 * _mm, topMargin=6 * _mm, bottomMargin=6 * _mm,\n        title=f\"Étiquette {ordre.get('numero', '')}\",\n    )\n    elements = []\n    elements.append(Paragraph(f\"<b>{escape(atelier.get('nom', 'DiagTrott'))}</b>\", styles[\"Cellule\"]))\n    elements.append(Paragraph(\n        escape(\" · \".join(x for x in (atelier.get(\"tel\"), atelier.get(\"ville\")) if x)),\n        styles[\"Petit\"],\n    ))\n    elements.append(Spacer(1, 3 * _mm))\n    elements.append(Paragraph(f\"<b>DOSSIER {escape(ordre.get('numero', ''))}</b>\", styles[\"TitreDoc\"]))\n    elements.append(Paragraph(\n        f\"Reçu le {date_fr(ordre.get('date_reception'))}\", styles[\"Petit\"]\n    ))\n    elements.append(Spacer(1, 2 * _mm))\n    client_txt = _nom_client(client or {})\n    elements.append(Paragraph(f\"Client : <b>{escape(client_txt)}</b>\", styles[\"Cellule\"]))\n    vehicule_txt = \" \".join(x for x in ((vehicule or {}).get(\"marque\"), (vehicule or {}).get(\"modele\")) if x)\n    elements.append(Paragraph(f\"Véhicule : <b>{escape(vehicule_txt or '—')}</b>\", styles[\"Cellule\"]))\n    serie = (vehicule or {}).get(\"numero_serie\")\n    if serie:\n        elements.append(Paragraph(f\"N° série : {escape(str(serie))}\", styles[\"Petit\"]))\n    elements.append(Paragraph(\n        f\"Code suivi : <b>{escape(ordre.get('code_suivi') or '—')}</b>\", styles[\"Petit\"]\n    ))\n    elements.append(Spacer(1, 2 * _mm))\n    elements.append(Paragraph(\n        \"Coller cette étiquette sur le véhicule. Ne pas retirer avant restitution.\",\n        styles[\"Mention\"],\n    ))\n    doc_pdf.build(elements)\n    return buffer.getvalue()\n\n\n# ---------------------------------------------------------------------------\n# Bon de réception (pour le client)\n# ---------------------------------------------------------------------------\n\ndef pdf_bon_reception(ordre: dict, client: dict, vehicule: dict | None, atelier: dict,\n                      accessoires: list[str] | None = None) -> bytes:\n    styles = _styles()\n    buffer = BytesIO()\n    titre = \"BON DE RÉCEPTION\"\n    doc_pdf = SimpleDocTemplate(\n        buffer, pagesize=A4,\n        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=24 * mm,\n        title=f\"Réception {ordre.get('numero', '')}\",\n    )\n    elements = [\n        _entete_atelier(atelier, styles),\n        Spacer(1, 10 * mm),\n        Paragraph(f\"Bon de réception N° {escape(ordre.get('numero', ''))}\", styles[\"TitreDoc\"]),\n        Paragraph(\n            f\"Reçu le {date_fr(ordre.get('date_reception'))} · Restitution prévue le \"\n            f\"{date_fr(ordre.get('date_prevue'))}\",\n            styles[\"SousTitre\"],\n        ),\n        _bloc_client(client or {}, vehicule, styles),\n        Spacer(1, 6 * mm),\n        Paragraph(\"Détails du dépôt\", styles[\"Section\"]),\n    ]\n    accessoires = accessoires or []\n    tableau = Table([\n        [Paragraph(\"<b>Accessoires laissés</b>\", styles[\"Cellule\"]),\n         Paragraph(escape(\", \".join(accessoires) or \"Aucun\"), styles[\"Cellule\"])],\n        [Paragraph(\"<b>État constaté</b>\", styles[\"Cellule\"]),\n         Paragraph(escape(ordre.get(\"etat_entree\") or \"Non renseigné\"), styles[\"Cellule\"])],\n        [Paragraph(\"<b>Symptômes déclarés</b>\", styles[\"Cellule\"]),\n         Paragraph(escape(ordre.get(\"symptomes\") or \"—\").replace(\"\\n\", \"<br/>\"), styles[\"Cellule\"])],\n        [Paragraph(\"<b>Code de suivi</b>\", styles[\"Cellule\"]),\n         Paragraph(f\"<b>{escape(ordre.get('code_suivi') or '—')}</b>\", styles[\"Cellule\"])],\n    ], colWidths=[45 * mm, 129 * mm])\n    tableau.setStyle(TableStyle([\n        (\"GRID\", (0, 0), (-1, -1), 0.4, LIGNE),\n        (\"BACKGROUND\", (0, 0), (0, -1), FOND),\n        (\"VALIGN\", (0, 0), (-1, -1), \"TOP\"),\n        (\"TOPPADDING\", (0, 0), (-1, -1), 6),\n        (\"BOTTOMPADDING\", (0, 0), (-1, -1), 6),\n    ]))\n    elements.append(tableau)\n    elements.append(Spacer(1, 8 * mm))\n    elements.append(Paragraph(\n        \"Conservez ce bon : il vous sera demandé lors de la restitution du véhicule. \"\n        \"Les frais de diagnostic peuvent être facturés si le devis est refusé.\",\n        styles[\"Mention\"],\n    ))\n    elements.append(Spacer(1, 12 * mm))\n    elements.append(Paragraph(\"Signature du client ____________________\", styles[\"Petit\"]))\n    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),\n                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))\n    return buffer.getvalue()\n\n\ndef atelier_depuis_parametres(parametre) -> dict:
    """Construit le dict d'en-tête PDF à partir des paramètres de la base."""
    return {
        "nom": parametre("atelier_nom", "Atelier EDPM"),
        "adresse": parametre("atelier_adresse", ""),
        "cp": parametre("atelier_cp", ""),
        "ville": parametre("atelier_ville", ""),
        "tel": parametre("atelier_tel", ""),
        "email": parametre("atelier_email", ""),
        "siret": parametre("atelier_siret", ""),
        "tva": parametre("atelier_tva", ""),
    }
