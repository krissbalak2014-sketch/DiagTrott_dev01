"""Accès SQLite et schéma de la base de l'atelier.

Toutes les pages passent par ces helpers afin de garder une seule
connexion logique et un schéma créé au premier lancement.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CHEMIN_DB = Path(os.environ.get("ATELIER_DB", RACINE / "data" / "atelier.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametres (
    cle    TEXT PRIMARY KEY,
    valeur TEXT
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nom         TEXT NOT NULL,
    prenom      TEXT,
    societe     TEXT,
    email       TEXT,
    telephone   TEXT,
    adresse     TEXT,
    code_postal TEXT,
    ville       TEXT,
    notes       TEXT,
    cree_le     TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vehicules (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id        INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    marque           TEXT NOT NULL,
    modele           TEXT,
    type_engin       TEXT DEFAULT 'Trottinette',
    numero_serie     TEXT,
    immatriculation  TEXT,
    annee            INTEGER,
    couleur          TEXT,
    kilometrage      INTEGER,
    tension_batterie REAL,
    notes            TEXT,
    cree_le          TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ordres (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    numero         TEXT UNIQUE NOT NULL,
    client_id      INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    vehicule_id    INTEGER REFERENCES vehicules(id) ON DELETE SET NULL,
    statut         TEXT DEFAULT 'Reçu',
    priorite       TEXT DEFAULT 'Normale',
    date_reception TEXT,
    date_prevue    TEXT,
    date_cloture   TEXT,
    symptomes      TEXT,
    diagnostic     TEXT,
    travaux        TEXT,
    technicien     TEXT,
    main_oeuvre_ht REAL DEFAULT 0,
    remise         REAL DEFAULT 0,
    accessoires    TEXT,
    etat_entree    TEXT,
    photos         TEXT,
    frais_diagnostic REAL DEFAULT 0,
    non_reparable  INTEGER DEFAULT 0,
    code_suivi     TEXT,
    cree_le        TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS interventions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ordre_id    INTEGER NOT NULL REFERENCES ordres(id) ON DELETE CASCADE,
    date        TEXT,
    description TEXT,
    duree_min   INTEGER DEFAULT 0,
    technicien  TEXT
);

CREATE TABLE IF NOT EXISTS pieces (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    reference     TEXT UNIQUE,
    designation   TEXT NOT NULL,
    categorie     TEXT,
    compatibilite TEXT,
    stock         INTEGER DEFAULT 0,
    stock_min     INTEGER DEFAULT 0,
    prix_achat    REAL DEFAULT 0,
    prix_vente    REAL DEFAULT 0,
    emplacement   TEXT,
    fournisseur   TEXT,
    actif         INTEGER DEFAULT 1,
    image         TEXT,
    equivalences  TEXT,
    url_source    TEXT,
    numero_serie  TEXT,
    photo_url     TEXT
);

CREATE TABLE IF NOT EXISTS compatibilites (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    piece_id  INTEGER NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
    marque    TEXT NOT NULL,
    modele    TEXT NOT NULL,
    annee_min INTEGER,
    annee_max INTEGER,
    type_engin TEXT DEFAULT 'Trottinette',
    note      TEXT,
    UNIQUE(piece_id, marque, modele, annee_min, annee_max)
);

CREATE TABLE IF NOT EXISTS codes_erreur (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    marque      TEXT NOT NULL,
    modele      TEXT,
    code        TEXT NOT NULL,
    libelle     TEXT NOT NULL,
    description TEXT,
    action      TEXT,
    gravite     TEXT,
    source      TEXT,
    UNIQUE(marque, modele, code)
);

CREATE TABLE IF NOT EXISTS mouvements_stock (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    piece_id INTEGER NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
    date     TEXT DEFAULT CURRENT_TIMESTAMP,
    type     TEXT,
    quantite INTEGER,
    motif    TEXT,
    ordre_id INTEGER
);

CREATE TABLE IF NOT EXISTS ordre_pieces (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ordre_id     INTEGER NOT NULL REFERENCES ordres(id) ON DELETE CASCADE,
    piece_id     INTEGER NOT NULL REFERENCES pieces(id),
    quantite     INTEGER DEFAULT 1,
    prix_unitaire REAL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    numero     TEXT UNIQUE NOT NULL,
    type       TEXT NOT NULL,
    ordre_id   INTEGER REFERENCES ordres(id) ON DELETE SET NULL,
    client_id  INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    date       TEXT,
    echeance   TEXT,
    statut     TEXT DEFAULT 'Brouillon',
    tva        REAL DEFAULT 20,
    remise     REAL DEFAULT 0,
    notes      TEXT,
    origine_id INTEGER,
    bonus      REAL DEFAULT 0,
    acompte    REAL DEFAULT 0,
    paye       REAL DEFAULT 0,
    mode_paiement TEXT,
    cree_le    TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS document_lignes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    designation   TEXT NOT NULL,
    quantite      REAL DEFAULT 1,
    prix_unitaire REAL DEFAULT 0,
    tva           REAL DEFAULT 20
);

CREATE TABLE IF NOT EXISTS ventes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    numero        TEXT UNIQUE NOT NULL,
    date          TEXT,
    type          TEXT DEFAULT 'Piece',
    client_id     INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    vehicule_id   INTEGER REFERENCES vehicules(id) ON DELETE SET NULL,
    statut        TEXT DEFAULT 'Payée',
    mode_paiement TEXT,
    total_ttc     REAL DEFAULT 0,
    remise        REAL DEFAULT 0,
    paye          REAL DEFAULT 0,
    notes         TEXT,
    cree_le       TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vente_lignes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    vente_id      INTEGER NOT NULL REFERENCES ventes(id) ON DELETE CASCADE,
    type          TEXT,
    piece_id      INTEGER REFERENCES pieces(id) ON DELETE SET NULL,
    designation  TEXT NOT NULL,
    quantite      REAL DEFAULT 1,
    prix_unitaire REAL DEFAULT 0,
    tva           REAL DEFAULT 20
);
CREATE INDEX IF NOT EXISTS idx_vente_lignes_vente ON vente_lignes(vente_id);

CREATE TABLE IF NOT EXISTS rendez_vous (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id  INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    vehicule_id INTEGER REFERENCES vehicules(id) ON DELETE SET NULL,
    debut      TEXT NOT NULL,
    duree_min  INTEGER DEFAULT 60,
    motif      TEXT,
    statut     TEXT DEFAULT 'Prévu',
    notes      TEXT,
    cree_le    TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pannes (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    marque            TEXT NOT NULL,
    modele            TEXT,
    type_panne        TEXT NOT NULL,
    titre             TEXT NOT NULL,
    symptomes         TEXT,
    codes_erreur      TEXT,
    causes_probables  TEXT,
    procedure_test    TEXT,
    solution          TEXT,
    pieces_conseillees TEXT,
    difficulte        TEXT DEFAULT 'Moyenne',
    duree_estimee     TEXT,
    cout_estime       TEXT,
    tags              TEXT
);

CREATE TABLE IF NOT EXISTS diagnostics (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ordre_id       INTEGER REFERENCES ordres(id) ON DELETE SET NULL,
    vehicule_id    INTEGER REFERENCES vehicules(id) ON DELETE SET NULL,
    panne_id       INTEGER REFERENCES pannes(id) ON DELETE SET NULL,
    marque         TEXT,
    modele         TEXT,
    type_panne     TEXT,
    reponses       TEXT,
    resultat       TEXT,
    origine        TEXT DEFAULT 'local',
    ia_modele      TEXT,
    sources        TEXT,
    confiance      INTEGER,
    nouvelle_panne INTEGER DEFAULT 0,
    duree_ms       INTEGER,
    date           TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ordres_vehicule ON ordres(vehicule_id);
CREATE INDEX IF NOT EXISTS idx_ordres_client ON ordres(client_id);
CREATE INDEX IF NOT EXISTS idx_vehicules_client ON vehicules(client_id);
CREATE INDEX IF NOT EXISTS idx_docs_client ON documents(client_id);
CREATE INDEX IF NOT EXISTS idx_pannes_marque ON pannes(marque);

CREATE TABLE IF NOT EXISTS erreurs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    date       TEXT DEFAULT CURRENT_TIMESTAMP,
    source     TEXT,
    message    TEXT,
    details    TEXT,
    contexte   TEXT
);
"""


