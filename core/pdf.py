"""Génération de documents PDF pour l'atelier DiagTrott (reçus, étiquettes, bon de dépôt)."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm as _mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)
from reportlab.lib.colors import HexColor

from core.db import parametre, definir_parametre


# ---------------------------------------------------------------------------
# Styles PDF
# ---------------------------------------------------------------------------

def _styles() -> dict[str, ParagraphStyle]:
    return {
        "TitreDoc": ParagraphStyle("TitreDoc", fontName="Helvetica-Bold", fontSize=14, leading=18),
        "SousTitre": ParagraphStyle("SousTitre", fontName="Helvetica", fontSize=10, leading=14),
        "Section": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=9, leading=12),
        "Cellule": ParagraphStyle("Cellule", fontName="Helvetica", fontSize=8, leading=10),
        "Petit": ParagraphStyle("Petit", fontName="Helvetica", fontSize=7, leading=9),
        "Mention": ParagraphStyle(
            "Mention", fontName="Helvetica-Oblique", fontSize=7, leading=9, textColor=HexColor("#555555")
        ),
    }


def calculer_document(doc: dict, lignes: list[dict]) -> dict:
    """Calcule les totaux HT, TTC, TVA, remise, bonus pour un document."""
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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def date_fr(iso: str | None) -> str:
    """Convertit ISO DD/MM/AAAA ; vide -> « — ». """
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y")
    except Exception:
        return iso


def _escape(txt: str) -> str:
    """Échappement minimal ReportLab."""
    return (
        txt.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _entete_atelier(atelier: dict, styles: dict) -> list[Paragraph]:
    """Retourne la liste d'éléments d'en-tête atelier (2 colonnes)."""
    nom = atelier.get("nom", "DiagTrott")
    tel = atelier.get("tel", "")
    ville = atelier.get("ville", "")
    siret = atelier.get("siret", "")
    tva = atelier.get("tva", "")
    lignes = [
        Paragraph("<b>%s</b>" % _escape(nom), styles["Cellule"]),
    ]
    contact = " · ".join(x for x in (tel, ville) if x)
    if contact:
        lignes.append(Paragraph(_escape(contact), styles["Petit"]))
    if siret:
        lignes.append(Paragraph("SIRET : %s" % _escape(siret), styles["Petit"]))
    if tva:
        lignes.append(Paragraph("TVA : %s" % _escape(str(tva)), styles["Petit"]))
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
    prenom = client.get("prenom") or ""
    nom = client.get("nom") or ""
    parts = [p for p in (prenom, nom) if p]
    return " ".join(parts).strip() or "—"


def _get_form_cols(cat: str) -> list[str]:
    """Retourne l'ordre des champs configuré pour une catégorie, ou la liste par défaut."""
    key = "form_%s_cols" % cat
    raw = parametre(key, "")
    if raw:
        return [c.strip() for c in raw.split(";") if c.strip()]
    defaults = {
        "Client": ["nom", "prenom", "tel", "email", "adresse", "cp", "ville", "siret", "tva"],
        "Véhicule": ["marque", "modele", "annee", "numero_serie", "kilometrage", "type_engin", "couleur"],
        "Dossier": ["date_reception", "date_prevue", "symptomes", "etat_entree", "code_suivi",
                     "prix_diagnostic", "non_reparable", "accesoires"],
        "Paiement": ["acompte", "reste_a_payer", "mode_reglement", "reference_reglement"],
    }
    return defaults.get(cat, [])


