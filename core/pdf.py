"""Génération de documents PDF pour l'atelier DiagTrott (reçus, étiquettes, bon de dépôt)."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm as _mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)
from reportlab.lib.colors import HexColor

from core.db import parametre, definir_parametre

# Palette commune aux documents
BLEU = HexColor("#0f172a")
ACCENT = HexColor("#0ea5e9")
GRIS = HexColor("#64748b")
LIGNE = HexColor("#e2e8f0")
FOND = HexColor("#f8fafc")


# ---------------------------------------------------------------------------
# Styles PDF
# ---------------------------------------------------------------------------

def _styles() -> dict[str, ParagraphStyle]:
    return {
        "TitreDoc": ParagraphStyle("TitreDoc", fontName="Helvetica-Bold", fontSize=14, leading=18),
        "SousTitre": ParagraphStyle("SousTitre", fontName="Helvetica", fontSize=10, leading=14),
        "Section": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=9, leading=12),
        "Cellule": ParagraphStyle("Cellule", fontName="Helvetica", fontSize=8, leading=10),
        "CelluleDroite": ParagraphStyle(
            "CelluleDroite", fontName="Helvetica", fontSize=8, leading=10, alignment=TA_RIGHT
        ),
        "Petit": ParagraphStyle("Petit", fontName="Helvetica", fontSize=7, leading=9),
        "Mention": ParagraphStyle(
            "Mention", fontName="Helvetica-Oblique", fontSize=7, leading=9, textColor=HexColor("#555555")
        ),
    }


def _nombre(valeur, defaut: float = 0.0) -> float:
    """Convertit une valeur (None, chaîne, nombre) en float sans lever d'erreur."""
    try:
        return float(valeur)
    except (TypeError, ValueError):
        return defaut


def calculer_document(doc: dict, lignes: list[dict]) -> dict:
    """Calcule les totaux HT, TTC, TVA, remise, bonus pour un document."""
    doc = doc or {}
    lignes = lignes or []
    total_ht = 0.0
    total_tva = 0.0
    for ligne in lignes:
        base = _nombre(ligne.get("quantite")) * _nombre(ligne.get("prix_unitaire"))
        total_ht += base
        total_tva += base * _nombre(ligne.get("tva")) / 100.0
    remise = _nombre(doc.get("remise"))
    bonus = _nombre(doc.get("bonus"))
    total_ttc = max(0.0, total_ht + total_tva - remise - bonus)
    paye = _nombre(doc.get("paye"))
    acompte = _nombre(doc.get("acompte"))
    return {
        "total_ht": round(total_ht, 2),
        "total_tva": round(total_tva, 2),
        "remise": round(remise, 2),
        "bonus": round(bonus, 2),
        "total_ttc": round(total_ttc, 2),
        "paye": round(paye, 2),
        "acompte": round(acompte, 2),
        # L'acompte est un règlement déjà encaissé : il vient en déduction du
        # reste dû au même titre que le montant payé.
        "reste": round(max(0.0, total_ttc - acompte - paye), 2),
    }


def statut_paiement(total_ttc: float, paye: float, statut_actuel: str) -> str:
    """Suggère un statut de document en fonction du montant réglé."""
    if statut_actuel in ("Brouillon", "Refusé", "Annulé"):
        return statut_actuel
    total_ttc = _nombre(total_ttc)
    paye = _nombre(paye)
    if total_ttc <= 0:
        return statut_actuel
    if paye >= total_ttc - 0.01:
        return "Payée"
    if paye > 0:
        return "Partiel"
    return statut_actuel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def euros(valeur) -> str:
    """Formate un montant en euros."""
    try:
        return "%.2f €" % float(valeur or 0)
    except (TypeError, ValueError):
        return "0,00 €"


def date_fr(iso) -> str:
    """Convertit ISO DD/MM/AAAA ; vide -> « — ». """
    if not iso:
        return "—"
    if isinstance(iso, datetime):
        return iso.strftime("%d/%m/%Y")
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d/%m/%Y")
    except Exception:
        return str(iso)