def connexion() -> sqlite3.Connection:
    """Ouvre une connexion avec les clés étrangères activées."""
    CHEMIN_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CHEMIN_DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def sauvegarde_sqlite() -> bytes:
    """Copie cohérente de la base, prête à être téléchargée.

    Lire directement ``CHEMIN_DB`` pendant qu'une écriture est en cours peut
    produire un fichier incohérent. L'API ``backup`` de SQLite attend la fin
    des transactions et copie la base dans un état stable.
    """
    import tempfile

    with tempfile.TemporaryDirectory() as dossier:
        cible = Path(dossier) / "atelier.db"
        source = connexion()
        destination = sqlite3.connect(cible)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        return cible.read_bytes()


@contextmanager
def db():
    conn = connexion()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def lignes(sql: str, params: tuple = ()) -> list[dict]:
    with db() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def ligne(sql: str, params: tuple = ()) -> dict | None:
    with db() as conn:
        r = conn.execute(sql, params).fetchone()
        return dict(r) if r else None


def executer(sql: str, params: tuple = ()) -> int:
    """Exécute une écriture (INSERT/UPDATE/DELETE) et retourne le lastrowid.

    Attention : un SELECT doit passer par :func:`lignes` ou :func:`ligne`.
    Utiliser ``executer()`` pour une lecture renverrait un entier (lastrowid)
    au lieu des données attendues ; on lève donc une erreur explicite.
    """
    if sql.lstrip().upper().startswith("SELECT"):
        raise ValueError(
            "executer() ne doit pas être utilisé pour un SELECT : "
            "utilisez lignes() ou ligne()."
        )
    with db() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid or 0