def _bloc_client(client: dict, vehicule: dict | None, styles: dict, cols: list[str] | None = None) -> list[Paragraph]:
    """Retourne les éléments client + véhicule selon l'ordre de colonnes configuré."""
    if cols is None:
        cols = _get_form_cols("Dossier")
    elements: list[Paragraph] = []
    # Champs client
    client_txt = _nom_client(client or {})
    if "nom" in cols or "prenom" in cols:
        prenom = client.get("prenom") or ""
        nom = client.get("nom") or ""
        name = " ".join(x for x in (prenom, nom) if x).strip() or "—"
        elements.append(Paragraph("Client : %s" % _escape(name), styles["Cellule"]))
    if "tel" in cols:
        elements.append(Paragraph("Téléphone : %s" % _escape(client.get("tel") or "—"), styles["Cellule"]))
    if "email" in cols:
        elements.append(Paragraph("E-mail : %s" % _escape(client.get("email") or "—"), styles["Cellule"]))
    if "adresse" in cols or "cp" in cols or "ville" in cols:
        adresse_parts = []
        if "adresse" in cols:
            adresse_parts.append(client.get("adresse") or "")
        if "cp" in cols:
            adresse_parts.append(client.get("cp") or "")
        if "ville" in cols:
            adresse_parts.append(client.get("ville") or "")
        if adresse_parts:
            elements.append(Paragraph("Adresse : %s" % _escape(" / ".join(adresse_parts)), styles["Cellule"]))
    # Champs véhicule
    vmarque = (vehicule or {}).get("marque") or ""
    vmodele = (vehicule or {}).get("modele") or ""
    vserie = (vehicule or {}).get("numero_serie") or ""
    vcouleur = (vehicule or {}).get("couleur") or ""
    vehicule_parts = []
    if "marque" in cols and vmarque:
        vehicule_parts.append("Marque : %s" % _escape(vmarque))
    if "modele" in cols and vmodele:
        vehicule_parts.append("Modèle : %s" % _escape(vmodele))
    if "numero_serie" in cols and vserie:
        vehicule_parts.append("N° série : %s" % _escape(vserie))
    if "couleur" in cols and vcouleur:
        vehicule_parts.append("Couleur : %s" % _escape(vcouleur))
    if "kilometrage" in cols:
        km = (vehicule or {}).get("kilometrage")
        if km:
            vehicule_parts.append("Kilométrage : %s" % _escape(str(km)))
    if "annee" in cols:
        annee = (vehicule or {}).get("annee")
        if annee:
            vehicule_parts.append("Année : %s" % _escape(str(annee)))
    if vehicule_parts:
        elements.append(Paragraph(" | ".join(vehicule_parts), styles["Cellule"]))
    return elements


# ---------------------------------------------------------------------------
# Étiquette à coller sur la trottinette (format 10 × 6 cm)
# ---------------------------------------------------------------------------

