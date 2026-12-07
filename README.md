# DiagTrott — gestion d'atelier et diagnostic

Application Streamlit + SQLite pour la réparation de trottinettes électriques,
vélos électriques (VAE), gyroroues, hoverboards et EDPM.

## Fonctionnalités

- Clients, véhicules et historique des interventions.
- Ordres de réparation avec pipeline de statuts, prise en charge PDF, photos,
  accessoires et état à l'arrivée.
- Stock de pièces, alertes et réapprovisionnement, avec photos et compatibilités
  par marque/modèle.
- Devis et factures (lignes, TVA, remise, bonus réparation, acompte, paiement,
  conversion devis → facture, PDF).
- Planning et rendez-vous.
- Diagnostic guidé à partir d'une base de pannes locale (~43 fiches) et des
  codes constructeur (~92 codes).
- **Assistant IA OpenCode** : décrivez les symptômes, l'IA analyse (base locale +
  Internet si activé), propose causes, tests, solution, pièces et enregistre
  automatiquement les pannes inconnues dans la base locale.
- Suivi client par code de suivi.
- **Ventes au comptoir** : interface caisse avec barre supérieure, panneaux et
  cartes produits affichant stock et prix, panier compact (quantités −/+ et
  suppression), vente de pièces, accessoires, prestations hors stock et
  d'engins d'occasion (trottinettes, vélos…) avec débit automatique du stock.
  Règlements complets, partiels ou en attente, modes de paiement en tuiles
  (+ modes secondaires), pavé numérique, remise, mise en attente/reprise du
  panier, ticket PDF téléchargeable et annulation avec restitution du stock.
  Dix modèles d'affichage (Superette, Classique, Tactile, 3 zones, Kiosque…)
  et création de modèles personnalisés dans les Paramètres.

## Installation

```bash
cd /home/nao996/Projets/DiagTrott_dev01
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Lancement

```bash
./lancer.sh
```

ou directement :

```bash
.venv/bin/streamlit run app.py
```

L'application s'ouvre sur http://localhost:8501. La base SQLite est créée
automatiquement dans `data/atelier.db` au premier lancement, avec des données
de démonstration et le référentiel de pannes/pièces.

## Assistant IA (OpenCode)

L'assistant utilise le binaire OpenCode installé sur la machine
(`~/.opencode/bin/opencode` par défaut, configurable dans Paramètres). Il
fonctionne en mode `plan` (lecture seule) et ne modifie aucun fichier. Le
modèle par défaut est `opencode/big-pickle` ; modifiable dans les paramètres.
Les pannes inconnues sont ajoutées automatiquement à la base locale avec leur
source et leur date de vérification.