def _escape(txt) -> str:
    """Échappement minimal ReportLab (accepte None et les non-chaînes)."""
    if txt is None:
        return ""
    return (
        str(txt).replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _entete_atelier(atelier: dict, styles: dict) -> list[Paragraph]:
    """Retourne la liste d'éléments d'en-tête atelier (2 colonnes)."""
    atelier = atelier or {}
    nom = atelier.get("nom") or "DiagTrott"
    tel = atelier.get("tel") or ""
    ville = atelier.get("ville") or ""
    cp = atelier.get("cp") or ""
    adresse = atelier.get("adresse") or ""
    email = atelier.get("email") or ""
    siret = atelier.get("siret") or ""
    tva = atelier.get("tva") or ""
    lignes = [
        Paragraph("<b>%s</b>" % _escape(nom), styles["Cellule"]),
    ]
    if adresse:
        lignes.append(Paragraph(_escape(adresse), styles["Petit"]))
    contact = " · ".join(
        str(x) for x in (tel, " ".join(str(p) for p in (cp, ville) if p)) if x
    )
    if contact:
        lignes.append(Paragraph(_escape(contact), styles["Petit"]))
    if email:
        lignes.append(Paragraph(_escape(email), styles["Petit"]))
    if siret:
        lignes.append(Paragraph("SIRET : %s" % _escape(siret), styles["Petit"]))
    if tva:
        lignes.append(Paragraph("TVA : %s" % _escape(tva), styles["Petit"]))
    return lignes


def _qr_image(donnees: str, taille_mm: float = 22):
    """Génère une image QR (PNG en mémoire) pour ReportLab."""
    if not donnees:
        return None
    try:
        import qrcode
        from io import BytesIO
        from reportlab.platypus import Image as RLImage

        qr = qrcode.make(str(donnees))
        tampon = BytesIO()
        qr.save(tampon, format="PNG")
        tampon.seek(0)
        return RLImage(tampon, width=taille_mm * _mm, height=taille_mm * _mm)
    except Exception:
        return None


def _nom_client(client: dict) -> str:
    client = client or {}
    prenom = client.get("prenom") or ""
    nom = client.get("nom") or ""
    parts = [str(p) for p in (prenom, nom) if p]
    return " ".join(parts).strip() or "—"


def _get_form_cols(cat: str) -> list[str]:
    """Retourne l'ordre des champs configuré pour une catégorie, ou la liste par défaut."""
    raw = parametre("form_%s_cols" % cat, "") or ""
    if raw.strip():
        return [c.strip() for c in raw.split(";") if c.strip()]
    defaults = {
        "Client": ["nom", "prenom", "telephone", "email", "adresse", "code_postal", "ville",
                    "societe", "siret", "tva"],
        "Véhicule": ["marque", "modele", "annee", "numero_serie", "kilometrage", "type_engin", "couleur"],
        "Dossier": ["date_reception", "date_prevue", "symptomes", "etat_entree", "code_suivi",
                     "frais_diagnostic", "non_reparable", "accessoires"],
        "Paiement": ["acompte", "reste_a_payer", "mode_reglement"],
    }
    return defaults.get(cat, [])


CHAMPS_CLIENT = {
    "nom", "prenom", "societe", "tel", "telephone", "email",
    "adresse", "cp", "code_postal", "ville", "siret", "tva",
}
CHAMPS_VEHICULE = {
    "marque", "modele", "annee", "numero_serie", "kilometrage", "type_engin", "couleur",
}


def _bloc_client(client: dict, vehicule: dict | None, styles: dict, cols: list[str] | None = None) -> list[Paragraph]:
    """Retourne les éléments client + véhicule selon l'ordre de colonnes configuré.

    ``cols`` peut être la liste des champs « Dossier » : dans ce cas, les champs
    client et véhicule sont pris dans leurs configurations respectives afin que
    l'identité du client et du véhicule soit toujours imprimée.
    """
    client = client or {}
    vehicule = vehicule or {}
    cols = list(cols or [])
    client_cols = [c for c in cols if c in CHAMPS_CLIENT] or _get_form_cols("Client")
    veh_cols = [c for c in cols if c in CHAMPS_VEHICULE] or _get_form_cols("Véhicule")
    elements: list[Paragraph] = []
    # Champs client (les alias « tel »/« cp » et les noms de colonnes SQL sont acceptés)
    if "nom" in client_cols or "prenom" in client_cols:
        name = _nom_client(client)
        societe = client.get("societe") or ""
        if societe:
            name = "%s (%s)" % (name, societe)
        elements.append(Paragraph("Client : %s" % _escape(name), styles["Cellule"]))
    if "tel" in client_cols or "telephone" in client_cols:
        tel = client.get("telephone") or client.get("tel") or "—"
        elements.append(Paragraph("Téléphone : %s" % _escape(tel), styles["Cellule"]))
    if "email" in client_cols:
        elements.append(Paragraph("E-mail : %s" % _escape(client.get("email") or "—"), styles["Cellule"]))
    if "adresse" in client_cols or "cp" in client_cols or "code_postal" in client_cols or "ville" in client_cols:
        adresse_parts = []
        if "adresse" in client_cols:
            adresse_parts.append(client.get("adresse") or "")
        if "cp" in client_cols or "code_postal" in client_cols:
            adresse_parts.append(client.get("code_postal") or client.get("cp") or "")
        if "ville" in client_cols:
            adresse_parts.append(client.get("ville") or "")
        adresse_parts = [str(p) for p in adresse_parts if p]
        if adresse_parts:
            elements.append(Paragraph("Adresse : %s" % _escape(" / ".join(adresse_parts)), styles["Cellule"]))
    # Champs véhicule
    vmarque = vehicule.get("marque") or ""
    vmodele = vehicule.get("modele") or ""
    vserie = vehicule.get("numero_serie") or ""
    vcouleur = vehicule.get("couleur") or ""
    vehicule_parts = []
    if "marque" in veh_cols and vmarque:
        vehicule_parts.append("Marque : %s" % _escape(vmarque))
    if "modele" in veh_cols and vmodele:
        vehicule_parts.append("Modèle : %s" % _escape(vmodele))
    if "type_engin" in veh_cols and vehicule.get("type_engin"):
        vehicule_parts.append("Type : %s" % _escape(vehicule.get("type_engin")))
    if "numero_serie" in veh_cols and vserie:
        vehicule_parts.append("N° série : %s" % _escape(vserie))
    if "couleur" in veh_cols and vcouleur:
        vehicule_parts.append("Couleur : %s" % _escape(vcouleur))
    if "kilometrage" in veh_cols:
        km = vehicule.get("kilometrage")
        if km:
            vehicule_parts.append("Kilométrage : %s" % _escape(km))
    if "annee" in veh_cols:
        annee = vehicule.get("annee")
        if annee:
            vehicule_parts.append("Année : %s" % _escape(annee))
    if vehicule_parts:
        elements.append(Paragraph(" | ".join(vehicule_parts), styles["Cellule"]))
    return elements


# ---------------------------------------------------------------------------
# Devis / facture
# ---------------------------------------------------------------------------

def pdf_document(doc: dict, lignes: list[dict], client: dict, vehicule: dict | None,
                 atelier: dict, totaux: dict | None = None, document_titre: str | None = None) -> bytes:
    """Génère un devis ou une facture A4."""
    doc = doc or {}
    lignes = lignes or []
    client = client or {}
    atelier = atelier or {}
    calcules = calculer_document(doc, lignes)
    if totaux:
        calcules.update({k: v for k, v in totaux.items() if v is not None})
    totaux = calcules

    styles = _styles()
    buffer = BytesIO()
    est_devis = (doc.get("type") or "devis") == "devis"
    titre = document_titre or ("DEVIS" if est_devis else "FACTURE")
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
        title="%s %s" % (titre, doc.get("numero", "")),
    )

    sous_titre = "Émis le %s" % date_fr(doc.get("date"))
    if doc.get("echeance"):
        sous_titre += " · Échéance le %s" % date_fr(doc.get("echeance"))
    if doc.get("statut"):
        sous_titre += " · Statut : %s" % _escape(doc.get("statut"))

    elements = [
        *_entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("%s N° %s" % (titre, _escape(doc.get("numero", ""))), styles["TitreDoc"]),
        Paragraph(sous_titre, styles["SousTitre"]),
        *_bloc_client(client, vehicule, styles),
        Spacer(1, 6 * _mm),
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
            Paragraph(_escape(ligne.get("designation") or ""), styles["Cellule"]),
            Paragraph("%g" % q, styles["CelluleDroite"]),
            Paragraph(euros(pu), styles["CelluleDroite"]),
            Paragraph("%g %%" % float(ligne.get("tva") or 0), styles["CelluleDroite"]),
            Paragraph(euros(q * pu), styles["CelluleDroite"]),
        ])
    if not lignes:
        donnees.append([Paragraph("Aucune ligne", styles["Cellule"]), "", "", "", ""])

    table = Table(donnees, colWidths=[88 * _mm, 14 * _mm, 24 * _mm, 16 * _mm, 32 * _mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#ffffff")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor("#ffffff"), FOND]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LIGNE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 5 * _mm))

    lignes_totaux = [
        ("Total HT", euros(totaux.get("total_ht"))),
        ("TVA", euros(totaux.get("total_tva"))),
    ]
    if totaux.get("remise"):
        lignes_totaux.append(("Remise", "- %s" % euros(totaux["remise"])))
    if totaux.get("bonus"):
        lignes_totaux.append(("Bonus réparation", "- %s" % euros(totaux["bonus"])))
    lignes_totaux.append(("Total TTC", euros(totaux.get("total_ttc"))))
    if not est_devis:
        # Le bloc « Paiement » est configurable dans Paramètres → Mise en page.
        cols_paiement = _get_form_cols("Paiement")
        if "acompte" in cols_paiement and totaux.get("acompte"):
            lignes_totaux.append(("Acompte versé", euros(totaux["acompte"])))
        lignes_totaux.append(("Déjà payé", euros(totaux.get("paye"))))
        if "reste_a_payer" in cols_paiement:
            lignes_totaux.append(("Reste à payer", euros(totaux.get("reste"))))
        mode_reglement = doc.get("mode_paiement") or ""
        if "mode_reglement" in cols_paiement and mode_reglement:
            lignes_totaux.append(("Mode de règlement", str(mode_reglement)))

    bloc = Table(
        [[Paragraph("<b>%s</b>" % label, styles["CelluleDroite"]),
          Paragraph(
              ("<b>%s</b>" % valeur) if label.startswith("Total") or label.startswith("Reste") else valeur,
              styles["CelluleDroite"],
          )] for label, valeur in lignes_totaux],
        colWidths=[52 * _mm, 40 * _mm],
    )
    bloc.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, LIGNE),
        ("LINEBELOW", (0, -1), (-1, -1), 1.2, BLEU),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    bloc.hAlign = "RIGHT"
    elements.append(bloc)
    elements.append(Spacer(1, 6 * _mm))

    if doc.get("notes"):
        elements.append(Paragraph("Notes", styles["Section"]))
        elements.append(Paragraph(_escape(doc["notes"]).replace("\n", "<br/>"), styles["Mention"]))
    elements.append(Spacer(1, 4 * _mm))
    elements.append(Paragraph(
        "Document généré par l'application DiagTrott. "
        "Les pièces et la main-d'œuvre sont détaillées ci-dessus. "
        "Bon pour accord : signature du client précédée de la mention « lu et approuvé ».",
        styles["Mention"],
    ))

    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


def pdf_devis(doc: dict, lignes: list[dict], client: dict, vehicule: dict | None,
              atelier: dict, totaux: dict | None = None) -> bytes:
    """Raccourci explicite pour un devis."""
    return pdf_document(dict(doc or {}, type="devis"), lignes, client, vehicule, atelier, totaux)


def pdf_facture(doc: dict, lignes: list[dict], client: dict, vehicule: dict | None,
                atelier: dict, totaux: dict | None = None) -> bytes:
    """Raccourci explicite pour une facture."""
    return pdf_document(dict(doc or {}, type="facture"), lignes, client, vehicule, atelier, totaux)


def pdf_vente(vente: dict, lignes: list[dict], client: dict, vehicule: dict | None,
             atelier: dict, totaux: dict | None = None) -> bytes:
    """Génère un reçu / facture de vente au comptoir (pièce, accessoire ou engin)."""
    doc = dict(vente or {})
    doc["type"] = "vente"
    doc.setdefault("remise", 0)
    doc.setdefault("paye", 0)
    doc.setdefault("acompte", 0)
    doc.setdefault("bonus", 0)
    return pdf_document(
        doc, lignes, client, vehicule, atelier, totaux, document_titre="FACTURE"
    )


# ---------------------------------------------------------------------------
# Étiquette à coller sur la trottinette (format 10 × 6 cm)
# ---------------------------------------------------------------------------

def pdf_etiquette(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:
    """Étiquette 100 × 60 mm à coller sur le véhicule."""
    styles = _styles()
    atelier = atelier or {}
    ordre = ordre or {}
    client = client or {}
    vehicule = vehicule or {}
    largeur, hauteur = 100 * _mm, 60 * _mm
    marge = 5 * _mm
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=(largeur, hauteur),
        leftMargin=marge, rightMargin=marge, topMargin=marge, bottomMargin=marge,
        title="Étiquette %s" % ordre.get("numero", ""),
    )
    # Largeur utile : 100 - 2 × 5 = 90 mm
    elements = []
    elements.append(Paragraph("<b>%s</b>" % _escape(atelier.get("nom") or "DiagTrott"), styles["Cellule"]))
    contact = " · ".join(
        str(x) for x in (atelier.get("tel"), atelier.get("ville")) if x
    )
    if contact:
        elements.append(Paragraph(_escape(contact), styles["Petit"]))
    elements.append(Spacer(1, 2 * _mm))
    elements.append(Paragraph("<b>Dossier %s</b>" % _escape(ordre.get("numero", "")), styles["TitreDoc"]))
    elements.append(Paragraph("Reçu le %s" % date_fr(ordre.get("date_reception")), styles["Petit"]))
    elements.append(Spacer(1, 1.5 * _mm))

    # Bloc QR + informations, sur deux colonnes, pour tenir dans 60 mm de haut
    vmarque = vehicule.get("marque") or ""
    vmodele = vehicule.get("modele") or ""
    vehicule_txt = " ".join(str(x) for x in (vmarque, vmodele) if x) or "—"
    serie = vehicule.get("numero_serie")
    infos = [
        Paragraph("Client : <b>%s</b>" % _escape(_nom_client(client)), styles["Cellule"]),
        Paragraph("Véhicule : <b>%s</b>" % _escape(vehicule_txt), styles["Cellule"]),
    ]
    if serie:
        infos.append(Paragraph("N° série : %s" % _escape(serie), styles["Petit"]))
    infos.append(
        Paragraph(
            "Code suivi : <b>%s</b>" % _escape(ordre.get("code_suivi") or "—"),
            styles["Petit"],
        )
    )
    qr = _qr_image(ordre.get("code_suivi") or ordre.get("numero"), 16)
    if qr is not None:
        bloc_qr = Table([[qr, infos]], colWidths=[18 * _mm, 72 * _mm])
        bloc_qr.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        elements.append(bloc_qr)
    else:
        elements.extend(infos)
    elements.append(Spacer(1, 1.5 * _mm))
    elements.append(Paragraph(
        "Coller cette étiquette sur le véhicule. Ne pas retirer avant restitution.",
        styles["Mention"],
    ))
    doc_pdf.build(elements)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Bon de réception client (A4) – document remis au dépôt
# ---------------------------------------------------------------------------

def pdf_bon_reception(ordre: dict, client: dict, vehicule: dict | None, atelier: dict,
                      accessoires: list[str] | None = None) -> bytes:
    """Bon de réception A4 remis au client à la prise en charge."""
    ordre = ordre or {}
    client = client or {}
    atelier = atelier or {}
    styles = _styles()
    buffer = BytesIO()
    titre = "BON DE RÉCEPTION"
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
        title=titre,
    )
    cols_dossier = _get_form_cols("Dossier")
    elements = [
        *_entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("Bon de réception N° %s" % _escape(ordre.get("numero", "")), styles["TitreDoc"]),
        Paragraph(
            "Reçu le %s · Restitution prévue le %s"
            % (date_fr(ordre.get("date_reception")), date_fr(ordre.get("date_prevue"))),
            styles["SousTitre"],
        ),
        *_bloc_client(client, vehicule, styles, cols=cols_dossier),
        Spacer(1, 6 * _mm),
        Paragraph("Détails du dépôt", styles["Section"]),
    ]
    accessoires = [str(a) for a in (accessoires or [])]
    # Champs à texte libre : rendus en paragraphes indépendants pour qu'ils puissent
    # se répartir sur plusieurs pages (une cellule de tableau ne se coupe pas).
    champs_longs = []
    if "etat_entree" in cols_dossier:
        champs_longs.append(("État constaté", ordre.get("etat_entree") or "Non renseigné"))
    if "symptomes" in cols_dossier:
        champs_longs.append(("Symptômes déclarés", ordre.get("symptomes") or "—"))
    # Champs courts : tableau dynamique selon les champs sélectionnés
    lignes_tableau = []
    if "code_suivi" in cols_dossier:
        lignes_tableau.append([Paragraph("<b>Code de suivi</b>", styles["Cellule"]),
                               Paragraph(_escape(ordre.get("code_suivi") or "—"), styles["Cellule"])])
    if "accessoires" in cols_dossier or "accesoires" in cols_dossier:
        acc = ", ".join(accessoires) if accessoires else "Aucun"
        lignes_tableau.append([Paragraph("<b>Accessoires laissés</b>", styles["Cellule"]),
                               Paragraph(_escape(acc), styles["Cellule"])])
    # Si aucun champ spécifique n'est sélectionné, on affiche les par défaut
    if not champs_longs and not lignes_tableau:
        champs_longs = [
            ("État constaté", ordre.get("etat_entree") or "Non renseigné"),
            ("Symptômes déclarés", ordre.get("symptomes") or "—"),
        ]
        lignes_tableau = [
            [Paragraph("<b>Accessoires laissés</b>", styles["Cellule"]),
             Paragraph(_escape(", ".join(accessoires) or "Aucun"), styles["Cellule"])],
            [Paragraph("<b>Code de suivi</b>", styles["Cellule"]),
             Paragraph(_escape(ordre.get("code_suivi") or "—"), styles["Cellule"])],
        ]
    # NB : on échappe d'abord le texte puis on convertit les sauts de ligne,
    # sinon « <br/> » serait lui-même échappé et affiché en clair.
    for libelle, valeur in champs_longs:
        elements.append(Paragraph("<b>%s</b>" % libelle, styles["Cellule"]))
        elements.append(Paragraph(_escape(valeur).replace("\n", "<br/>"), styles["Cellule"]))
        elements.append(Spacer(1, 2 * _mm))
    if lignes_tableau:
        tableau = Table(lignes_tableau, colWidths=[45 * _mm, 129 * _mm])
        tableau.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#000000")),
            ("BACKGROUND", (0, 0), (0, -1), HexColor("#FFFFFF")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(tableau)
    elements.append(Spacer(1, 8 * _mm))
    elements.append(Paragraph(
        "Conservez ce bon : il vous sera demandé lors de la restitution du véhicule. "
        "Les frais de diagnostic peuvent être facturés si le devis est refusé.",
        styles["Mention"],
    ))
    elements.append(Spacer(1, 12 * _mm))
    elements.append(Paragraph("Signature du client ____________________", styles["Petit"]))
    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Bon de prise en charge (PDF) – version courte
# ---------------------------------------------------------------------------

def pdf_prise_en_charge(ordre: dict, client: dict, vehicule: dict | None, atelier: dict,
                        accessoires: list[str] | None = None) -> bytes:
    """PDF « Bon de prise en charge » rapide (1 page)."""
    ordre = ordre or {}
    client = client or {}
    atelier = atelier or {}
    titre = "Bon de prise en charge"
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
        title=titre,
    )
    cols_dossier = _get_form_cols("Dossier")
    elements = [
        *_entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph(titre, styles["TitreDoc"]),
        Spacer(1, 4 * _mm),
        *_bloc_client(client, vehicule, styles, cols=cols_dossier),
        Spacer(1, 6 * _mm),
        Paragraph("Date : %s" % date_fr(ordre.get("date_reception")), styles["Petit"]),
        Paragraph("Dossier N° : %s" % _escape(ordre.get("numero", "")), styles["Petit"]),
    ]
    if accessoires:
        elements.append(Paragraph(
            "<b>Accessoires</b> : %s" % _escape(", ".join(str(a) for a in accessoires)),
            styles["Petit"],
        ))
    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Attestation d'irréparabilité (PDF)