def pdf_etiquette(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:
    """Étiquette 100 × 60 mm à coller sur le véhicule."""
    styles = _styles()
    largeur, hauteur = 100 * _mm, 60 * _mm
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=(largeur, hauteur),
        leftMargin=6 * _mm, rightMargin=6 * _mm, topMargin=6 * _mm, bottomMargin=6 * _mm,
        title="Étiquette %s" % ordre.get("numero", ""),
    )
    elements = []
    elements.append(Paragraph("<b>%s</b>" % _escape(atelier.get("nom", "DiagTrott")), styles["Cellule"]))
    contact = " · ".join(x for x in (atelier.get("tel"), atelier.get("ville")) if x)
    if contact:
        elements.append(Paragraph(_escape(contact), styles["Petit"]))
    elements.append(Spacer(1, 3 * _mm))
    elements.append(Paragraph("<b>Dossier %s</b>" % _escape(ordre.get("numero", "")), styles["TitreDoc"]))
    elements.append(Paragraph("Reçu le %s" % date_fr(ordre.get("date_reception")), styles["Petit"]))
    elements.append(Spacer(1, 2 * _mm))
    client_txt = _nom_client(client or {})
    elements.append(Paragraph("Client : <b>%s</b>" % _escape(client_txt), styles["Cellule"]))
    vmarque = (vehicule or {}).get("marque") or ""
    vmodele = (vehicule or {}).get("modele") or ""
    vehicule_txt = " ".join(x for x in (vmarque, vmodele) if x) or "—"
    elements.append(Paragraph("Véhicule : <b>%s</b>" % _escape(vehicule_txt), styles["Cellule"]))
    serie = (vehicule or {}).get("numero_serie")
    if serie:
        elements.append(Paragraph("N° série : %s" % _escape(str(serie)), styles["Petit"]))
    elements.append(Paragraph("Code suivi : <b>%s</b>" % _escape(ordre.get("code_suivi") or "—"), styles["Petit"]))
    elements.append(Spacer(1, 2 * _mm))
    # QR code si on a un code de suivi
    qr = _qr_image(ordre.get("code_suivi") or ordre.get("numero"), 18)
    if qr is not None:
        texte_qr = "<b>Suivi de votre réparation</b><br/>"
        texte_qr += "Scannez ce QR ou saisissez le code <b>%s</b> sur la page de suivi. Vous verrez l'état en temps réel." % _escape(ordre.get("code_suivi") or ordre.get("numero") or "—")
        cellule_texte = Paragraph(texte_qr, styles["Cellule"])
        bloc_qr = Table(
            [[qr, cellule_texte]],
            colWidths=[30 * _mm, 144 * _mm],
        )
        bloc_qr.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        elements.append(bloc_qr)
        elements.append(Spacer(1, 4 * _mm))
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
        _entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("Bon de réception N° %s" % _escape(ordre.get("numero", "")), styles["TitreDoc"]),
        Paragraph(
            "Reçu le %s · Restitution prévue le %s"
            % (date_fr(ordre.get("date_reception")), date_fr(ordre.get("date_prevue"))),
            styles["SousTitre"],
        ),
        _bloc_client(client or {}, vehicule, styles, cols=cols_dossier),
        Spacer(1, 6 * _mm),
        Paragraph("Détails du dépôt", styles["Section"]),
    ]
    accessoires = accessoires or []
    # Tableau dynamique selon les champs sélectionnés dans cols_dossier
    lignes_tableau = []
    if "etat_entree" in cols_dossier:
        etat = ordre.get("etat_entree") or "Non renseigné"
        lignes_tableau.append([Paragraph("<b>État constaté</b>", styles["Cellule"]),
                               Paragraph(_escape(str(etat)), styles["Cellule"])])
    if "symptomes" in cols_dossier:
        sympt = ordre.get("symptomes") or "—"
        lignes_tableau.append([Paragraph("<b>Symptômes déclarés</b>", styles["Cellule"]),
                               Paragraph(_escape(str(sympt).replace("\n", "<br/>")), styles["Cellule"])])
    if "code_suivi" in cols_dossier:
        lignes_tableau.append([Paragraph("<b>Code de suivi</b>", styles["Cellule"]),
                               Paragraph(_escape(ordre.get("code_suivi") or "—"), styles["Cellule"])])
    if "accessoires" in cols_dossier:
        acc = ", ".join(accessoires) if accessoires else "Aucun"
        lignes_tableau.append([Paragraph("<b>Accessoires laissés</b>", styles["Cellule"]),
                               Paragraph(_escape(acc), styles["Cellule"])])
    # Si aucun champ spécifique n'est sélectionné, on affiche les par défaut
    if not lignes_tableau:
        lignes_tableau = [
            [Paragraph("<b>Accessoires laissés</b>", styles["Cellule"]),
             Paragraph(_escape(", ".join(accessoires) or "Aucun"), styles["Cellule"])],
            [Paragraph("<b>État constaté</b>", styles["Cellule"]),
             Paragraph(_escape(ordre.get("etat_entree") or "Non renseigné"), styles["Cellule"])],
            [Paragraph("<b>Symptômes déclarés</b>", styles["Cellule"]),
             Paragraph(_escape(ordre.get("symptomes") or "—").replace("\n", "<br/>"), styles["Cellule"])],
            [Paragraph("<b>Code de suivi</b>", styles["Cellule"]),
             Paragraph(_escape(ordre.get("code_suivi") or "—"), styles["Cellule"])],
        ]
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
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
    )
    cols_dossier = _get_form_cols("Dossier")
    elements = [
        _entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("Bon de prise en charge", styles["TitreDoc"]),
        Spacer(1, 4 * _mm),
        *_bloc_client(client or {}, vehicule, styles, cols=cols_dossier),
        Spacer(1, 6 * _mm),
        Paragraph("Date : %s" % date_fr(ordre.get("date_reception")), styles["Petit"]),
        Paragraph("Dossier N° : %s" % ordre.get("numero", ""), styles["Petit"]),
    ]
    if accessoires:
        elements.append(Paragraph("<b>Accessoires</b>: %s" % _escape(", ".join(accessoires)), styles["Petit"]))
    doc_pdf.build(elements)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Attestation d'irréparabilité (PDF)
# ---------------------------------------------------------------------------