def executer_plusieurs(sql: str, params: list[tuple]) -> None:
    with db() as conn:
        conn.executemany(sql, params)


COLONNES_AJOUTEES = {
    "pieces": {
        "image": "TEXT",
        "equivalences": "TEXT",
        "url_source": "TEXT",
        "numero_serie": "TEXT",
        "photo_url": "TEXT",
    },
    "pannes": {
        "source": "TEXT",
        "verifie_le": "TEXT",
    },
    "ordres": {
        "accessoires": "TEXT",
        "etat_entree": "TEXT",
        "photos": "TEXT",
        "frais_diagnostic": "REAL DEFAULT 0",
        "non_reparable": "INTEGER DEFAULT 0",
        "code_suivi": "TEXT",
    },
    "documents": {
        "bonus": "REAL DEFAULT 0",
        "acompte": "REAL DEFAULT 0",
        "paye": "REAL DEFAULT 0",
        "mode_paiement": "TEXT",
    },
    "diagnostics": {
        "origine": "TEXT DEFAULT 'local'",
        "ia_modele": "TEXT",
        "sources": "TEXT",
        "confiance": "INTEGER",
        "nouvelle_panne": "INTEGER DEFAULT 0",
        "duree_ms": "INTEGER",
    },
}


def _migrer(conn: sqlite3.Connection) -> None:
    """Ajoute les colonnes récentes aux bases créées par une version antérieure."""
    for table, colonnes in COLONNES_AJOUTEES.items():
        existantes = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for nom, type_sql in colonnes.items():
            if nom not in existantes:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {nom} {type_sql}")
    # Nettoyage des doublons de compatibilité (contrainte NULL non dédupliquée).
    # Le regroupement reprend toutes les colonnes de la contrainte UNIQUE :
    # deux compatibilités ne différant que par l'année restent distinctes.
    try:
        conn.execute(
            "DELETE FROM compatibilites WHERE id NOT IN "
            "(SELECT MIN(id) FROM compatibilites "
            " GROUP BY piece_id, marque, modele, annee_min, annee_max)"
        )
    except Exception:
        pass
    _migrer_vente_lignes(conn)


def _migrer_vente_lignes(conn: sqlite3.Connection) -> None:
    """Lève UNIQUE(vente_id, piece_id) sur les bases existantes.

    Un même article peut être vendu sur plusieurs lignes avec des prix ou des
    taux de TVA différents ; l'ancienne contrainte faisait échouer l'encaissement.
    SQLite ne sait pas supprimer une contrainte : on reconstruit la table.
    """
    try:
        a_migrer = False
        for idx in conn.execute("PRAGMA index_list(vente_lignes)").fetchall():
            # (seq, name, unique, origin, partial)
            if len(idx) >= 3 and idx[2]:
                colonnes = [r[2] for r in conn.execute(f"PRAGMA index_info('{idx[1]}')")]
                if colonnes == ["vente_id", "piece_id"]:
                    a_migrer = True
                    break
        if not a_migrer:
            return
        conn.execute("SAVEPOINT migrer_vente_lignes")
        try:
            conn.execute("ALTER TABLE vente_lignes RENAME TO vente_lignes_old")
            conn.execute(
                """CREATE TABLE vente_lignes (
                       id            INTEGER PRIMARY KEY AUTOINCREMENT,
                       vente_id      INTEGER NOT NULL REFERENCES ventes(id) ON DELETE CASCADE,
                       type          TEXT,
                       piece_id      INTEGER REFERENCES pieces(id) ON DELETE SET NULL,
                       designation  TEXT NOT NULL,
                       quantite      REAL DEFAULT 1,
                       prix_unitaire REAL DEFAULT 0,
                       tva           REAL DEFAULT 20
                   )"""
            )
            conn.execute(
                """INSERT INTO vente_lignes
                       (id, vente_id, type, piece_id, designation, quantite, prix_unitaire, tva)
                   SELECT id, vente_id, type, piece_id, designation, quantite, prix_unitaire, tva
                   FROM vente_lignes_old"""
            )
            conn.execute("DROP TABLE vente_lignes_old")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_vente_lignes_vente ON vente_lignes(vente_id)")
            conn.execute("RELEASE SAVEPOINT migrer_vente_lignes")
        except Exception:
            # Revenir à l'état initial plutôt que laisser une table à moitié migrée.
            conn.execute("ROLLBACK TO SAVEPOINT migrer_vente_lignes")
            conn.execute("RELEASE SAVEPOINT migrer_vente_lignes")
    except Exception:
        # La migration ne doit jamais empêcher l'application de démarrer.
        pass