# ---------------------------------------------------------------------------

def pdf_attestation(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:
    """Attestation d'irréparabilité remise au client."""
    ordre = ordre or {}
    client = client or {}
    vehicule = vehicule or {}
    atelier = atelier or {}
    titre = "Attestation d'irréparabilité"
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
        title=titre,
    )
    vmarque = vehicule.get("marque") or ""
    vmodele = vehicule.get("modele") or ""
    vserie = vehicule.get("numero_serie") or ""
    vehicule_txt = " ".join(str(x) for x in (vmarque, vmodele) if x) or "—"
    elements = [
        *_entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("ATTESTATION D'IRRÉPARABILITÉ", styles["TitreDoc"]),
        Spacer(1, 6 * _mm),
        Paragraph("Dossier N° : %s" % _escape(ordre.get("numero", "")), styles["Petit"]),
        Paragraph("Date de réception : %s" % date_fr(ordre.get("date_reception")), styles["Petit"]),
        Spacer(1, 6 * _mm),
        *_bloc_client(client, vehicule, styles, cols=_get_form_cols("Client")),
        Spacer(1, 8 * _mm),
        Paragraph(
            "Le véhicule <b>%s</b> ne peut pas être réparé." % _escape(vehicule_txt),
            styles["Cellule"],
        ),
    ]
    if vserie:
        elements.append(Paragraph("N° de série : %s" % _escape(vserie), styles["Petit"]))
    diagnostic = ordre.get("diagnostic") or ordre.get("symptomes")
    if diagnostic:
        elements.append(Spacer(1, 4 * _mm))
        elements.append(Paragraph(
            "Constat : %s" % _escape(diagnostic).replace("\n", "<br/>"),
            styles["Cellule"],
        ))
    elements.extend([
        Spacer(1, 8 * _mm),
        Paragraph(
            "La réparation est techniquement impossible ou économiquement non viable. "
            "Le véhicule est restitué au client dans l'état où il a été reçu.",
            styles["Mention"],
        ),
        Spacer(1, 12 * _mm),
        Paragraph("Signature de l'atelier ____________________", styles["Petit"]),
        Spacer(1, 8 * _mm),
        Paragraph("Signature du client ____________________", styles["Petit"]),
    ])
    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Nouveau : Bon de dépôt (modèle complet A4 double exemplaire)