def pdf_attestation(ordre: dict, client: dict, vehicule: dict | None, atelier: dict) -> bytes:
    """Attestation d'irréparabilité remise au client."""
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
    )
    vmarque = (vehicule or {}).get("marque") or ""
    vmodele = (vehicule or {}).get("modele") or ""
    vserie = (vehicule or {}).get("numero_serie") or ""
    marque_str = _escape(vmarque)
    modele_str = _escape(vmodele)
    serie_str = _escape(vserie)
    vehicule_parts = " ".join(x for x in (marque_str, modele_str) if x)
    if serie_str:
        vehicule_parts += " N° série %s" % serie_str
    elements = [
        _entete_atelier(atelier, styles),
        Spacer(1, 10 * _mm),
        Paragraph("ATTESTATION D'IRRÉPARABILITÉ", styles["TitreDoc"]),
        Spacer(1, 6 * _mm),
        Paragraph("Le véhicule %s ne peut pas être réparé." % vehicule_parts, styles["Cellule"]),
        Spacer(1, 6 * _mm),
        Paragraph("Date de réception : %s" % date_fr(ordre.get("date_reception")), styles["Petit"]),
        Spacer(1, 6 * _mm),
        Paragraph("Dossier N° : %s" % ordre.get("numero", ""), styles["Petit"]),
        Spacer(1, 12 * _mm),
        Paragraph("Signature de l'atelier ____________________", styles["Petit"]),
        Paragraph("Signature du client ____________________", styles["Petit"]),
    ]
    doc_pdf.build(elements)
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
    styles = _styles()
    buffer = BytesIO()
    doc_pdf = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm, topMargin=16 * _mm, bottomMargin=24 * _mm,
    )

    cols_dossier = _get_form_cols("Dossier")

    # --- Bloc haut : Atelier (gauche) / Numéro dossier (droite) ---
    entete_list = _entete_atelier(atelier, styles)
    numero_dossier_p = Paragraph("<b>N° dossier : %s</b>" % _escape(ordre.get("numero", "")), styles["TitreDoc"])

    # --- Bloc client ---
    client_txt = _nom_client(client or {})
    bloc_client = Paragraph("Client : %s | Téléphone : %s" % (_escape(client_txt), _escape(client.get("tel") or "—")), styles["Cellule"])

    # --- État du véhicule ---
    vmarque = (vehicule or {}).get("marque") or ""
    vmodele = (vehicule or {}).get("modele") or ""
    vserie = (vehicule or {}).get("numero_serie") or ""
    vvcouleur = (vehicule or {}).get("couleur") or ""
    vehicule_parts = [x for x in (vmarque, vmodele, vvcouleur) if x]
    vehicule_txt = " / ".join(vehicule_parts) or "—"
    etat_vehicule = Paragraph("Véhicule : %s N° série : %s" % (_escape(vehicule_txt), _escape(vserie)), styles["Cellule"])

    # --- Accessoires ---
    accessoires_txt = ", ".join(accessoires) if accessoires else "Aucun"
    acces_ligne = Paragraph("Accessoires laissés : %s" % _escape(accessoires_txt), styles["Cellule"])

    # --- Panne déclarée ---
    symptomes = ordre.get("symptomes") or "—"
    sympt_ligne = Paragraph("Panne déclarée : %s" % _escape(str(symptomes)), styles["Cellule"])

    # --- Prix / Conditions ---
    prix_da = ordre.get("prix_diagnostic")
    if prix_da is not None:
        prix_ligne = "Prix diagnostic : %s € (non remboursé si réparation refusée)" % _escape(str(prix_da))
    else:
        prix_ligne = "Prix diagnostic : — (non remboursé si réparation refusée)"
    prix_parag = Paragraph(prix_ligne, styles["Cellule"])

    conditions = ordre.get("conditions_speciales")
    if conditions:
        conditions_parag = Paragraph("Conditions : %s" % _escape(str(conditions)), styles["Cellule"])
    else:
        conditions_parag = Paragraph("Conditions : —", styles["Cellule"])

    # --- Signature ---
    signature_client = Paragraph("Signature du client ________________________________", styles["Petit"])

    # --- LIGNE DE COUPPE : séparation visuelle ---
    ligne_coupe = Paragraph("_" * 100, styles["Petit"])

    elements = [
        # Ligne du haut : atelier à gauche, numéro à droite
        Table(
            [[Table(entete_list, colWidths=[260 * _mm, None]),
              Table([numero_dossier_p], colWidths=[60 * _mm, None])]],
            colWidths=[320 * _mm, 0],
        ),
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

    doc_pdf.build(elements)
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
    """Pied de page : numéro de page + coordonnées atelier."""
    from reportlab.lib.pagesizes import A4 as _A4

    try:
        canvas = c._pages[c._page - 1] if hasattr(c, '_pages') else None
    except Exception:
        canvas = None
    if canvas is None:
        return
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(HexColor("#888888"))
    largeur, hauteur = _A4
    canvas.drawCentredString(largeur / 2, 12, "DiagTrott • %s" % _escape(atelier.get("nom", "Atelier EDPM")))
    canvas.restoreState()