def _codes_suivi_manquants(conn: sqlite3.Connection) -> None:
    """Attribue un code de suivi aux dossiers qui n'en ont pas.

    Appelé après l'insertion du jeu de démonstration : les dossiers créés
    avant l'introduction du code de suivi (ou par le seed) doivent aussi
    pouvoir être suivis par le client.
    """
    try:
        annee = date.today().year
        orphelins = conn.execute(
            "SELECT id FROM ordres WHERE code_suivi IS NULL OR TRIM(code_suivi) = ''"
        ).fetchall()
        for (ordre_id,) in orphelins:
            for _ in range(50):
                code = f"SUIVI-{annee}-{secrets.token_hex(3).upper()}"
                existe = conn.execute(
                    "SELECT 1 FROM ordres WHERE code_suivi = ?", (code,)
                ).fetchone()
                if not existe:
                    conn.execute(
                        "UPDATE ordres SET code_suivi = ? WHERE id = ?", (code, ordre_id)
                    )
                    break
    except Exception:
        pass


def init_db(seed: bool = True) -> None:
    with db() as conn:
        conn.executescript(SCHEMA)
        _migrer(conn)
        if seed:
            from core import seed_data

            seed_data.remplir(conn)
        _codes_suivi_manquants(conn)


# ---------------------------------------------------------------------------
# Numérotation, paramètres, petits utilitaires
# ---------------------------------------------------------------------------

PREFIXES = {"ordres": "OR", "devis": "DEV", "facture": "FAC", "ventes": "VEN"}


def prochain_numero_pour(conn: sqlite3.Connection, table: str, prefixe: str, colonne: str = "numero") -> str:
    """Génère un numéro unique du type VEN-2026-0001 sur une connexion donnée.

    Le maximum est calculé sur la partie numérique du suffixe (et non sur un
    simple tri texte) afin de rester correct au-delà de 9999 documents.
    """
    annee = date.today().year
    motif = f"{prefixe}-{annee}-%"
    resultats = conn.execute(
        f"SELECT {colonne} FROM {table} WHERE {colonne} LIKE ?", (motif,)
    ).fetchall()
    dernier = 0
    for r in resultats:
        valeur = r[0]
        if not valeur:
            continue
        try:
            dernier = max(dernier, int(str(valeur).rsplit("-", 1)[1]))
        except (ValueError, IndexError):
            continue
    return f"{prefixe}-{annee}-{dernier + 1:04d}"


def prochain_numero(table: str, prefixe: str, colonne: str = "numero") -> str:
    """Génère un numéro du type OR-2026-0001, sans trou ni doublon."""
    with db() as conn:
        return prochain_numero_pour(conn, table, prefixe, colonne)


def parametre(cle: str, defaut: str = "") -> str:
    """Lit un paramètre texte ; retourne ``defaut`` s'il est absent."""
    r = ligne("SELECT valeur FROM parametres WHERE cle = ?", (cle,))
    if r and r["valeur"] is not None:
        return str(r["valeur"])
    return "" if defaut is None else str(defaut)


def definir_parametre(cle: str, valeur: str | int | float | None) -> None:
    """Crée ou met à jour un paramètre (``None`` est stocké comme chaîne vide)."""
    texte = "" if valeur is None else str(valeur)
    executer(
        "INSERT INTO parametres (cle, valeur) VALUES (?, ?) "
        "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
        (cle, texte),
    )