# ---------------------------------------------------------------------------

def pdf_bon_depot(ordre: dict, client: dict, vehicule: dict | None, atelier: dict,
                  accessoires: list[str] | None = None) -> bytes:
    """
    Génère un bon de dépôt A4 format **double exemplaire** (ligne de coupe simulée).
    Ce document est remis au client à la prise en charge de la trottinette.
    Il prouve l'état de l'appareil à l'entrée et rappelle les conditions de réparation.
    """
    ordre = ordre or {}
    client = client or {}
    vehicule = vehicule or {}
    atelier = atelier or {}
    titre = "BON DE DÉPÔT"
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
        title=titre,
    )

    cols_dossier = _get_form_cols("Dossier")

    # --- Bloc haut : Atelier (gauche) / Numéro dossier (droite) ---
    entete_list = _entete_atelier(atelier, styles)
    numero_dossier_p = Paragraph("<b>N° dossier : %s</b>" % _escape(ordre.get("numero", "")), styles["TitreDoc"])
    # Chaque Paragraph de l'en-tête est placé dans sa propre ligne du tableau imbriqué :
    # une cellule ne doit jamais contenir directement un Paragraph, mais une liste de flowables.
    entete_table = Table([[p] for p in entete_list], colWidths=[120 * _mm])
    entete_table.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    entete = Table([[entete_table, numero_dossier_p]], colWidths=[120 * _mm, 54 * _mm])
    entete.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    # --- Bloc client ---
    client_txt = _nom_client(client)
    tel_client = client.get("telephone") or client.get("tel") or "—"
    bloc_client = Paragraph(
        "Client : %s | Téléphone : %s" % (_escape(client_txt), _escape(tel_client)),
        styles["Cellule"],
    )

    # --- État du véhicule ---
    vmarque = vehicule.get("marque") or ""
    vmodele = vehicule.get("modele") or ""
    vserie = vehicule.get("numero_serie") or ""
    vvcouleur = vehicule.get("couleur") or ""
    vehicule_parts = [str(x) for x in (vmarque, vmodele, vvcouleur) if x]
    vehicule_txt = " / ".join(vehicule_parts) or "—"
    etat_vehicule = Paragraph(
        "Véhicule : %s | N° série : %s" % (_escape(vehicule_txt), _escape(vserie or "—")),
        styles["Cellule"],
    )

    # --- Accessoires ---
    accessoires_txt = ", ".join(str(a) for a in accessoires) if accessoires else "Aucun"
    acces_ligne = Paragraph("Accessoires laissés : %s" % _escape(accessoires_txt), styles["Cellule"])

    # --- Panne déclarée ---
    symptomes = ordre.get("symptomes") or "—"
    sympt_ligne = Paragraph(
        "Panne déclarée : %s" % _escape(symptomes).replace("\n", "<br/>"),
        styles["Cellule"],
    )

    # --- Prix / Conditions ---
    prix_da = ordre.get("frais_diagnostic")
    if prix_da in (None, ""):
        prix_da = ordre.get("prix_diagnostic")  # ancienne clé, tolérée
    if prix_da not in (None, ""):
        prix_ligne = "Prix diagnostic : %s € (non remboursé si réparation refusée)" % _escape(prix_da)
    else:
        prix_ligne = "Prix diagnostic : — (non remboursé si réparation refusée)"
    prix_parag = Paragraph(prix_ligne, styles["Cellule"])

    conditions = ordre.get("conditions_speciales") or ordre.get("conditions")
    if conditions:
        conditions_parag = Paragraph(
            "Conditions : %s" % _escape(conditions).replace("\n", "<br/>"),
            styles["Cellule"],
        )
    else:
        conditions_parag = Paragraph("Conditions : —", styles["Cellule"])

    # --- Signature ---
    signature_client = Paragraph("Signature du client ________________________________", styles["Petit"])

    # --- LIGNE DE COUPPE : séparation visuelle ---
    ligne_coupe = Paragraph("_" * 100, styles["Petit"])

    elements = [
        # Ligne du haut : atelier à gauche, numéro à droite
        entete,
        Spacer(1, 4 * _mm),
        # Client
        bloc_client,
        Spacer(1, 4 * _mm),
        # Véhicule
        etat_vehicule,
        Spacer(1, 4 * _mm),
        # Accessoires
        acces_ligne,
        Spacer(1, 4 * _mm),
        # Panne
        sympt_ligne,
        Spacer(1, 4 * _mm),
        # Prix / Conditions
        prix_parag,
        Spacer(1, 4 * _mm),
        conditions_parag,
        Spacer(1, 8 * _mm),
        # Ligne de coupe
        ligne_coupe,
        Spacer(1, 4 * _mm),
        # Signature
        signature_client,
    ]

    doc_pdf.build(elements, onFirstPage=lambda c, d: _pied(c, d, atelier, titre),
                  onLaterPages=lambda c, d: _pied(c, d, atelier, titre))
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Pied de page commun
# ---------------------------------------------------------------------------

def atelier_depuis_parametres(parametre) -> dict:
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


def _pied(c, d, atelier: dict, titre: str):
    """Pied de page : coordonnées atelier + numéro de page, dessinés sur le canvas."""
    atelier = atelier or {}
    try:
        largeur, _hauteur = c._pagesize
    except Exception:
        largeur, _hauteur = A4
    numero_page = getattr(d, "page", 1) or 1

    c.saveState()
    c.setStrokeColor(LIGNE)
    c.setLineWidth(0.6)
    c.line(18 * _mm, 18 * _mm, largeur - 18 * _mm, 18 * _mm)
    c.setFillColor(GRIS)
    c.setFont("Helvetica", 7.5)
    coordonnees = " · ".join(
        str(x) for x in (
            atelier.get("nom") or "DiagTrott",
            atelier.get("adresse"),
            " ".join(str(p) for p in (atelier.get("cp"), atelier.get("ville")) if p),
            ("Tél. %s" % atelier["tel"]) if atelier.get("tel") else "",
        ) if x
    )
    c.drawString(18 * _mm, 13 * _mm, coordonnees[:150])
    c.drawRightString(largeur - 18 * _mm, 13 * _mm, "%s — page %s" % (titre, numero_page))
    c.restoreState()