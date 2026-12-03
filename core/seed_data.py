"""Données de départ : base de pannes, catalogue de pièces et jeu de démo.

La base de pannes est volontairement fournie « clé en main » mais doit être
vérifiée/complétée avec les procédures constructeur réelles : elle sert de
guide de diagnostic, pas de documentation officielle.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta

# ---------------------------------------------------------------------------
# Base de connaissances des pannes
# Chaque entrée : marque, modele, type_panne, titre, symptomes, codes_erreur,
# causes [(cause, probabilité, vérification)], procedure [(test, attendu, indice)],
# solution, pièces, difficulté, durée, coût, tags.
# ---------------------------------------------------------------------------

PANNES = [
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Batterie / BMS",
        "titre": "Autonomie effondrée et coupures sous charge",
        "symptomes": "Autonomie divisée par deux ou plus, coupure à l'accélération, "
        "jauge qui chute brutalement puis remonte au repos.",
        "codes_erreur": "Codes BMS 8 à 24 selon firmware (communication / tension cellules).",
        "causes": [
            ("Groupe de cellules déséquilibré ou usé", "Élevée",
             "Mesurer chaque série au multimètre : écart > 0,15 V entre séries = pack à rééquilibrer."),
            ("BMS qui coupe sur seuil bas trop haut", "Moyenne",
             "Contrôler la tension de coupure et l'équilibrage après charge complète."),
            ("Chargeur ou connecteur de charge défaillant", "Faible",
             "Vérifier 42 V en sortie de chargeur et la continuité de la prise DC."),
        ],
        "procedure": [
            ("Recharger complètement puis mesurer la tension du pack", "≈ 42 V (10S)", "Tension < 40 V : charge ou BMS en cause."),
            ("Mesurer les 10 séries de cellules", "Écart < 0,1 V", "Écart important : pack à rééquilibrer ou remplacer."),
            ("Tester la coupure en côte / pleine accélération", "Pas de coupure", "Coupure = cellules ou BMS, pas le contrôleur."),
        ],
        "solution": "Rééquilibrer le pack (charge lente par série) si l'écart est modéré, "
        "sinon remplacer la batterie. Vérifier systématiquement le BMS et le chargeur.",
        "pieces": "Batterie 36 V 7,8 Ah M365, BMS 10S, chargeur 42 V 2 A",
        "difficulte": "Moyenne",
        "duree": "1 à 2 h",
        "cout": "60 à 160 €",
        "tags": "autonomie, coupure, cellule, 36V",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Charge",
        "titre": "La trottinette ne charge plus",
        "symptomes": "Voyant du chargeur vert en permanence, aucun voyant sur la trottinette, "
        "autonomie qui ne remonte pas après branchement.",
        "codes_erreur": "Aucun code affiché le plus souvent.",
        "causes": [
            ("Prise DC encrassée, tordue ou dessoudée", "Élevée",
             "Inspecter la prise, tester la continuité entre la prise et le BMS."),
            ("Chargeur HS (pas de 42 V en sortie)", "Élevée",
             "Mesurer la sortie du chargeur à vide : doit afficher ≈ 42 V."),
            ("BMS en protection (cellule basse ou surtension)", "Moyenne",
             "Mesurer la tension pack : < 30 V = BMS verrouillé, réveil ou remplacement."),
            ("Fusible de charge grillé", "Faible",
             "Contrôler le fusible sur la ligne de charge du BMS."),
        ],
        "procedure": [
            ("Mesurer la sortie du chargeur débranché", "≈ 42 V", "0 V : chargeur à remplacer."),
            ("Mesurer la tension à la prise DC de la trottinette", "Tension pack présente", "0 V : prise ou câblage coupé."),
            ("Tester la continuité prise DC → BMS", "Continuité OK", "Coupure : refaire la connectique."),
        ],
        "solution": "Remplacer le chargeur si sa sortie est nulle, sinon reprendre la prise DC "
        "et réveiller/remplacer le BMS si le pack est en protection.",
        "pieces": "Chargeur 42 V 2 A, prise DC, BMS 10S",
        "difficulte": "Facile",
        "duree": "30 min à 1 h",
        "cout": "20 à 70 €",
        "tags": "charge, chargeur, prise, BMS",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Contrôleur",
        "titre": "Coupure franche à l'accélération, redémarrage après repos",
        "symptomes": "La trottinette s'éteint en accélérant, redémarre après quelques minutes, "
        "odeur de brûlé possible, voyant clignotant.",
        "codes_erreur": "Erreur contrôleur / moteur selon firmware.",
        "causes": [
            ("MOSFET du contrôleur claqué", "Élevée",
             "Contrôler les MOSFET au multimètre (diode), rechercher un point chaud/brûlure."),
            ("Connecteur moteur desserré ou oxydé", "Moyenne",
             "Inspecter les 3 phases et le connecteur hall, resserrer/nettoyer."),
            ("Surchauffe par usage en côte ou pneus sous-gonflés", "Moyenne",
             "Vérifier la pression et le poids supporté, laisser refroidir."),
        ],
        "procedure": [
            ("Tester la résistance des 3 phases moteur", "Valeurs proches et faibles", "Phase ouverte/court-circuit : moteur ou câblage."),
            ("Inspecter le contrôleur (traces, odeur)", "Aucune trace de brûlure", "Brûlure = remplacement du contrôleur."),
            ("Reproduire la coupure à vide sur béquille", "Pas de coupure", "Coupure en charge = alimentation/MOSFET."),
        ],
        "solution": "Remplacer le contrôleur, vérifier le connecteur moteur et la pression des pneus. "
        "Ne jamais remplacer un contrôleur sans avoir écarté un court-circuit moteur.",
        "pieces": "Contrôleur M365, connecteur moteur, pneu 8,5\"",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "45 à 90 €",
        "tags": "coupure, MOSFET, surchauffe",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Capteur Hall",
        "titre": "À-coups moteur et bruit de frottement électrique",
        "symptomes": "Le moteur broute au démarrage, saccades à basse vitesse, "
        "perte de couple, parfois code moteur.",
        "codes_erreur": "Erreur moteur / hall (libellé variable selon firmware).",
        "causes": [
            ("Capteur Hall HS ou câble pincé", "Élevée",
             "Tester les 3 halls : commutation 0/5 V en faisant tourner la roue."),
            ("Connecteur hall oxydé dans le moteur", "Moyenne",
             "Ouvrir le moteur, inspecter la nappe et le connecteur."),
            ("Contrôleur qui ne lit plus les halls", "Faible",
             "Remplacer temporairement le contrôleur pour confirmer."),
        ],
        "procedure": [
            ("Alimenter les halls en 5 V et tourner la roue", "3 signaux qui commutent", "Signal figé = hall ou câblage HS."),
            ("Contrôler la continuité de la nappe hall", "Continuité sur les 5 fils", "Fil coupé : réparation ou moteur à remplacer."),
            ("Essayer avec un contrôleur de test", "Fonctionnement normal", "Toujours en défaut : moteur en cause."),
        ],
        "solution": "Réparer/remplacer la nappe ou les capteurs Hall ; si le moteur est scellé "
        "et que la réparation n'est pas rentable, remplacer la roue motorisée.",
        "pieces": "Capteurs Hall, nappe moteur, roue motorisée 350 W",
        "difficulte": "Difficile",
        "duree": "2 à 3 h",
        "cout": "30 à 130 €",
        "tags": "moteur, hall, saccade",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Écran / tableau de bord",
        "titre": "Dashboard éteint, Bluetooth absent",
        "symptomes": "Aucun affichage, impossible de se connecter à l'application, "
        "la trottinette roule parfois mais sans info.",
        "codes_erreur": "Aucun affichage.",
        "causes": [
            ("Nappe du dashboard coupée (pliage répété)", "Élevée",
             "Contrôler la continuité de la nappe dans la potence."),
            ("Dashboard HS (oxydation, eau)", "Élevée",
             "Alimenter le dashboard hors trottinette, vérifier la consommation."),
            ("Connecteur desserré côté contrôleur", "Moyenne",
             "Ouvrir le compartiment et resserrer la nappe."),
        ],
        "procedure": [
            ("Mesurer 5 V sur le connecteur du dashboard", "≈ 5 V", "Absent : contrôleur ou câble."),
            ("Tester la continuité de la nappe", "Toutes les pistes passent", "Piste coupée : nappe à remplacer."),
            ("Brancher un dashboard de test", "Affichage OK", "Toujours rien : contrôleur."),
        ],
        "solution": "Remplacer la nappe ou le dashboard. Protéger la potence de l'humidité "
        "et vérifier le serrage après intervention.",
        "pieces": "Dashboard M365, nappe de potence",
        "difficulte": "Facile",
        "duree": "30 à 45 min",
        "cout": "25 à 60 €",
        "tags": "écran, bluetooth, nappe",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Frein",
        "titre": "Frein arrière mou, course excessive",
        "symptomes": "Le levier va jusqu'en butée, freinage faible, bruit de frottement.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Câble détendu ou gaine pincée", "Élevée",
             "Contrôler la tension du câble et le passage de gaine."),
            ("Plaquettes usées ou contaminées", "Élevée",
             "Mesurer l'épaisseur des plaquettes, inspecter le disque."),
            ("Disque voilé", "Moyenne",
             "Faire tourner la roue et observer le voile du disque."),
        ],
        "procedure": [
            ("Mesurer l'épaisseur des plaquettes", "> 1 mm", "Usure : remplacer les plaquettes."),
            ("Vérifier le voile du disque", "Voile < 0,3 mm", "Voilé : redresser ou remplacer."),
            ("Tester le freinage à faible vitesse", "Freinage progressif", "Mou : retendre le câble."),
        ],
        "solution": "Remplacer plaquettes et câble si nécessaire, régler la garde et contrôler "
        "le serrage de l'étrier. Essai de freinage obligatoire avant restitution.",
        "pieces": "Plaquettes, câble de frein, disque 120 mm",
        "difficulte": "Facile",
        "duree": "30 à 45 min",
        "cout": "15 à 50 €",
        "tags": "frein, plaquettes, sécurité",
    },
    {
        "marque": "Xiaomi",
        "modele": "M365",
        "type_panne": "Pneu / roue",
        "titre": "Crevaison répétée de la roue arrière",
        "symptomes": "Pneu qui se dégonfle, vibration, crevaisons à répétition.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Chambre à air pincée au montage", "Élevée",
             "Démonter et inspecter la chambre (pincement en deux points)."),
            ("Pneu usé ou corps étranger coincé", "Élevée",
             "Inspecter l'intérieur du pneu à l'aveugle, retirer les éclats."),
            ("Pression trop basse", "Moyenne",
             "Contrôler la pression recommandée (≈ 3,5 bar)."),
        ],
        "procedure": [
            ("Immerger la roue pour localiser la fuite", "Fuite localisée", "Fuite sur jante : fond de jante à revoir."),
            ("Inspecter l'intérieur du pneu", "Aucun corps étranger", "Éclat : retirer et remplacer la chambre."),
            ("Contrôler la pression", "3 à 3,5 bar", "Trop basse : regonfler et surveiller."),
        ],
        "solution": "Remplacer chambre et/ou pneu, vérifier le fond de jante et la pression. "
        "Proposer un pneu renforcé si les crevaisons sont récurrentes.",
        "pieces": "Pneu 8,5\", chambre à air 8,5\", fond de jante",
        "difficulte": "Moyenne",
        "duree": "45 min à 1 h",
        "cout": "20 à 45 €",
        "tags": "pneu, crevaison, roue",
    },
    {
        "marque": "Xiaomi",
        "modele": "Pro 2",
        "type_panne": "Batterie / BMS",
        "titre": "Autonomie en baisse et jauge imprécise",
        "symptomes": "Autonomie réelle très inférieure à l'annoncé, jauge qui saute, "
        "mode éco peu efficace.",
        "codes_erreur": "Codes BMS selon firmware.",
        "causes": [
            ("Vieillissement du pack (cycles élevés)", "Élevée",
             "Mesurer la capacité réelle sur un cycle complet et la résistance interne."),
            ("Déséquilibre entre séries", "Moyenne",
             "Comparer les tensions de chaque série après charge."),
            ("Firmware/estimation de jauge", "Faible",
             "Vérifier la version firmware et recalibrer la jauge (décharge complète)."),
        ],
        "procedure": [
            ("Faire un cycle complet de décharge", "Capacité > 80 % nominale", "< 70 % : pack en fin de vie."),
            ("Mesurer les séries", "Écart < 0,1 V", "Déséquilibre : rééquilibrage."),
            ("Comparer avec une batterie de prêt", "Autonomie normale", "Sinon pack à remplacer."),
        ],
        "solution": "Rééquilibrer si l'écart est faible, sinon remplacer le pack par une batterie "
        "de qualité compatible. Contrôler le chargeur pour ne pas abîmer le neuf.",
        "pieces": "Batterie 36 V Pro 2, chargeur 42 V",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "80 à 180 €",
        "tags": "autonomie, batterie, jauge",
    },
    {
        "marque": "Xiaomi",
        "modele": "Pro 2",
        "type_panne": "Charge",
        "titre": "Charge lente ou intermittente",
        "symptomes": "La charge démarre puis s'arrête, voyant qui clignote, pack tiède.",
        "codes_erreur": "Aucun ou code BMS.",
        "causes": [
            ("Prise DC usée (contact intermittent)", "Élevée",
             "Bouger la prise pendant la charge et observer le voyant."),
            ("Chargeur en fin de vie", "Moyenne",
             "Mesurer la sortie et la stabilité sous charge."),
            ("BMS qui limite le courant", "Moyenne",
             "Contrôler la température et le courant de charge."),
        ],
        "procedure": [
            ("Mesurer la tension de charge en continu", "Stable ≈ 42 V", "Chute : chargeur ou prise."),
            ("Tester avec un autre chargeur", "Charge normale", "Sinon prise/BMS."),
            ("Inspecter la prise DC", "Contacts propres et serrés", "Usure : remplacer la prise."),
        ],
        "solution": "Remplacer la prise DC ou le chargeur. Ne pas laisser charger sur une prise "
        "abîmée (risque d'échauffement).",
        "pieces": "Prise DC, chargeur 42 V 2 A",
        "difficulte": "Facile",
        "duree": "30 min",
        "cout": "20 à 50 €",
        "tags": "charge, prise, chargeur",
    },
    {
        "marque": "Xiaomi",
        "modele": "4 Pro",
        "type_panne": "Contrôleur",
        "titre": "Coupure et erreur après passage en côte",
        "symptomes": "Coupure en montée, redémarrage après refroidissement, "
        "puissance bridée, parfois code moteur.",
        "codes_erreur": "Erreur contrôleur/moteur selon firmware.",
        "causes": [
            ("Surchauffe du contrôleur", "Élevée",
             "Contrôler la température après essai, la ventilation et l'absence d'obstruction."),
            ("Soudure de phase fissurée", "Moyenne",
             "Inspecter les soudures et connecteurs de phase."),
            ("Batterie qui s'écroule en tension", "Moyenne",
             "Mesurer la tension pendant l'effort (chute > 3 V = pack faible)."),
        ],
        "procedure": [
            ("Mesurer la tension pendant l'accélération", "Chute < 3 V", "Chute forte : batterie ou BMS."),
            ("Inspecter les phases et soudures", "Aucune trace", "Soudure fissurée : reprise."),
            ("Essai après refroidissement", "Fonctionne", "Confirme la surchauffe."),
        ],
        "solution": "Reprendre les soudures, améliorer le refroidissement, remplacer le contrôleur "
        "si les MOSFET sont dégradés. Vérifier la batterie avant de conclure.",
        "pieces": "Contrôleur 4 Pro, pâte thermique, connecteurs",
        "difficulte": "Moyenne",
        "duree": "1 à 2 h",
        "cout": "50 à 100 €",
        "tags": "coupure, surchauffe, côte",
    },
    {
        "marque": "Xiaomi",
        "modele": "1S",
        "type_panne": "Direction / potence",
        "titre": "Jeu dans la potence et bruit au pliage",
        "symptomes": "Direction floue, claquement au freinage, potence qui bouge.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Vis de pliage desserrées", "Élevée",
             "Contrôler le couple des vis et l'usure des bagues."),
            ("Bague de potence usée", "Moyenne",
             "Démonter et inspecter les bagues et la goupille."),
            ("Tube de direction voilé", "Faible",
             "Contrôler la rectitude et le roulement de direction."),
        ],
        "procedure": [
            ("Secouer la potence roue bloquée", "Aucun jeu", "Jeu : resserrer/remplacer les bagues."),
            ("Vérifier le couple de serrage", "Selon notice", "Serrage insuffisant ou excessif."),
            ("Contrôler le pliage/dépliage", "Verrouillage franc", "Jeu ou verrou usé."),
        ],
        "solution": "Remplacer les bagues et la visserie si nécessaire, régler le jeu et vérifier "
        "le verrouillage. Contrôle sécurité obligatoire.",
        "pieces": "Kit bagues de potence, visserie inox, goupille",
        "difficulte": "Moyenne",
        "duree": "45 min à 1 h",
        "cout": "20 à 60 €",
        "tags": "direction, potence, jeu",
    },
    # ------------------------------ Ninebot / Segway -----------------------
    {
        "marque": "Ninebot",
        "modele": "Max G30",
        "type_panne": "Batterie / BMS",
        "titre": "Autonomie divisée et coupure en forte accélération",
        "symptomes": "Autonomie nettement réduite, coupure en mode sport, "
        "jauge instable, recharge plus longue.",
        "codes_erreur": "Codes BMS 21/22/23 selon firmware (tension/cellules).",
        "causes": [
            ("Pack 15,3 Ah vieillissant", "Élevée",
             "Mesurer la capacité réelle et la résistance interne."),
            ("Séries déséquilibrées", "Moyenne",
             "Comparer les tensions de séries après charge complète."),
            ("BMS en défaut de mesure", "Faible",
             "Contrôler les tensions rapportées par l'application."),
        ],
        "procedure": [
            ("Cycle complet de décharge", "> 80 % de capacité", "< 70 % : remplacement."),
            ("Mesurer les séries", "Écart < 0,1 V", "Rééquilibrage nécessaire."),
            ("Essai en côte", "Pas de coupure", "Coupure : pack ou BMS."),
        ],
        "solution": "Remplacer le pack par une batterie compatible de qualité ou rééquilibrer "
        "si l'écart est faible. Vérifier le chargeur d'origine.",
        "pieces": "Batterie 36 V 15,3 Ah G30, chargeur 42 V",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "120 à 250 €",
        "tags": "autonomie, batterie, coupure",
    },
    {
        "marque": "Ninebot",
        "modele": "Max G30",
        "type_panne": "Charge",
        "titre": "Ne charge plus après exposition à la pluie",
        "symptomes": "Charge absente ou erratique, voyant chargeur vert, "
        "oxydation visible sur la prise.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Prise de charge oxydée", "Élevée",
             "Inspecter et nettoyer la prise, tester la continuité."),
            ("BMS en protection humidité", "Moyenne",
             "Sécher, contrôler la carte BMS et les soudures."),
            ("Chargeur endommagé", "Moyenne",
             "Mesurer la sortie à vide."),
        ],
        "procedure": [
            ("Inspecter la prise DC", "Pas d'oxydation", "Nettoyer/remplacer la prise."),
            ("Mesurer la sortie chargeur", "≈ 42 V", "0 V : remplacer."),
            ("Contrôler la tension pack", "> 30 V", "Trop bas : réveil BMS."),
        ],
        "solution": "Nettoyer/remplacer la prise, sécher le compartiment et remplacer le BMS "
        "si l'oxydation a atteint la carte. Prévenir le client sur l'usage sous la pluie.",
        "pieces": "Prise de charge G30, chargeur 42 V, BMS",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "30 à 100 €",
        "tags": "charge, humidité, oxydation",
    },
    {
        "marque": "Ninebot",
        "modele": "Max G30",
        "type_panne": "Moteur / roulement",
        "titre": "Bruit de roulement et vibration en roulant",
        "symptomes": "Grondement qui augmente avec la vitesse, jeu latéral de la roue, "
        "vibration dans le guidon.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Roulements moteur usés", "Élevée",
             "Roue levée, faire tourner et écouter ; contrôler le jeu."),
            ("Roulement de direction HS", "Moyenne",
             "Bloquer la roue avant et tester le jeu de direction."),
            ("Pneu déformé ou mal gonflé", "Moyenne",
             "Inspecter le pneu et la pression."),
        ],
        "procedure": [
            ("Faire tourner la roue à la main", "Silence, pas de jeu", "Bruit/jeu : roulements."),
            ("Contrôler la pression", "≈ 3,5 bar", "Corriger."),
            ("Tester le jeu de direction", "Aucun jeu", "Roulements de direction à remplacer."),
        ],
        "solution": "Remplacer les roulements moteur (6002/6003 selon modèle) ou la roue complète "
        "si le stator est abîmé. Contrôler la pression et l'usure du pneu.",
        "pieces": "Roulements 6002/6003, pneu 10\", roue moteur G30",
        "difficulte": "Difficile",
        "duree": "2 à 3 h",
        "cout": "40 à 180 €",
        "tags": "bruit, roulement, vibration",
    },
    {
        "marque": "Ninebot",
        "modele": "F40",
        "type_panne": "Frein électrique",
        "titre": "Frein électrique absent ou brutal",
        "symptomes": "Le frein électrique ne freine pas, ou freine par à-coups, "
        "frein mécanique seul efficace.",
        "codes_erreur": "Code frein selon firmware.",
        "causes": [
            ("Capteur de levier de frein mal réglé", "Élevée",
             "Contrôler la course et le signal du capteur (0/5 V)."),
            ("Câble/connecteur de frein coupé", "Moyenne",
             "Tester la continuité du faisceau."),
            ("Paramétrage firmware (frein régénératif)", "Moyenne",
             "Vérifier les réglages dans l'application."),
        ],
        "procedure": [
            ("Actionner le levier et mesurer le signal", "Commutation franche", "Signal absent : capteur/câble."),
            ("Contrôler la continuité du faisceau", "OK", "Coupure : réparer."),
            ("Vérifier les réglages app", "Frein actif", "Réglage désactivé : réactiver."),
        ],
        "solution": "Régler ou remplacer le capteur de frein, réparer le faisceau, "
        "et contrôler le frein mécanique en complément.",
        "pieces": "Capteur/levier de frein, faisceau",
        "difficulte": "Moyenne",
        "duree": "45 min",
        "cout": "25 à 70 €",
        "tags": "frein, électrique, capteur",
    },
    {
        "marque": "Ninebot",
        "modele": "F40",
        "type_panne": "Connectivité / Bluetooth",
        "titre": "Application impossible à connecter",
        "symptomes": "La trottinette n'apparaît plus dans l'application, "
        "Bluetooth instable, appairage qui échoue.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Module Bluetooth/dashboard HS", "Élevée",
             "Tester avec un autre téléphone, vérifier l'alimentation du module."),
            ("Firmware corrompu après mise à jour", "Moyenne",
             "Tenter une réinstallation via l'application/outil constructeur."),
            ("Antenne ou nappe débranchée", "Moyenne",
             "Ouvrir le dashboard et contrôler les connexions."),
        ],
        "procedure": [
            ("Tester avec un second téléphone", "Connexion OK", "Sinon module en cause."),
            ("Vérifier l'alimentation du dashboard", "≈ 5 V", "Absent : contrôleur/faisceau."),
            ("Contrôler la nappe/antenne", "Branchée", "Débranchée : reconnecter."),
        ],
        "solution": "Rebrancher la nappe, réinstaller le firmware, sinon remplacer le dashboard. "
        "Sauvegarder les réglages client avant remplacement.",
        "pieces": "Dashboard F40, nappe",
        "difficulte": "Moyenne",
        "duree": "45 min à 1 h",
        "cout": "40 à 90 €",
        "tags": "bluetooth, application, dashboard",
    },
    {
        "marque": "Ninebot",
        "modele": "P65",
        "type_panne": "Contrôleur",
        "titre": "Surchauffe et bridage en usage intensif",
        "symptomes": "Perte de puissance après quelques minutes, voyant température, "
        "coupure puis retour après repos.",
        "codes_erreur": "Code surchauffe contrôleur/moteur.",
        "causes": [
            ("Contrôleur sous-dimensionné ou ventilé insuffisamment", "Élevée",
             "Mesurer la température du boîtier après essai."),
            ("Pâte thermique sèche", "Moyenne",
             "Ouvrir et inspecter la liaison contrôleur/dissipateur."),
            ("Batterie qui chute en tension", "Moyenne",
             "Mesurer la tension en charge."),
        ],
        "procedure": [
            ("Essai de 10 min puis mesure de température", "< 60 °C", "Très chaud : refroidissement/contrôleur."),
            ("Mesurer la tension en charge", "Chute < 3 V", "Chute forte : batterie."),
            ("Inspecter la pâte thermique", "Présente et souple", "Sèche : remplacer."),
        ],
        "solution": "Remplacer la pâte thermique, améliorer la ventilation, remplacer le contrôleur "
        "si le bridage persiste. Vérifier la batterie.",
        "pieces": "Contrôleur P65, pâte thermique",
        "difficulte": "Difficile",
        "duree": "1 à 2 h",
        "cout": "60 à 150 €",
        "tags": "surchauffe, bridage, puissance",
    },
    {
        "marque": "Ninebot",
        "modele": "F2 Pro",
        "type_panne": "Pneu / roue",
        "titre": "Crevaison et usure rapide du pneu arrière",
        "symptomes": "Dégonflage, usure centrale, sensation de glisse en virage.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Pression insuffisante", "Élevée",
             "Contrôler et ajuster la pression."),
            ("Pneu usé (kilométrage élevé)", "Élevée",
             "Mesurer la profondeur de sculpture."),
            ("Jante voilée", "Faible",
             "Contrôler le voile et l'étanchéité de la jante."),
        ],
        "procedure": [
            ("Contrôler la pression", "Selon préconisation", "Regonfler."),
            ("Inspecter la bande de roulement", "Sculpture suffisante", "Usure : remplacer."),
            ("Tester l'étanchéité jante/pneu", "Aucune fuite", "Fuite : joint ou jante."),
        ],
        "solution": "Remplacer le pneu et la chambre, contrôler la jante et la pression. "
        "Conseiller un contrôle mensuel de pression.",
        "pieces": "Pneu 10\", chambre à air 10\"",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "25 à 55 €",
        "tags": "pneu, crevaison, usure",
    },
    # ------------------------------ Niu ------------------------------------
    {
        "marque": "Niu",
        "modele": "KQi3 Pro",
        "type_panne": "Batterie / BMS",
        "titre": "Autonomie faible et erreur batterie",
        "symptomes": "Autonomie réduite, message batterie dans l'app, "
        "charge qui s'arrête avant 100 %.",
        "codes_erreur": "Codes batterie via application Niu.",
        "causes": [
            ("Cellules déséquilibrées", "Élevée",
             "Lire les tensions de séries via l'app ou le BMS."),
            ("BMS en défaut", "Moyenne",
             "Comparer les valeurs app et mesure réelle."),
            ("Chargeur défaillant", "Moyenne",
             "Mesurer la sortie du chargeur."),
        ],
        "procedure": [
            ("Lire les tensions cellules dans l'app", "Écart < 0,1 V", "Écart : rééquilibrage."),
            ("Mesurer la sortie du chargeur", "Tension nominale", "Absente : remplacer."),
            ("Essai avec batterie de prêt", "Autonomie normale", "Sinon pack."),
        ],
        "solution": "Rééquilibrer ou remplacer le pack ; le BMS Niu est souvent solidaire du pack. "
        "Utiliser un chargeur d'origine.",
        "pieces": "Batterie KQi3, chargeur Niu",
        "difficulte": "Difficile",
        "duree": "1 à 2 h",
        "cout": "150 à 300 €",
        "tags": "batterie, autonomie, BMS",
    },
    {
        "marque": "Niu",
        "modele": "KQi3 Pro",
        "type_panne": "Écran / tableau de bord",
        "titre": "Écran figé ou connexion app perdue",
        "symptomes": "Affichage figé, redémarrages, application qui ne synchronise plus.",
        "codes_erreur": "Aucun ou code communication.",
        "causes": [
            ("Dashboard/écran défaillant", "Élevée",
             "Tester l'alimentation et le redémarrage."),
            ("Nappe ou connecteur oxydé", "Moyenne",
             "Inspecter et nettoyer les connecteurs."),
            ("Firmware à réinstaller", "Moyenne",
             "Tenter une mise à jour via l'application."),
        ],
        "procedure": [
            ("Redémarrer et observer l'écran", "Démarrage normal", "Figé : dashboard."),
            ("Contrôler la nappe", "Propre et branchée", "Oxydée : remplacer."),
            ("Tester la connexion app", "Synchronisation OK", "Sinon module BLE."),
        ],
        "solution": "Nettoyer/rebrancher la nappe, réinstaller le firmware, remplacer le dashboard "
        "si l'écran reste figé.",
        "pieces": "Dashboard KQi3, nappe",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "50 à 120 €",
        "tags": "écran, bluetooth, firmware",
    },
    {
        "marque": "Niu",
        "modele": "KQi2",
        "type_panne": "Frein",
        "titre": "Frein à tambour inefficace",
        "symptomes": "Freinage faible, levier dur, bruit de frottement.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Câble de frein détendu", "Élevée",
             "Contrôler la tension et la garde au levier."),
            ("Garnitures usées", "Moyenne",
             "Démonter le tambour et inspecter les garnitures."),
            ("Tambour encrassé/rouillé", "Moyenne",
             "Nettoyer et vérifier la portée des garnitures."),
        ],
        "procedure": [
            ("Mesurer la course du levier", "Garde correcte", "Trop de course : retendre."),
            ("Démonter et inspecter le tambour", "Garnitures > 1 mm", "Usure : remplacer."),
            ("Essai de freinage", "Freinage franc", "Sinon réglage/nettoyage."),
        ],
        "solution": "Régler le câble, nettoyer le tambour, remplacer les garnitures si usées. "
        "Essai obligatoire avant restitution.",
        "pieces": "Câble de frein, garnitures tambour",
        "difficulte": "Moyenne",
        "duree": "45 min",
        "cout": "20 à 60 €",
        "tags": "frein, tambour, câble",
    },
    # ------------------------------ Dualtron --------------------------------
    {
        "marque": "Dualtron",
        "modele": "Spider",
        "type_panne": "Contrôleur",
        "titre": "Coupure en forte accélération (double moteur)",
        "symptomes": "Coupure immédiate en mode rapide, un moteur qui ne pousse plus, "
        "odeur de brûlé possible.",
        "codes_erreur": "Erreur contrôleur selon version.",
        "causes": [
            ("MOSFET d'un contrôleur claqué", "Élevée",
             "Tester chaque contrôleur séparément, comparer les phases."),
            ("Batterie qui ne fournit pas le courant", "Moyenne",
             "Mesurer la chute de tension en charge."),
            ("Connectique de phase desserrée", "Moyenne",
             "Contrôler les cosses et le serrage."),
        ],
        "procedure": [
            ("Tester chaque moteur séparément", "Les deux fonctionnent", "Un seul : contrôleur associé."),
            ("Mesurer la tension en charge", "Chute < 4 V", "Forte chute : batterie."),
            ("Inspecter les cosses de phase", "Serrage et aspect OK", "Oxydation : reprendre."),
        ],
        "solution": "Remplacer le contrôleur défaillant, contrôler la batterie et la connectique. "
        "Ne pas upgrader la puissance sans vérifier le pack.",
        "pieces": "Contrôleur Dualtron, cosses, batterie",
        "difficulte": "Difficile",
        "duree": "2 à 3 h",
        "cout": "100 à 350 €",
        "tags": "coupure, double moteur, MOSFET",
    },
    {
        "marque": "Dualtron",
        "modele": "Thunder",
        "type_panne": "Batterie / BMS",
        "titre": "Pack 60 V : coupure et tension instable",
        "symptomes": "Coupure à haute vitesse, jauge instable, recharge incomplète.",
        "codes_erreur": "Code BMS selon version.",
        "causes": [
            ("Séries déséquilibrées (pack haute tension)", "Élevée",
             "Mesurer chaque série, écart > 0,2 V = rééquilibrage."),
            ("BMS de protection qui déclenche", "Moyenne",
             "Contrôler les seuils et le courant de coupure."),
            ("Cellules en fin de vie", "Moyenne",
             "Tester la capacité et la résistance interne."),
        ],
        "procedure": [
            ("Mesurer les séries après charge", "Écart < 0,15 V", "Déséquilibre : rééquilibrage."),
            ("Essai en charge contrôlée", "Pas de coupure", "Coupure : BMS/cellules."),
            ("Contrôler le courant max du BMS", "Adapté au contrôleur", "Sous-dimensionné : remplacer."),
        ],
        "solution": "Rééquilibrer ou remplacer le pack, vérifier la compatibilité BMS/contrôleur. "
        "Intervention haute tension : précautions obligatoires.",
        "pieces": "Pack 60 V, BMS 60 V",
        "difficulte": "Difficile",
        "duree": "3 à 4 h",
        "cout": "300 à 700 €",
        "tags": "60V, batterie, haute tension",
    },
    # ------------------------------ Kaabo -----------------------------------
    {
        "marque": "Kaabo",
        "modele": "Mantis 10",
        "type_panne": "Suspension",
        "titre": "Jeu et bruit dans la suspension avant",
        "symptomes": "Claquement sur les bosses, jeu dans le bras, tenue de route dégradée.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Silentblocs usés", "Élevée",
             "Contrôler le jeu des silentblocs et axes."),
            ("Amortisseurs sans huile/fuite", "Moyenne",
             "Inspecter les fuites et la course."),
            ("Visserie desserrée", "Moyenne",
             "Vérifier le couple de serrage."),
        ],
        "procedure": [
            ("Secouer le bras de suspension", "Aucun jeu", "Jeu : silentblocs/axes."),
            ("Inspecter les amortisseurs", "Pas de fuite", "Fuite : remplacement."),
            ("Contrôler la visserie", "Couples respectés", "Resserrer au couple."),
        ],
        "solution": "Remplacer les silentblocs/axes, réviser ou remplacer les amortisseurs, "
        "resserrer au couple. Contrôle de sécurité après essai.",
        "pieces": "Silentblocs, axes, amortisseurs",
        "difficulte": "Moyenne",
        "duree": "1 à 2 h",
        "cout": "30 à 120 €",
        "tags": "suspension, jeu, bruit",
    },
    {
        "marque": "Kaabo",
        "modele": "Wolf Warrior",
        "type_panne": "Frein",
        "titre": "Frein hydraulique mou / purge nécessaire",
        "symptomes": "Levier spongieux, freinage qui diminue, liquide qui noircit.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Air dans le circuit", "Élevée",
             "Purge et contrôle des bulles."),
            ("Plaquettes usées", "Moyenne",
             "Mesurer l'épaisseur."),
            ("Fuite au niveau de l'étrier/levier", "Moyenne",
             "Inspecter les joints et les raccords."),
        ],
        "procedure": [
            ("Purge du circuit", "Levier ferme", "Spongieux : purge à refaire."),
            ("Contrôler l'épaisseur des plaquettes", "> 1 mm", "Usure : remplacer."),
            ("Inspecter les fuites", "Aucune trace", "Fuite : joints à remplacer."),
        ],
        "solution": "Purger avec le liquide préconisé, remplacer les plaquettes et les joints "
        "si fuite. Ne jamais mélanger DOT et huile minérale.",
        "pieces": "Kit purge, plaquettes, huile minérale",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "30 à 80 €",
        "tags": "frein hydraulique, purge, sécurité",
    },
    # ------------------------------ Oxelo / Decathlon ----------------------
    {
        "marque": "Oxelo",
        "modele": "Town 9 EF",
        "type_panne": "Charge",
        "titre": "Charge impossible, voyant clignotant",
        "symptomes": "Charge qui ne démarre pas, voyant clignotant, "
        "trottinette qui s'éteint après quelques minutes.",
        "codes_erreur": "Voyant clignotant selon notice.",
        "causes": [
            ("Chargeur HS", "Élevée",
             "Mesurer la sortie à vide."),
            ("Prise de charge endommagée", "Moyenne",
             "Inspecter et tester la continuité."),
            ("Batterie en protection", "Moyenne",
             "Mesurer la tension pack."),
        ],
        "procedure": [
            ("Mesurer la sortie du chargeur", "Tension nominale", "0 V : remplacer."),
            ("Contrôler la prise", "Contacts OK", "Abîmée : remplacer."),
            ("Mesurer la tension pack", "> seuil mini", "Trop bas : réveil/remplacement."),
        ],
        "solution": "Remplacer le chargeur ou la prise, réveiller le pack si possible, "
        "sinon remplacer la batterie.",
        "pieces": "Chargeur Oxelo, prise de charge, batterie",
        "difficulte": "Facile",
        "duree": "30 min à 1 h",
        "cout": "25 à 150 €",
        "tags": "charge, chargeur, batterie",
    },
    {
        "marque": "Oxelo",
        "modele": "Town 9 EF",
        "type_panne": "Frein",
        "titre": "Frein arrière qui frotte en permanence",
        "symptomes": "Roue qui ralentit, bruit continu, usure rapide des plaquettes.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Étrier mal centré", "Élevée",
             "Desserrer, recentrer et resserrer l'étrier."),
            ("Plaquettes usées", "Moyenne",
             "Mesurer l'épaisseur."),
            ("Câble trop tendu", "Moyenne",
             "Vérifier la garde au levier."),
        ],
        "procedure": [
            ("Roue levée, vérifier la rotation libre", "Rotation libre", "Frottement : étrier/câble."),
            ("Contrôler le centrage de l'étrier", "Disque centré", "Recentrer."),
            ("Vérifier la garde du levier", "Garde correcte", "Détendre le câble."),
        ],
        "solution": "Recentrer l'étrier, régler la garde, remplacer les plaquettes si usées.",
        "pieces": "Plaquettes, câble de frein",
        "difficulte": "Facile",
        "duree": "30 min",
        "cout": "15 à 40 €",
        "tags": "frein, frottement, réglage",
    },
    # ------------------------------ Génériques ------------------------------
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Batterie / BMS",
        "titre": "Batterie gonflée ou qui chauffe anormalement",
        "symptomes": "Pack gonflé, odeur sucrée, chauffe au repos ou en charge, "
        "autonomie qui s'effondre.",
        "codes_erreur": "Variable.",
        "causes": [
            ("Cellules lithium dégradées (emballement possible)", "Élevée",
             "Contrôler visuellement et mesurer les séries ; ne pas recharger."),
            ("BMS défaillant", "Moyenne",
             "Vérifier les seuils de coupure."),
            ("Chargeur inadapté", "Moyenne",
             "Contrôler tension et courant du chargeur."),
        ],
        "procedure": [
            ("Inspecter le pack (gonflement, odeur)", "Aucun gonflement", "Gonflement : mise en sécurité immédiate."),
            ("Mesurer les séries", "Écart faible", "Écart fort : pack HS."),
            ("Vérifier le chargeur", "Tension/courant conformes", "Inadapté : remplacer."),
        ],
        "solution": "Mettre le pack en sécurité (zone ventilée, hors charge), remplacer la batterie "
        "et le chargeur si inadapté. Ne jamais tenter de réparer un pack gonflé.",
        "pieces": "Batterie compatible, chargeur d'origine",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "80 à 300 €",
        "tags": "sécurité, gonflement, batterie",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Coupure / connectique",
        "titre": "Coupures aléatoires en roulant",
        "symptomes": "Extinction aléatoire, redémarrage après secousse, "
        "coupure sur bosses ou à l'accélération.",
        "codes_erreur": "Variable ou aucun.",
        "causes": [
            ("Connecteur desserré/oxydé", "Élevée",
             "Inspecter tous les connecteurs et tirer doucement sur les cosses."),
            ("Câble pincé dans la potence", "Moyenne",
             "Contrôler le passage de câbles au pliage."),
            ("BMS/contrôleur sensible aux vibrations", "Moyenne",
             "Reproduire en secouant le véhicule, vérifier les soudures."),
        ],
        "procedure": [
            ("Secouer le véhicule contact allumé", "Pas de coupure", "Coupure : connectique."),
            ("Inspecter les connecteurs", "Propres et serrés", "Oxydation : nettoyer/remplacer."),
            ("Vérifier les soudures du contrôleur", "Aucune fissure", "Refaire les soudures."),
        ],
        "solution": "Nettoyer et resserrer les connecteurs, remplacer les cosses oxydées, "
        "reprendre les soudures. Essai sur route bosselée avant restitution.",
        "pieces": "Connecteurs, cosses, gaine thermorétractable",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "20 à 70 €",
        "tags": "coupure, connectique, vibration",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Pneu / roue",
        "titre": "Crevaison : procédure standard",
        "symptomes": "Pneu dégonflé, fuite lente, vibration.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Corps étranger dans le pneu", "Élevée",
             "Inspecter la bande de roulement."),
            ("Chambre pincée ou valve HS", "Moyenne",
             "Tester la valve et le montage."),
            ("Jante abîmée", "Faible",
             "Contrôler l'étanchéité de la jante."),
        ],
        "procedure": [
            ("Localiser la fuite (eau savonneuse)", "Fuite localisée", "Aucune fuite : regonfler et surveiller."),
            ("Inspecter l'intérieur du pneu", "Aucun corps étranger", "Retirer et remplacer la chambre."),
            ("Contrôler la jante", "Bord sain", "Jante voilée : remplacer."),
        ],
        "solution": "Remplacer la chambre (ou passer en tubeless avec préventif), vérifier le pneu "
        "et la jante, gonfler à la pression préconisée.",
        "pieces": "Chambre à air, pneu, préventif",
        "difficulte": "Facile",
        "duree": "30 à 60 min",
        "cout": "15 à 50 €",
        "tags": "pneu, crevaison, entretien",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Direction / potence",
        "titre": "Jeu de direction et guidon qui bouge",
        "symptomes": "Jeu en tournant le guidon, claquement au freinage, "
        "instabilité à vitesse élevée.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Roulements de direction desserrés/usés", "Élevée",
             "Régler le jeu puis contrôler l'usure."),
            ("Potence desserrée", "Moyenne",
             "Vérifier le couple de serrage."),
            ("Colonne voilée", "Faible",
             "Contrôler la rectitude."),
        ],
        "procedure": [
            ("Roue bloquée, secouer le guidon", "Aucun jeu", "Jeu : roulements."),
            ("Contrôler le serrage de potence", "Couple respecté", "Resserrer."),
            ("Tester la rotation", "Douce et sans point dur", "Point dur : roulements HS."),
        ],
        "solution": "Régler le jeu de direction, remplacer les roulements si usés, "
        "contrôler le serrage. Contrôle sécurité obligatoire.",
        "pieces": "Roulements de direction, visserie",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "25 à 80 €",
        "tags": "direction, jeu, sécurité",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Éclairage",
        "titre": "Feu arrière / stop ne fonctionne plus",
        "symptomes": "Feu arrière éteint, stop inactif, clignotant absent.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("LED ou carte de feu HS", "Élevée",
             "Alimenter le feu directement en 5 V/12 V selon modèle."),
            ("Faisceau coupé", "Moyenne",
             "Tester la continuité jusqu'au contrôleur."),
            ("Contacteur de frein", "Moyenne",
             "Vérifier la commutation au levier."),
        ],
        "procedure": [
            ("Alimenter le feu hors véhicule", "S'allume", "Sinon feu HS."),
            ("Contrôler la continuité du faisceau", "OK", "Coupure : réparer."),
            ("Tester le contacteur de frein", "Commutation OK", "Sinon remplacer."),
        ],
        "solution": "Remplacer le feu ou réparer le faisceau, contrôler le contacteur de frein. "
        "L'éclairage est obligatoire de nuit : ne pas restituer sans.",
        "pieces": "Feu arrière LED, faisceau, contacteur",
        "difficulte": "Facile",
        "duree": "30 à 45 min",
        "cout": "15 à 50 €",
        "tags": "éclairage, stop, sécurité",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Béquille / structure",
        "titre": "Béquille cassée ou véhicule instable",
        "symptomes": "Béquille qui ne tient plus, ressort absent, véhicule qui bascule.",
        "codes_erreur": "Aucun.",
        "causes": [
            ("Béquille tordue/cassée", "Élevée",
             "Inspecter la fixation et l'axe."),
            ("Ressort manquant", "Moyenne",
             "Contrôler la présence et la tension du ressort."),
            ("Fixation desserrée", "Moyenne",
             "Vérifier les vis et inserts."),
        ],
        "procedure": [
            ("Déployer la béquille", "Stable", "Instable : béquille/fixation."),
            ("Inspecter l'axe et le ressort", "Présents et fonctionnels", "Remplacer."),
            ("Contrôler les inserts", "Pas de fissure", "Fissure : réparation structurelle."),
        ],
        "solution": "Remplacer la béquille et le ressort, reprendre la fixation. "
        "Ne pas restituer un véhicule qui ne tient pas debout.",
        "pieces": "Béquille universelle, ressort, visserie",
        "difficulte": "Facile",
        "duree": "20 à 40 min",
        "cout": "10 à 35 €",
        "tags": "béquille, structure, sécurité",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Accélérateur",
        "titre": "Poignée d'accélérateur qui ne revient pas",
        "symptomes": "Poignée dure, retour lent, vitesse qui ne redescend pas, "
        "risque de départ involontaire.",
        "codes_erreur": "Parfois erreur accélérateur.",
        "causes": [
            ("Poignée sale ou grip collé", "Élevée",
             "Nettoyer et vérifier le retour à vide."),
            ("Ressort de rappel HS", "Moyenne",
             "Démonter et contrôler le ressort."),
            ("Capteur Hall usé", "Moyenne",
             "Contrôler le signal 0,8–4,2 V selon modèle."),
        ],
        "procedure": [
            ("Relâcher la poignée", "Retour franc à zéro", "Lent : nettoyage/ressort."),
            ("Mesurer le signal au repos", "Tension mini stable", "Dérive : capteur à remplacer."),
            ("Tester le retour avec le contact", "Vitesse zéro", "Sinon ne pas restituer."),
        ],
        "solution": "Nettoyer/régler la poignée, remplacer le ressort ou la poignée complète. "
        "Sécurité prioritaire : contrôle du retour avant restitution.",
        "pieces": "Poignée accélérateur Hall, ressort",
        "difficulte": "Moyenne",
        "duree": "45 min",
        "cout": "20 à 60 €",
        "tags": "accélérateur, sécurité, poignée",
    },
    {
        "marque": "Toutes marques",
        "modele": "Tous modèles",
        "type_panne": "Contrôleur",
        "titre": "Contrôleur qui chauffe et se met en sécurité",
        "symptomes": "Perte de puissance après quelques minutes, "
        "redémarrage après refroidissement, boîtier très chaud.",
        "codes_erreur": "Code surchauffe selon modèle.",
        "causes": [
            ("Refroidissement insuffisant", "Élevée",
             "Contrôler la ventilation et la propreté du boîtier."),
            ("Pâte thermique sèche", "Moyenne",
             "Ouvrir et renouveler la pâte."),
            ("Contrôleur sous-dimensionné / firmware modifié", "Moyenne",
             "Comparer la puissance configurée à la puissance nominale."),
        ],
        "procedure": [
            ("Essai puis mesure de température", "< 60 °C", "Très chaud : refroidissement."),
            ("Inspecter la pâte thermique", "Souple", "Sèche : remplacer."),
            ("Vérifier la configuration firmware", "Conforme au matériel", "Surpuissance : reconfigurer."),
        ],
        "solution": "Renouveler la pâte thermique, améliorer la ventilation, reconfigurer ou "
        "remplacer le contrôleur si le bridage persiste.",
        "pieces": "Pâte thermique, contrôleur compatible",
        "difficulte": "Moyenne",
        "duree": "1 h",
        "cout": "25 à 120 €",
        "tags": "surchauffe, bridage, contrôleur",
    },
    # ------------------------------------------------------------------
    # Vélos électriques (VAE) — Bosch, Shimano, Bafang et génériques
    # ------------------------------------------------------------------
    {
        "marque": "Bosch",
        "modele": "Active / Performance Line",
        "type_panne": "Moteur / roulement",
        "titre": "Assistance qui coupe et code moteur Bosch",
        "symptomes": "L'assistance s'arrête brutalement, voyant moteur allumé, code affiché "
        "sur l'écran Intuvia/Kiox, redémarrage parfois possible après extinction.",
        "codes_erreur": "Codes Bosch 500, 503, 504, 510, 530 selon génération.",
        "causes": [
            ("Capteur de vitesse ou aimant de rayon absent/décalé", "Élevée",
             "Contrôler l'aimant sur le rayon arrière et l'entrefer du capteur."),
            ("Faisceau moteur oxydé ou pincé", "Moyenne",
             "Inspecter les connecteurs, en particulier la prise moteur et le passage de câble."),
            ("Batterie ou BMS qui coupe sous charge", "Moyenne",
             "Lire les codes via Bosch DiagnosticTool, tester la tension et le nombre de cycles."),
            ("Moteur pédalier usé (roulements, capteur de couple)", "Faible",
             "Contrôler le jeu axial, le bruit et les valeurs du capteur de couple."),
        ],
        "procedure": [
            ("Lire les codes avec l'outil constructeur", "Code identifié", "Noter le code avant effacement."),
            ("Contrôler l'aimant et le capteur de vitesse", "Signal présent, entrefer conforme", "Absent : remplacer l'aimant ou le capteur."),
            ("Débrancher et inspecter la prise moteur", "Broches propres, pas d'oxydation", "Oxydation : nettoyer, sécher, protéger."),
            ("Tester la batterie sous charge", "Tension stable, pas de coupure", "Coupure : pack ou BMS."),
        ],
        "solution": "Commencer par le capteur de vitesse et le faisceau, causes les plus fréquentes. "
        "Si le code persiste, réaliser un diagnostic constructeur et remplacer le composant "
        "incriminé (capteur, faisceau, batterie ou moteur).",
        "pieces": "Capteur de vitesse Bosch, aimant de rayon, faisceau moteur, batterie compatible",
        "difficulte": "Moyenne",
        "duree": "1 à 2 h",
        "cout": "30 à 450 € selon la pièce",
        "tags": "VAE, Bosch, assistance, code moteur, capteur vitesse",
    },
    {
        "marque": "Shimano",
        "modele": "Steps E5000 / E6000 / E8000",
        "type_panne": "Contrôleur",
        "titre": "Erreur Steps E010 / E020 : communication ou drive unit",
        "symptomes": "Écran Steps qui affiche E010 ou E020, assistance absente, "
        "bouton d'alimentation qui clignote.",
        "codes_erreur": "E010 (communication), E020 (drive unit), E023 (capteur de vitesse).",
        "causes": [
            ("Connecteur de batterie ou de drive unit mal enfoncé", "Élevée",
             "Débrancher, inspecter, reconnecter fermement."),
            ("Câble de vitesse pincé ou capteur décalé", "Moyenne",
             "Contrôler le capteur de vitesse et l'aimant de rayon."),
            ("Drive unit en défaut interne", "Moyenne",
             "Lire les codes avec l'outil Shimano ETUBE."),
            ("Batterie qui coupe", "Faible",
             "Tester la tension et les cycles."),
        ],
        "procedure": [
            ("Lire les codes avec ETUBE", "Code et composant identifiés", "Noter avant reset."),
            ("Contrôler les connecteurs batterie/drive unit", "Broches propres et encliquetées", "Oxydation : nettoyer."),
            ("Contrôler le capteur de vitesse", "Signal régulier", "Décalé : repositionner."),
            ("Tester avec une batterie connue bonne", "Assistance fonctionne", "Sinon drive unit."),
        ],
        "solution": "Réinitialiser le système, contrôler les connecteurs et le capteur de vitesse. "
        "Si le défaut persiste, remplacer le drive unit ou la batterie selon le code.",
        "pieces": "Capteur de vitesse Shimano, câble de vitesse, drive unit, batterie",
        "difficulte": "Moyenne",
        "duree": "1 h à 2 h",
        "cout": "25 à 600 €",
        "tags": "VAE, Shimano, Steps, E010, E020, drive unit",
    },
    {
        "marque": "Bafang",
        "modele": "BBS01 / BBS02 / BBSHD",
        "type_panne": "Capteur Hall",
        "titre": "Assistance irrégulière ou bruit de motoréducteur Bafang",
        "symptomes": "À-coups, bruit de cliquetis ou de frottement, assistance qui disparaît "
        "par intermittence, parfois code 07/08/09.",
        "codes_erreur": "Codes Bafang 07 (hall), 08 (phase), 09 (phase), 21/24/25 (hall moteur).",
        "causes": [
            ("Capteurs Hall ou connecteur moteur défaillant", "Élevée",
             "Contrôler les 3 signaux Hall et le connecteur 5 fils."),
            ("Engrenages nylon usés", "Moyenne",
             "Ouvrir le motoréducteur et inspecter les pignons."),
            ("Contrôleur interne qui chauffe", "Moyenne",
             "Contrôler la pâte thermique et la ventilation."),
            ("Phase moteur dessoudée ou court-circuit", "Faible",
             "Mesurer les phases et l'isolement."),
        ],
        "procedure": [
            ("Lire le code sur l'écran", "Code identifié", "07/08/09 : moteur/contrôleur."),
            ("Contrôler les signaux Hall", "Commutation 0/5 V", "Signal fixe : capteur ou fil."),
            ("Inspecter les engrenages", "Dents intactes, graisse présente", "Usure : kit pignons."),
            ("Tester le contrôleur", "Pas de surchauffe anormale", "Surchauffe : pâte/contrôleur."),
        ],
        "solution": "Remplacer le capteur Hall ou le faisceau, regraisser/remplacer les pignons, "
        "ou remplacer le contrôleur interne selon le diagnostic.",
        "pieces": "Kit capteurs Hall Bafang, pignons nylon, contrôleur BBS, pâte thermique",
        "difficulte": "Difficile",
        "duree": "2 à 4 h",
        "cout": "30 à 250 €",
        "tags": "VAE, Bafang, BBS, hall, engrenages, contrôleur",
    },
    {
        "marque": "Toutes marques",
        "modele": "VAE",
        "type_panne": "Batterie / BMS",
        "titre": "Batterie de VAE qui ne charge plus ou autonomie effondrée",
        "symptomes": "Chargeur qui reste vert, autonomie très faible, coupure en côte, "
        "jauge qui chute brutalement, batterie qui ne s'allume plus.",
        "codes_erreur": "Codes BMS ou batterie selon modèle (Bosch, Shimano, Bafang).",
        "causes": [
            ("Chargeur défaillant ou tension de sortie incorrecte", "Élevée",
             "Mesurer la tension de sortie du chargeur et comparer à la plaque."),
            ("Cellules déséquilibrées ou usées", "Élevée",
             "Mesurer les groupes de cellules et l'écart après charge."),
            ("BMS en protection (surchauffe, court-circuit, décharge profonde)", "Moyenne",
             "Contrôler les codes BMS et les tensions."),
            ("Prise de charge ou faisceau oxydé", "Moyenne",
             "Inspecter la prise, la continuité et l'oxydation."),
        ],
        "procedure": [
            ("Mesurer la tension du chargeur", "Tension conforme à la plaque", "0 V ou dérive : chargeur HS."),
            ("Mesurer la tension pack", "Tension nominale ±10 %", "Très basse : réveil ou remplacement."),
            ("Contrôler les groupes de cellules", "Écart < 0,1 V", "Écart important : rééquilibrage/remplacement."),
            ("Tester la charge complète", "Charge jusqu'au seuil BMS", "Coupure : BMS ou cellule."),
        ],
        "solution": "Remplacer le chargeur si nécessaire, rééquilibrer le pack si l'écart est modéré, "
        "sinon remplacer la batterie par un modèle compatible. Ne jamais ouvrir un pack sous tension "
        "sans formation et EPI adaptés.",
        "pieces": "Chargeur VAE compatible, batterie de remplacement, prise de charge, BMS",
        "difficulte": "Moyenne",
        "duree": "1 à 2 h",
        "cout": "40 à 600 €",
        "tags": "VAE, batterie, BMS, charge, autonomie, lithium",
    },
    {
        "marque": "Toutes marques",
        "modele": "VAE",
        "type_panne": "Capteur Hall",
        "titre": "Capteur de couple ou de pédalage qui donne une assistance saccadée",
        "symptomes": "Assistance qui arrive en retard, par à-coups, ou qui reste active "
        "après l'arrêt du pédalage ; bruit de cliquetis dans le boîtier pédalier.",
        "codes_erreur": "Codes capteur de couple / pédalier selon système.",
        "causes": [
            ("Capteur de couple encrassé ou mal calibré", "Élevée",
             "Nettoyer, vérifier la calibration et les valeurs au repos."),
            ("Plateau ou capteur de pédalage desserré", "Moyenne",
             "Contrôler le serrage et l'alignement."),
            ("Faisceau pincé ou connecteur oxydé", "Moyenne",
             "Inspecter le câblage autour du boîtier pédalier."),
            ("Roulement de pédalier usé", "Faible",
             "Contrôler le jeu et le bruit."),
        ],
        "procedure": [
            ("Tester l'assistance à l'arrêt", "Aucune assistance sans pédalage", "Assistance résiduelle : capteur."),
            ("Lire les valeurs du capteur", "Valeurs stables au repos", "Dérive : calibration/nettoyage."),
            ("Contrôler le serrage du plateau", "Couple constructeur", "Desserré : resserrer."),
            ("Inspecter le faisceau", "Pas de pincement/oxydation", "Sinon réparer."),
        ],
        "solution": "Nettoyer et recalibrer le capteur, resserrer le plateau, réparer le faisceau. "
        "Si le capteur est HS, remplacer l'ensemble pédalier/capteur compatible.",
        "pieces": "Capteur de couple, capteur de pédalage, roulement de pédalier, faisceau",
        "difficulte": "Difficile",
        "duree": "1 h 30 à 3 h",
        "cout": "40 à 300 €",
        "tags": "VAE, capteur couple, pédalier, assistance, calibration",
    },
    {
        "marque": "Toutes marques",
        "modele": "VAE",
        "type_panne": "Frein",
        "titre": "Frein hydraulique mou ou qui ne freine plus",
        "symptomes": "Levier qui s'enfonce jusqu'à la poignée, freinage faible, "
        "sifflement, fuite de liquide près de l'étrier.",
        "codes_erreur": "Aucun code électronique le plus souvent.",
        "causes": [
            ("Purge nécessaire / air dans le circuit", "Élevée",
             "Purger selon la procédure constructeur."),
            ("Plaquettes usées ou contaminées", "Élevée",
             "Contrôler l'épaisseur et l'état des plaquettes."),
            ("Fuite au levier ou à l'étrier", "Moyenne",
             "Inspecter les joints et les raccords."),
            ("Disque voilé ou usé", "Moyenne",
             "Contrôler le voile et l'épaisseur."),
        ],
        "procedure": [
            ("Contrôler l'épaisseur des plaquettes", "> 1 mm de garniture", "Usées : remplacer."),
            ("Purger le circuit", "Levier ferme, pas d'air", "Mou : purge ou fuite."),
            ("Inspecter les fuites", "Aucune trace de liquide", "Fuite : joints/étrier."),
            ("Contrôler le disque", "Voile < 0,3 mm", "Voilé : redresser/remplacer."),
        ],
        "solution": "Remplacer les plaquettes, purger le circuit avec le liquide préconisé, "
        "remplacer les joints ou l'étrier en cas de fuite. Essai de freinage obligatoire.",
        "pieces": "Plaquettes hydrauliques, kit de purge, huile minérale, disque",
        "difficulte": "Moyenne",
        "duree": "45 min à 1 h 30",
        "cout": "20 à 120 €",
        "tags": "VAE, frein hydraulique, purge, plaquettes, sécurité",
    },
    {
        "marque": "Toutes marques",
        "modele": "VAE",
        "type_panne": "Moteur / roulement",
        "titre": "Moteur moyeu qui grogne ou manque de puissance",
        "symptomes": "Bruit de roulement à la roue, vibration, assistance faible, "
        "roue qui tourne difficilement à la main.",
        "codes_erreur": "Codes moteur/Hall selon modèle.",
        "causes": [
            ("Roulements de moteur usés", "Élevée",
             "Contrôler le jeu et le bruit roue levée."),
            ("Capteurs Hall défaillants", "Moyenne",
             "Contrôler les signaux et le connecteur."),
            ("Eau/corrosion dans le moteur", "Moyenne",
             "Ouvrir, sécher, nettoyer, remplacer les joints."),
            ("Phase ou contrôleur défaillant", "Faible",
             "Mesurer les phases et tester avec un contrôleur connu."),
        ],
        "procedure": [
            ("Lever la roue et tourner à la main", "Rotation fluide, pas de jeu", "Bruit/jeu : roulements."),
            ("Contrôler les signaux Hall", "Commutation régulière", "Signal absent : Hall."),
            ("Inspecter l'intérieur du moteur", "Pas d'oxydation", "Eau : séchage/joints."),
            ("Tester les phases", "Résistances équilibrées", "Déséquilibre : moteur/contrôleur."),
        ],
        "solution": "Remplacer les roulements et joints, nettoyer/sécher le moteur, remplacer les "
        "capteurs Hall ou le moteur si les phases sont endommagées.",
        "pieces": "Roulements moteur, joints, capteurs Hall, moteur moyeu compatible",
        "difficulte": "Difficile",
        "duree": "2 à 4 h",
        "cout": "30 à 350 €",
        "tags": "VAE, moteur moyeu, roulements, Hall, corrosion",
    },
    {
        "marque": "Toutes marques",
        "modele": "VAE",
        "type_panne": "Coupure / connectique",
        "titre": "Écran de VAE qui s'éteint ou assistance qui se coupe",
        "symptomes": "Écran qui s'éteint sur les bosses, redémarrage intempestif, "
        "assistance qui disparaît, parfois aucun affichage.",
        "codes_erreur": "Codes communication/écran selon modèle.",
        "causes": [
            ("Connecteur batterie ou écran mal enclenché", "Élevée",
             "Débrancher/reconnecter, contrôler les broches."),
            ("Câble pincé dans la direction ou le cadre", "Moyenne",
             "Inspecter le passage de câble et la gaine."),
            ("Contacts oxydés", "Moyenne",
             "Nettoyer, protéger avec un produit contacts."),
            ("Batterie qui coupe ou BMS en défaut", "Faible",
             "Tester la tension et les codes BMS."),
        ],
        "procedure": [
            ("Secouer légèrement le vélo contact allumé", "Pas de coupure", "Coupure : faux contact."),
            ("Inspecter les connecteurs", "Broches propres, encliquetées", "Oxydation : nettoyer."),
            ("Contrôler le faisceau près de la direction", "Pas de pincement", "Pincé : réparer."),
            ("Tester la batterie", "Tension stable", "Coupure : batterie/BMS."),
        ],
        "solution": "Réparer ou remplacer le faisceau, nettoyer les contacts, remplacer le connecteur "
        "ou l'écran si le défaut persiste. Sécuriser le passage de câble.",
        "pieces": "Faisceau écran, connecteur étanche, écran compatible, gaine",
        "difficulte": "Moyenne",
        "duree": "45 min à 2 h",
        "cout": "15 à 180 €",
        "tags": "VAE, écran, connectique, coupure, faux contact",
    },
]


# ---------------------------------------------------------------------------
# Catalogue de pièces
# ---------------------------------------------------------------------------

PIECES = [
    ("BAT-M365-78", "Batterie 36 V 7,8 Ah Xiaomi M365", "Batterie", "Xiaomi M365 / 1S", 3, 2, 55, 95, "A1", "Xiaomi Parts"),
    ("BAT-G30-153", "Batterie 36 V 15,3 Ah Ninebot Max G30", "Batterie", "Ninebot Max G30", 2, 1, 120, 210, "A2", "Segway"),
    ("BAT-GEN-36-10", "Batterie générique 36 V 10 Ah", "Batterie", "Trottinettes 36 V", 4, 2, 70, 130, "A3", "Fournisseur générique"),
    ("BAT-KQI3", "Batterie Niu KQi3", "Batterie", "Niu KQi3", 1, 1, 150, 260, "A4", "Niu"),
    ("CHG-42-2A", "Chargeur 42 V 2 A (36 V)", "Charge", "36 V - prise DC 5,5 mm", 6, 3, 14, 32, "B1", "Fournisseur générique"),
    ("CHG-54-2A", "Chargeur 54,6 V 2 A (48 V)", "Charge", "48 V", 3, 2, 18, 40, "B2", "Fournisseur générique"),
    ("CHG-67-2A", "Chargeur 67,2 V 2 A (60 V)", "Charge", "60 V", 2, 1, 25, 55, "B3", "Fournisseur générique"),
    ("PRISE-DC", "Prise de charge DC", "Charge", "Universelle 3 broches", 8, 4, 3, 9, "B4", "Fournisseur générique"),
    ("CTRL-M365", "Contrôleur Xiaomi M365", "Contrôleur", "Xiaomi M365", 3, 2, 25, 55, "C1", "Xiaomi Parts"),
    ("CTRL-G30", "Contrôleur Ninebot Max G30", "Contrôleur", "Ninebot Max G30", 2, 1, 45, 90, "C2", "Segway"),
    ("CTRL-GEN-36-350", "Contrôleur générique 36 V 350 W", "Contrôleur", "36 V 350 W", 4, 2, 20, 45, "C3", "Fournisseur générique"),
    ("CTRL-DUAL", "Contrôleur Dualtron", "Contrôleur", "Dualtron Spider/Thunder", 1, 1, 90, 180, "C4", "Dualtron"),
    ("DASH-M365", "Dashboard/écran Xiaomi M365", "Écran", "Xiaomi M365 / Pro 2", 3, 2, 18, 42, "D1", "Xiaomi Parts"),
    ("DASH-G30", "Écran Ninebot Max G30", "Écran", "Ninebot Max G30", 2, 1, 30, 65, "D2", "Segway"),
    ("BMS-36-10S", "BMS 36 V 10S", "Batterie", "Pack 36 V", 4, 2, 12, 30, "D3", "Fournisseur générique"),
    ("MOTEUR-350-85", "Moteur roue 350 W 8,5\"", "Moteur", "Trottinettes 8,5\"", 2, 1, 55, 110, "E1", "Fournisseur générique"),
    ("MOTEUR-500-10", "Moteur roue 500 W 10\"", "Moteur", "Trottinettes 10\"", 1, 1, 80, 160, "E2", "Fournisseur générique"),
    ("PNEU-85", "Pneu 8,5 x 2", "Pneu", "Jante 8,5\"", 10, 4, 8, 20, "F1", "CST"),
    ("PNEU-10", "Pneu 10 x 2,5", "Pneu", "Jante 10\"", 8, 4, 10, 24, "F2", "CST"),
    ("CHAMBRE-85", "Chambre à air 8,5\"", "Pneu", "Jante 8,5\"", 12, 6, 3, 8, "F3", "CST"),
    ("CHAMBRE-10", "Chambre à air 10\"", "Pneu", "Jante 10\"", 10, 6, 3, 9, "F4", "CST"),
    ("PLAQ-FREIN", "Plaquettes de frein à disque", "Frein", "Étrier standard", 15, 6, 4, 12, "G1", "Shimano"),
    ("CABLE-FREIN", "Câble de frein universel", "Frein", "Universel", 10, 4, 2, 7, "G2", "Fournisseur générique"),
    ("DISQUE-120", "Disque de frein 120 mm", "Frein", "Universel 120 mm", 6, 3, 6, 16, "G3", "Fournisseur générique"),
    ("POIGNEE-ACC", "Poignée accélérateur Hall", "Commande", "Universelle 3 fils", 6, 3, 8, 22, "H1", "Fournisseur générique"),
    ("LEVIER-FREIN", "Levier/capteur de frein", "Commande", "Universel", 5, 3, 6, 18, "H2", "Fournisseur générique"),
    ("BEQUILLE-UNIV", "Béquille universelle + ressort", "Structure", "Universelle", 8, 4, 5, 15, "I1", "Fournisseur générique"),
    ("ROUL-6002", "Roulements moteur 6002 (paire)", "Moteur", "Moteurs 8,5/10\"", 6, 3, 4, 12, "I2", "SKF"),
    ("ROUL-6003", "Roulements moteur 6003 (paire)", "Moteur", "Moteurs 10\"", 4, 2, 5, 14, "I3", "SKF"),
    ("FEU-AR", "Feu arrière LED + stop", "Éclairage", "Universel", 6, 3, 4, 14, "J1", "Fournisseur générique"),
    ("POTENCE-M365", "Potence de pliage Xiaomi M365", "Structure", "Xiaomi M365", 2, 1, 22, 48, "J2", "Xiaomi Parts"),
    ("KIT-PURGE", "Kit de purge frein hydraulique", "Frein", "Frein hydraulique", 3, 1, 15, 35, "J3", "Shimano"),
    ("HUILE-MIN", "Huile minérale de frein 100 ml", "Frein", "Frein hydraulique", 4, 2, 6, 15, "J4", "Shimano"),
    ("PATE-THERM", "Pâte thermique (seringue)", "Divers", "Contrôleurs", 5, 2, 3, 9, "K1", "Arctic"),
    ("DISQUE-110", "Disque de frein 110 mm (5 trous)", "Frein", "Xiaomi M365 / 1S / Essential", 6, 3, 5, 14, "G4", "Fournisseur générique"),
    ("PNEU-6070-65", "Pneu 60/70-6,5 tubeless", "Pneu", "Ninebot Max G30 / F40 / F2 Pro", 8, 4, 12, 28, "F5", "CST"),
    ("PNEU-10-25", "Pneu 10 x 2,5", "Pneu", "Kaabo Mantis 10 / Dualtron", 6, 3, 10, 26, "F6", "CST"),
    ("CHAMBRE-10-25", "Chambre à air 10 x 2,5", "Pneu", "Kaabo Mantis 10 / Dualtron", 6, 3, 4, 10, "F7", "CST"),
    ("BAT-4PRO", "Batterie 48 V Xiaomi 4 Pro", "Batterie", "Xiaomi 4 Pro", 1, 1, 160, 290, "A5", "Xiaomi Parts"),
    ("BAT-F40", "Batterie 36 V 10,4 Ah Ninebot F40", "Batterie", "Ninebot F40", 2, 1, 90, 170, "A6", "Segway"),
    ("CTRL-F40", "Contrôleur Ninebot F40", "Contrôleur", "Ninebot F40", 2, 1, 40, 85, "C5", "Segway"),
    ("CTRL-4PRO", "Contrôleur Xiaomi 4 Pro", "Contrôleur", "Xiaomi 4 Pro", 1, 1, 50, 110, "C6", "Xiaomi Parts"),
    ("DASH-F40", "Écran Ninebot F40", "Écran", "Ninebot F40", 1, 1, 35, 75, "D4", "Segway"),
    ("CABLE-DASH-M365", "Nappe dashboard Xiaomi M365 / 1S / Pro 2", "Écran", "Xiaomi M365 / 1S / Pro 2", 5, 2, 4, 12, "D5", "Xiaomi Parts"),
    # Vélos électriques (VAE)
    ("BAT-VAE-36-14", "Batterie VAE 36 V 14 Ah (porte-bagage)", "Batterie", "VAE 36 V — cadre/porte-bagage", 2, 1, 180, 320, "L1", "Fournisseur VAE"),
    ("BAT-VAE-48-14", "Batterie VAE 48 V 14 Ah (cadre)", "Batterie", "VAE 48 V — cadre", 1, 1, 230, 390, "L2", "Fournisseur VAE"),
    ("CHG-VAE-42-4A", "Chargeur VAE 42 V 4 A", "Charge", "VAE 36 V — prise XLR/DC", 4, 2, 30, 65, "L3", "Fournisseur VAE"),
    ("CHG-VAE-54-4A", "Chargeur VAE 54,6 V 4 A", "Charge", "VAE 48 V — prise XLR/DC", 2, 1, 40, 85, "L4", "Fournisseur VAE"),
    ("MOTEUR-BOSCH-ACTIVE", "Moteur pédalier Bosch Active Line (échange standard)", "Moteur", "Bosch Active/Performance", 1, 1, 280, 520, "L5", "Bosch"),
    ("MOTEUR-BAFANG-BBS02", "Moteur Bafang BBS02 750 W", "Moteur", "Bafang BBS01/BBS02", 1, 1, 250, 450, "L6", "Bafang"),
    ("CAPT-VIT-BOSCH", "Capteur de vitesse Bosch + aimant", "Moteur", "Bosch Active/Performance", 4, 2, 12, 32, "L7", "Bosch"),
    ("CAPT-COUPLE-VAE", "Capteur de couple/pédalage VAE", "Moteur", "VAE générique", 2, 1, 45, 110, "L8", "Fournisseur VAE"),
    ("PLAQ-HYD-VAE", "Plaquettes de frein hydraulique VAE", "Frein", "Étrier hydraulique standard", 8, 4, 8, 22, "L9", "Shimano"),
    ("CHAINE-VAE-9V", "Chaîne VAE 9 vitesses", "Divers", "Transmission 9V", 5, 2, 10, 24, "L10", "Shimano"),
    ("ROUL-MOYEU-VAE", "Roulements moteur moyeu VAE (paire)", "Moteur", "Moyeux VAE", 4, 2, 8, 22, "L11", "SKF"),
]

# Photo/illustration par catégorie (les fichiers sont dans data/images/pieces)
IMAGE_PAR_CATEGORIE = {
    "Batterie": "batterie.svg",
    "Charge": "chargeur.svg",
    "Contrôleur": "controleur.svg",
    "Écran": "ecran.svg",
    "Moteur": "moteur.svg",
    "Pneu": "pneu.svg",
    "Frein": "frein.svg",
    "Commande": "accelerateur.svg",
    "Structure": "structure.svg",
    "Éclairage": "eclairage.svg",
    "Divers": "divers.svg",
}

EQUIVALENCES = {
    "PNEU-85": "8.5 x 2 — 50-139 — 50/75-6.1",
    "PNEU-6070-65": "60/70-6,5 tubeless (10 pouces)",
    "PNEU-10-25": "10 x 2,50 (jante 6 pouces)",
    "CHAMBRE-85": "8,5 x 2 (50-139)",
    "CHAMBRE-10-25": "10 x 2,50",
    "DISQUE-110": "110 mm — 5 trous — entraxe 25 mm",
    "DISQUE-120": "120 mm — 5 trous — entraxe 25 mm",
    "CHG-42-2A": "42 V 2 A — prise DC 5,5 mm",
    "CHG-54-2A": "54,6 V 2 A",
    "CHG-67-2A": "67,2 V 2 A",
    "PLAQ-FREIN": "Semi-métalliques — étrier standard",
}

# Compatibilités vérifiées / constatées atelier.
# (marque, modèle, note) — "Toutes marques"/"Tous modèles" = pièce générique.
COMPATIBILITES = {
    "BAT-M365-78": [
        ("Xiaomi", "M365", "Pack d'origine 7,8 Ah"),
        ("Xiaomi", "1S", "Vérifier le BMS et la connectique avant montage"),
    ],
    "BAT-G30-153": [
        ("Ninebot", "Max G30", "Pack d'origine 15,3 Ah"),
        ("Ninebot", "G30D", "Même pack 15,3 Ah"),
        ("Ninebot", "G30P", "Même pack 15,3 Ah"),
    ],
    "BAT-GEN-36-10": [("Toutes marques", "Tous modèles", "36 V — vérifier dimensions, connecteur et BMS")],
    "BAT-KQI3": [("Niu", "KQi3 Pro", "Pack 48 V d'origine")],
    "BAT-4PRO": [("Xiaomi", "4 Pro", "Pack 48 V d'origine")],
    "BAT-F40": [("Ninebot", "F40", "Pack 36 V 10,4 Ah")],
    "CHG-42-2A": [
        ("Xiaomi", "M365", "36 V — vérifier la prise"),
        ("Xiaomi", "1S", "36 V — vérifier la prise"),
        ("Xiaomi", "Pro 2", "36 V — vérifier la prise"),
        ("Xiaomi", "Essential", "36 V — vérifier la prise"),
        ("Ninebot", "Max G30", "36 V — vérifier la prise"),
        ("Ninebot", "F40", "36 V — vérifier la prise"),
        ("Oxelo", "Town 9 EF", "36 V — vérifier la prise"),
    ],
    "CHG-54-2A": [
        ("Niu", "KQi3 Pro", "48 V — vérifier la prise"),
        ("Xiaomi", "4 Pro", "48 V — vérifier la prise"),
    ],
    "CHG-67-2A": [
        ("Dualtron", "Spider", "60 V — vérifier la prise"),
        ("Kaabo", "Mantis 10", "60 V — vérifier la prise"),
        ("Kaabo", "Wolf Warrior", "60 V — vérifier la prise"),
    ],
    "PRISE-DC": [("Toutes marques", "Tous modèles", "Vérifier le diamètre et le nombre de broches")],
    "CTRL-M365": [
        ("Xiaomi", "M365", "Version V3.0 aftermarket — vérifier firmware et numéro de série"),
        ("Xiaomi", "1S", "Version V3.0 aftermarket — vérifier firmware et numéro de série"),
        ("Xiaomi", "Pro 2", "Version V3.0 aftermarket — vérifier firmware et numéro de série"),
    ],
    "CTRL-G30": [("Ninebot", "Max G30", ""), ("Ninebot", "G30D", "")],
    "CTRL-GEN-36-350": [("Toutes marques", "Tous modèles", "36 V 350 W — vérifier les connecteurs")],
    "CTRL-DUAL": [("Dualtron", "Spider", "Version selon modèle"), ("Dualtron", "Thunder", "Version selon modèle")],
    "CTRL-F40": [("Ninebot", "F40", "")],
    "CTRL-4PRO": [("Xiaomi", "4 Pro", "")],
    "DASH-M365": [
        ("Xiaomi", "M365", "Vérifier 4 ou 5 fils selon génération"),
        ("Xiaomi", "1S", "Vérifier 4 ou 5 fils selon génération"),
        ("Xiaomi", "Pro 2", "Vérifier 4 ou 5 fils selon génération"),
    ],
    "DASH-G30": [("Ninebot", "Max G30", ""), ("Ninebot", "G30D", "")],
    "DASH-F40": [("Ninebot", "F40", "")],
    "BMS-36-10S": [
        ("Xiaomi", "M365", "BMS 10S"),
        ("Xiaomi", "1S", "BMS 10S"),
        ("Ninebot", "Max G30", "BMS 10S"),
        ("Toutes marques", "Tous modèles", "Pack 36 V 10S — vérifier le brochage"),
    ],
    "MOTEUR-350-85": [
        ("Xiaomi", "M365", "Connecteur 3 phases — vérifier la version"),
        ("Xiaomi", "1S", "Connecteur 3 phases — vérifier la version"),
        ("Xiaomi", "Pro 2", "Connecteur 3 phases — vérifier la version"),
    ],
    "MOTEUR-500-10": [
        ("Kaabo", "Mantis 10", "Roue 10 pouces"),
        ("Dualtron", "Spider", "Roue 10 pouces"),
        ("Toutes marques", "Tous modèles", "Vérifier le diamètre et le connecteur"),
    ],
    "PNEU-85": [
        ("Xiaomi", "M365", "8,5 x 2"),
        ("Xiaomi", "1S", "8,5 x 2"),
        ("Xiaomi", "Pro 2", "8,5 x 2"),
        ("Xiaomi", "Essential", "8,5 x 2"),
        ("Toutes marques", "Tous modèles", "Jante 8,5 pouces uniquement"),
    ],
    "PNEU-6070-65": [
        ("Ninebot", "Max G30", "Tubeless 60/70-6,5"),
        ("Ninebot", "F40", "Tubeless 60/70-6,5"),
        ("Ninebot", "F2 Pro", "Tubeless 60/70-6,5"),
        ("Xiaomi", "4 Pro", "Tubeless 60/70-6,5"),
    ],
    "PNEU-10-25": [
        ("Kaabo", "Mantis 10", "10 x 2,5"),
        ("Dualtron", "Spider", "10 x 2,5 selon version"),
    ],
    "CHAMBRE-85": [
        ("Xiaomi", "M365", "8,5 x 2"),
        ("Xiaomi", "1S", "8,5 x 2"),
        ("Xiaomi", "Pro 2", "8,5 x 2"),
        ("Xiaomi", "Essential", "8,5 x 2"),
    ],
    "CHAMBRE-10-25": [("Kaabo", "Mantis 10", "10 x 2,5")],
    "PLAQ-FREIN": [("Toutes marques", "Tous modèles", "Vérifier la forme et l'épaisseur des plaquettes")],
    "CABLE-FREIN": [("Toutes marques", "Tous modèles", "Frein mécanique à câble")],
    "DISQUE-110": [
        ("Xiaomi", "M365", "110 mm"),
        ("Xiaomi", "1S", "110 mm"),
        ("Xiaomi", "Essential", "110 mm"),
    ],
    "DISQUE-120": [
        ("Xiaomi", "Pro 2", "120 mm"),
        ("Xiaomi", "1S", "120 mm selon version"),
        ("Xiaomi", "Pro", "120 mm"),
        ("Xiaomi", "Mi 3", "120 mm"),
    ],
    "POIGNEE-ACC": [("Toutes marques", "Tous modèles", "Hall 3 fils — vérifier le connecteur")],
    "LEVIER-FREIN": [("Toutes marques", "Tous modèles", "Vérifier le type de capteur")],
    "BEQUILLE-UNIV": [("Toutes marques", "Tous modèles", "Vérifier l'entraxe de fixation")],
    "ROUL-6002": [
        ("Xiaomi", "M365", "Roulements moteur"),
        ("Xiaomi", "1S", "Roulements moteur"),
        ("Xiaomi", "Pro 2", "Roulements moteur"),
        ("Ninebot", "Max G30", "Vérifier les dimensions"),
    ],
    "ROUL-6003": [
        ("Ninebot", "Max G30", "Vérifier les dimensions"),
        ("Ninebot", "F40", "Vérifier les dimensions"),
        ("Kaabo", "Mantis 10", "Vérifier les dimensions"),
    ],
    "FEU-AR": [("Toutes marques", "Tous modèles", "Vérifier la tension (5 V ou 12 V)")],
    "POTENCE-M365": [
        ("Xiaomi", "M365", ""),
        ("Xiaomi", "1S", ""),
        ("Xiaomi", "Pro 2", ""),
    ],
    "KIT-PURGE": [("Kaabo", "Wolf Warrior", "Frein hydraulique"), ("Dualtron", "Thunder", "Frein hydraulique")],
    "HUILE-MIN": [("Kaabo", "Wolf Warrior", "Huile minérale uniquement"), ("Dualtron", "Thunder", "Huile minérale uniquement")],
    "PATE-THERM": [("Toutes marques", "Tous modèles", "Contrôleurs et dissipateurs")],
    "CABLE-DASH-M365": [
        ("Xiaomi", "M365", ""),
        ("Xiaomi", "1S", ""),
        ("Xiaomi", "Pro 2", ""),
    ],
    # Vélos électriques (VAE)
    "BAT-VAE-36-14": [("Toutes marques", "VAE 36 V", "Vérifier la forme du cadre, le support et le connecteur")],
    "BAT-VAE-48-14": [("Toutes marques", "VAE 48 V", "Vérifier la forme du cadre, le support et le connecteur")],
    "CHG-VAE-42-4A": [("Toutes marques", "VAE 36 V", "Vérifier la prise et la polarité")],
    "CHG-VAE-54-4A": [("Toutes marques", "VAE 48 V", "Vérifier la prise et la polarité")],
    "MOTEUR-BOSCH-ACTIVE": [
        ("Bosch", "Active Line", "Échange standard — vérifier la référence exacte"),
        ("Bosch", "Performance Line", "Échange standard — vérifier la référence exacte"),
    ],
    "MOTEUR-BAFANG-BBS02": [
        ("Bafang", "BBS01", "Vérifier la longueur d'axe et le boîtier"),
        ("Bafang", "BBS02", "Vérifier la longueur d'axe et le boîtier"),
        ("Toutes marques", "VAE", "Adaptable sur cadre standard — vérifier le boîtier de pédalier"),
    ],
    "CAPT-VIT-BOSCH": [
        ("Bosch", "Active Line", ""),
        ("Bosch", "Performance Line", ""),
        ("Bosch", "Performance CX", ""),
    ],
    "CAPT-COUPLE-VAE": [("Toutes marques", "VAE", "Vérifier le nombre de fils et la calibration")],
    "PLAQ-HYD-VAE": [("Toutes marques", "VAE", "Vérifier la forme des plaquettes et l'étrier")],
    "CHAINE-VAE-9V": [("Toutes marques", "VAE", "Vérifier le nombre de vitesses et la longueur")],
    "ROUL-MOYEU-VAE": [("Toutes marques", "VAE", "Vérifier les dimensions des roulements")],
}

SOURCES_PANNES = {
    "Xiaomi": "https://fallman.tech/xiaomi-m365-error-codes",
    "Ninebot": "https://escooterhut.com/blogs/ride-read/ninebot-max-g30-error-codes",
    "Niu": "https://electrickicks.gorgias.help/en-US/niu-kqi3-sport--kqi3-pro-%E2%80%93-setup-charging-operation-maintenance-fault-guide-5826962",
    "Dualtron": "https://www.dualtron.com/",
    "Kaabo": "https://kaabo.com/",
    "Oxelo": "https://www.decathlon.fr/",
    "Bosch": "https://www.bosch-ebike.com/fr/service/assistance",
    "Shimano": "https://bike.shimano.com/fr-FR/technologies/component/details/steps.html",
    "Bafang": "https://www.bafang-e.com/",
    "Toutes marques": "https://www.iscooterglobal.eu/blogs/blog/electric-scooter-error-codes-explained-complete-troubleshooting-guide-for-iscooter-models",
}

VERIFIE_LE = "2026-11-30"

# Codes d'erreur relevés dans les documentations constructeurs et les guides atelier.
# (marque, modèle, code, libellé, description, action, gravité, source)
CODES_ERREUR = [
    # Xiaomi M365 / 1S / Pro 2
    ("Xiaomi", "M365 / 1S / Pro 2", "10", "Communication écran / contrôleur", "La nappe entre le dashboard et le contrôleur est coupée, oxydée ou débranchée.", "Contrôler et rebrancher la nappe, nettoyer l'oxydation, remplacer si coupée.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "11", "Courant phase A anormal", "Mesure de courant incorrecte sur la phase A (bleu).", "Inspecter la phase A et le contrôleur ; remplacer le contrôleur si le défaut persiste.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "12", "Courant phase B anormal", "Mesure de courant incorrecte sur la phase B (marron/noir).", "Inspecter la phase B et le contrôleur.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "13", "Courant phase C anormal", "Mesure de courant incorrecte sur la phase C (jaune).", "Inspecter la phase C et le contrôleur.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "14", "Capteur d'accélérateur", "La poignée n'est pas au repos ou son capteur Hall est défaillant.", "Relâcher la poignée, contrôler les aimants et le connecteur, remplacer la poignée.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "15", "Capteur de frein", "Le levier de frein ou son capteur Hall envoie un signal incorrect.", "Contrôler le levier, les aimants et le connecteur ; remplacer le levier.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "18", "Capteur Hall moteur", "Le contrôleur ne lit pas correctement les capteurs Hall du moteur.", "Contrôler le connecteur 5 fils, la nappe et les capteurs Hall.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "21", "Communication BMS", "La communication entre le contrôleur et le BMS est interrompue.", "Contrôler le connecteur batterie, la tension pack et le BMS.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "22", "Mot de passe BMS", "Le mot de passe ou les données du BMS sont incorrects.", "Ne pas flasher ; remplacer la batterie/BMS ou passer en atelier spécialisé.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "23", "Numéro de série BMS", "Le numéro de série du BMS est incorrect ou absent.", "Remplacer la batterie/BMS ou reprogrammer avec l'outil adapté.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "24", "Tension système anormale", "La tension mesurée est hors plage (pack déséquilibré, mauvais chargeur).", "Mesurer le pack et les séries, vérifier le chargeur.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "26", "Erreur mémoire flash", "Écriture en mémoire du contrôleur impossible.", "Remplacer le contrôleur.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "27", "Mot de passe contrôleur", "Le contrôleur ne peut pas lire son numéro de série ou son activation.", "Vérifier le numéro de série ; remplacer le contrôleur si nécessaire.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "28", "MOSFET défaillant", "Un MOSFET du contrôleur est défectueux.", "Remplacer le contrôleur.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "29", "MOSFET état bas", "MOSFET en état bas invalide.", "Remplacer le contrôleur.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "31", "Erreur logicielle", "Firmware incorrect ou corrompu.", "Réinstaller le firmware d'origine.", "Mineure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "35", "Numéro de série trottinette", "Numéro de série du contrôleur incorrect.", "Identifier/reprogrammer le contrôleur.", "Majeure", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "39", "Température batterie", "Capteur de température batterie défaillant ou pack en surchauffe.", "Laisser refroidir, contrôler le BMS et le capteur.", "Critique", "fallman.tech"),
    ("Xiaomi", "M365 / 1S / Pro 2", "40", "Température contrôleur", "Capteur de température du contrôleur défaillant ou surchauffe.", "Laisser refroidir, contrôler la ventilation, remplacer le contrôleur si persistant.", "Majeure", "fallman.tech"),
    # Xiaomi 4 Pro
    ("Xiaomi", "4 Pro", "E01", "Surcharge moteur", "Le moteur est en surcharge (côte longue, charge excessive).", "Réduire la charge, laisser refroidir, contrôler le moteur.", "Mineure", "scootertroubleshooting.com"),
    ("Xiaomi", "4 Pro", "E02", "Tension batterie basse", "La batterie est trop déchargée ou en fin de vie.", "Recharger, tester la capacité, remplacer le pack si nécessaire.", "Majeure", "scootertroubleshooting.com"),
    ("Xiaomi", "4 Pro", "E03", "Défaut contrôleur", "Le contrôleur ne fonctionne pas correctement.", "Contrôler les connecteurs puis remplacer le contrôleur.", "Critique", "scootertroubleshooting.com"),
    ("Xiaomi", "4 Pro", "E04", "Défaut frein", "Le frein ou son capteur est défaillant.", "Contrôler le levier, le capteur et le câblage.", "Majeure", "scootertroubleshooting.com"),
    ("Xiaomi", "4 Pro", "E14", "Capteur d'accélérateur", "Signal d'accélérateur incorrect au démarrage.", "Relâcher la poignée, contrôler le capteur et le connecteur.", "Majeure", "wheelyshop.com"),
    ("Xiaomi", "4 Pro", "E40", "Température contrôleur", "Surchauffe ou capteur de température du contrôleur.", "Laisser refroidir, contrôler la ventilation.", "Majeure", "wheelyshop.com"),
    # Ninebot Max G30
    ("Ninebot", "Max G30", "10", "Communication dashboard", "Le dashboard ne communique plus avec le contrôleur.", "Contrôler la nappe et les connecteurs, redémarrer.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "11", "Courant phase A", "Échantillonnage du courant de phase A anormal.", "Inspecter le câblage moteur puis le contrôleur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "12", "Courant phase B", "Échantillonnage du courant de phase B anormal.", "Inspecter le câblage moteur puis le contrôleur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "13", "Courant phase C", "Échantillonnage du courant de phase C anormal.", "Inspecter le câblage moteur puis le contrôleur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "14", "Accélérateur", "Capteur Hall de la poignée d'accélérateur anormal.", "Contrôler le retour de poignée, les aimants et le connecteur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "15", "Capteur de frein", "Capteur Hall du levier de frein anormal.", "Vérifier que le frein n'est pas maintenu au démarrage, contrôler le capteur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "16", "Température moteur", "Température moteur trop élevée.", "Laisser refroidir, vérifier la charge et la ventilation.", "Mineure", "escooterhut.com"),
    ("Ninebot", "Max G30", "18", "Défaut contrôleur", "Défaut interne du contrôleur (MOSFET, court-circuit, eau).", "Contrôler puis remplacer le contrôleur.", "Critique", "escooterhut.com"),
    ("Ninebot", "Max G30", "19", "Tension batterie anormale", "Tension batterie trop basse ou hors plage.", "Recharger, contrôler le pack et le BMS.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "21", "Communication batterie", "Communication BMS/contrôleur interrompue.", "Contrôler la ligne de données et la batterie.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "23", "Communication BMS", "Erreur de communication avec le BMS.", "Contrôler les connecteurs, recharger, remplacer le BMS si nécessaire.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "24", "Capteur Hall moteur", "Capteur Hall moteur défaillant.", "Contrôler le connecteur 5 fils et le moteur.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "26", "Firmware / mémoire", "Erreur firmware ou mémoire flash.", "Réinstaller le firmware, remplacer le contrôleur si persistant.", "Majeure", "escooterhut.com"),
    ("Ninebot", "Max G30", "27", "Matériel contrôleur", "Défaut matériel du contrôleur.", "Remplacer le contrôleur.", "Critique", "escooterhut.com"),
    ("Ninebot", "Max G30", "28", "MOS pont supérieur", "Court-circuit du MOS de pont supérieur.", "Remplacer le contrôleur.", "Critique", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "29", "MOS pont inférieur", "Court-circuit du MOS de pont inférieur.", "Remplacer le contrôleur.", "Critique", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "31", "Saut de programme", "Erreur logicielle du contrôleur.", "Redémarrer, mettre à jour le firmware, remplacer si nécessaire.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "35", "Numéro de série par défaut", "Le contrôleur utilise un numéro de série par défaut.", "Reprogrammer le numéro de série.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "37", "Base de charge / câble", "Défaut de la base de charge ou du câble.", "Contrôler le chargeur et la prise.", "Mineure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "39", "Température batterie", "Capteur de température batterie anormal.", "Laisser refroidir, contrôler/remplacer la batterie.", "Critique", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "40", "Température contrôleur", "Capteur de température du contrôleur anormal.", "Laisser refroidir, contrôler le contrôleur.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "41", "Température moteur", "Température moteur anormale.", "Laisser refroidir, contrôler le moteur et la charge.", "Mineure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "45", "Firmware retail", "Trottinette flashée avec un firmware retail inadapté.", "Remettre le firmware d'origine.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "50", "Surcharge / capteur", "Surcharge ou erreur de capteur de température.", "Respecter la charge max, contrôler les capteurs.", "Mineure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "51", "Firmware incohérent", "LCD et contrôleur ont des firmwares incompatibles.", "Aligner les versions de firmware.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "52", "Communication BMS", "Erreur de communication BMS.", "Contrôler les connexions batterie/contrôleur.", "Majeure", "swiftcanada.ca"),
    ("Ninebot", "Max G30", "54", "Courant moteur", "Erreur d'échantillonnage du courant moteur.", "Contrôler le contrôleur et le câblage moteur.", "Majeure", "swiftcanada.ca"),
    # Ninebot série F
    ("Ninebot", "Série F (F40 / F2)", "10", "Communication", "Dashboard et contrôleur ne communiquent plus.", "Contrôler la nappe et redémarrer.", "Majeure", "estarbikes.com"),
    ("Ninebot", "Série F (F40 / F2)", "14", "Accélérateur", "Capteur Hall d'accélérateur anormal.", "Contrôler la poignée et son connecteur.", "Majeure", "estarbikes.com"),
    ("Ninebot", "Série F (F40 / F2)", "15", "Capteur de frein", "Capteur Hall de frein anormal.", "Contrôler le levier et le capteur.", "Majeure", "estarbikes.com"),
    ("Ninebot", "Série F (F40 / F2)", "18", "Capteur Hall moteur", "Défaut de communication moteur / Hall.", "Contrôler le connecteur moteur.", "Majeure", "estarbikes.com"),
    ("Ninebot", "Série F (F40 / F2)", "19", "Tension batterie", "Tension batterie anormale.", "Recharger et contrôler le pack.", "Majeure", "estarbikes.com"),
    ("Ninebot", "Série F (F40 / F2)", "21", "Communication batterie", "Défaut BMS / communication batterie.", "Contrôler la batterie et ses connecteurs.", "Majeure", "estarbikes.com"),
    # Niu KQi
    ("Niu", "KQi3 / KQi2", "03", "Accélérateur", "Signal d'accélérateur incorrect.", "Contrôler/remplacer la poignée.", "Majeure", "estarbikes.com"),
    ("Niu", "KQi3 / KQi2", "05", "Communication moteur", "Défaut de communication moteur / Hall.", "Contrôler le connecteur moteur.", "Majeure", "estarbikes.com"),
    ("Niu", "KQi3 / KQi2", "07", "Communication contrôleur", "Défaut de communication du contrôleur.", "Contrôler le câblage puis le contrôleur.", "Majeure", "estarbikes.com"),
    ("Niu", "KQi3 / KQi2", "09", "Communication batterie", "Défaut de communication BMS.", "Contrôler la batterie et le BMS.", "Majeure", "estarbikes.com"),
    ("Niu", "KQi3 / KQi2", "10", "Surintensité", "Protection surintensité.", "Contrôler la charge et le contrôleur.", "Majeure", "estarbikes.com"),
    ("Niu", "KQi3 / KQi2", "31", "MOS batterie", "MOSFET du BMS endommagé.", "Remplacer le BMS/batterie.", "Critique", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "32", "Batterie chaude", "Batterie modérément chaude.", "Laisser refroidir avant recharge.", "Mineure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "33", "Circuit ouvert / déséquilibre", "Circuit ouvert ou déséquilibre des cellules.", "Contrôler le BMS et les tensions cellules.", "Critique", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "37", "Court-circuit batterie", "Protection court-circuit.", "Mettre en sécurité, contrôler la batterie.", "Critique", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "39", "Surintensité décharge", "Surintensité à la décharge.", "Contrôler le contrôleur et la charge.", "Majeure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "3A", "Batterie froide", "Température batterie trop basse.", "Recharger à température ambiante.", "Mineure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "3B", "Batterie chaude", "Température batterie trop élevée.", "Laisser refroidir.", "Majeure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "3E", "Surintensité de charge", "Surintensité pendant la charge.", "Débrancher le chargeur, contrôler le chargeur et le BMS.", "Majeure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "40", "Surcharge batterie", "Avertissement de surcharge.", "Rouler pour décharger légèrement, contrôler le chargeur.", "Mineure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "41", "Batterie trop déchargée", "Protection de décharge profonde.", "Recharger rapidement.", "Majeure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "42", "Communication batterie", "Échec de communication/vérification batterie.", "Contrôler les connexions, passer en atelier.", "Majeure", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "71", "Power tube contrôleur", "Défaut du transistor de puissance du contrôleur.", "Remplacer le contrôleur.", "Critique", "electrickicks.gorgias.help"),
    ("Niu", "KQi3 / KQi2", "72", "Frein", "Défaut du frein.", "Contrôler le levier, le capteur et le frein mécanique.", "Majeure", "electrickicks.gorgias.help"),
    # Vélos électriques — Bosch
    ("Bosch", "Active / Performance Line", "500", "Défaut interne drive unit", "Le drive unit signale une erreur interne.", "Lire les codes avec Bosch DiagnosticTool, contrôler le faisceau puis le drive unit.", "Majeure", "bosch-ebike.com"),
    ("Bosch", "Active / Performance Line", "503", "Communication batterie", "La communication avec la batterie est interrompue.", "Contrôler les contacts batterie, le support et le faisceau.", "Majeure", "bosch-ebike.com"),
    ("Bosch", "Active / Performance Line", "504", "Capteur de vitesse", "Le capteur de vitesse ne reçoit pas de signal correct.", "Contrôler l'aimant de rayon, l'entrefer et le câble du capteur.", "Majeure", "bosch-ebike.com"),
    ("Bosch", "Active / Performance Line", "510", "Surchauffe", "Température trop élevée du drive unit ou de la batterie.", "Laisser refroidir, contrôler la ventilation et la charge.", "Majeure", "bosch-ebike.com"),
    ("Bosch", "Active / Performance Line", "530", "Batterie", "Défaut batterie ou BMS.", "Lire les codes, tester la tension et les cycles, remplacer si nécessaire.", "Critique", "bosch-ebike.com"),
    # Vélos électriques — Shimano Steps
    ("Shimano", "Steps E5000 / E6000 / E8000", "E010", "Communication", "Défaut de communication entre l'écran, la batterie et le drive unit.", "Contrôler les connecteurs et le faisceau, redémarrer le système.", "Majeure", "shimano-steps.com"),
    ("Shimano", "Steps E5000 / E6000 / E8000", "E020", "Drive unit", "Défaut du drive unit.", "Lire les codes avec ETUBE, contrôler le drive unit.", "Critique", "shimano-steps.com"),
    ("Shimano", "Steps E5000 / E6000 / E8000", "E023", "Capteur de vitesse", "Signal du capteur de vitesse absent ou incorrect.", "Contrôler l'aimant, le capteur et le câble.", "Majeure", "shimano-steps.com"),
    ("Shimano", "Steps E5000 / E6000 / E8000", "E025", "Batterie", "Défaut de communication ou de tension batterie.", "Contrôler les contacts et la tension batterie.", "Majeure", "shimano-steps.com"),
    # Vélos électriques — Bafang
    ("Bafang", "BBS01 / BBS02 / BBSHD", "07", "Capteur Hall", "Défaut du capteur Hall moteur.", "Contrôler le connecteur 5 fils et les signaux Hall.", "Majeure", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "08", "Phase moteur", "Défaut sur une phase moteur.", "Contrôler les phases, le connecteur et le contrôleur.", "Critique", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "09", "Phase moteur", "Défaut sur une phase moteur.", "Contrôler les phases et le contrôleur.", "Critique", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "21", "Capteur Hall", "Signal Hall moteur incorrect.", "Contrôler les capteurs Hall et le faisceau.", "Majeure", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "24", "Capteur Hall", "Signal Hall moteur incorrect.", "Contrôler les capteurs Hall et le faisceau.", "Majeure", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "25", "Capteur Hall", "Signal Hall moteur incorrect.", "Contrôler les capteurs Hall et le faisceau.", "Majeure", "bafang.com"),
    ("Bafang", "BBS01 / BBS02 / BBSHD", "30", "Communication", "Défaut de communication avec l'écran/contrôleur.", "Contrôler le câble et les connecteurs.", "Majeure", "bafang.com"),
]


PARAMS_DEFAUT = {
    "atelier_nom": "Atelier EDPM",
    "atelier_adresse": "12 rue de la Mobilité",
    "atelier_cp": "75000",
    "atelier_ville": "Paris",
    "atelier_tel": "01 23 45 67 89",
    "atelier_email": "contact@atelier-edpm.fr",
    "atelier_siret": "123 456 789 00012",
    "atelier_tva": "FR12345678900",
    "atelier_iban": "",
    # Nom du technicien pré-rempli dans les nouveaux dossiers (modifiable).
    "technicien_courant": "",
    "mentions_devis": "Devis valable 30 jours. Acompte de 30 % à la commande des pièces.",
    "mentions_facture": "Paiement à réception. Pénalités de retard : 3 fois le taux d'intérêt légal.",
    # Internationalisation
    "langue": "Français",
    "pays": "France",
    "devise": "EUR",
    "symbole_devise": "€",
    "taux_tva": "20",
    # Assistant IA OpenCode (diagnostic trottinettes / vélos électriques)
    "opencode_actif": "1",
    "opencode_bin": "",
    "opencode_agent": "plan",
    "opencode_modele": "opencode/big-pickle",
    "opencode_timeout": "240",
    "opencode_internet": "1",
    "auto_maj_pannes": "0",
    "derniere_maj_pannes": "",
}


def _iso(jours: int = 0) -> str:
    return (date.today() + timedelta(days=jours)).isoformat()


def _dt(jours: int, heure: int, minute: int = 0) -> str:
    return datetime.combine(date.today() + timedelta(days=jours), time(heure, minute)).isoformat(timespec="minutes")


def _json(valeur) -> str:
    return json.dumps(valeur, ensure_ascii=False)


def _remplir_compatibilites(conn) -> None:
    """Associe chaque référence de pièce aux modèles compatibles."""
    ids = {
        r["reference"]: r["id"]
        for r in conn.execute("SELECT id, reference FROM pieces").fetchall()
    }
    for reference, modeles in COMPATIBILITES.items():
        piece_id = ids.get(reference)
        if not piece_id:
            continue
        for marque, modele, note in modeles:
            existant = conn.execute(
                "SELECT id FROM compatibilites WHERE piece_id = ? AND marque = ? AND modele = ?",
                (piece_id, marque, modele),
            ).fetchone()
            if existant:
                # Une note personnalisée par le technicien ne doit pas être
                # écrasée à chaque démarrage par le texte de référence.
                conn.execute(
                    "UPDATE compatibilites SET note = ? WHERE id = ? "
                    "AND (note IS NULL OR TRIM(note) = '')",
                    (note or "", existant["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO compatibilites (piece_id, marque, modele, note) VALUES (?,?,?,?)",
                    (piece_id, marque, modele, note or ""),
                )
    # Complète l'illustration des pièces importées avant l'ajout de la colonne.
    for row in conn.execute("SELECT reference, categorie FROM pieces").fetchall():
        conn.execute(
            "UPDATE pieces SET image = ? WHERE reference = ? AND (image IS NULL OR image = '')",
            (IMAGE_PAR_CATEGORIE.get(row["categorie"], "divers.svg"), row["reference"]),
        )


def _remplir_codes_erreur(conn) -> None:
    """Charge la base des codes constructeurs (idempotent)."""
    conn.executemany(
        """INSERT OR IGNORE INTO codes_erreur
           (marque, modele, code, libelle, description, action, gravite, source)
           VALUES (?,?,?,?,?,?,?,?)""",
        CODES_ERREUR,
    )


def remplir(conn) -> None:
    """Insère les données de référence si elles sont absentes."""
    # Paramètres (upsert sans écraser une valeur existante)
    for cle, valeur in PARAMS_DEFAUT.items():
        conn.execute(
            "INSERT OR IGNORE INTO parametres (cle, valeur) VALUES (?, ?)", (cle, valeur)
        )
    # Le nom du logiciel est DiagTrott, mais le nom de l'atelier reste libre.
    # On ne force pas le nom de l'atelier.

    # Base de pannes
    if conn.execute("SELECT COUNT(*) FROM pannes").fetchone()[0] == 0:
        for p in PANNES:
            conn.execute(
                """INSERT INTO pannes
                   (marque, modele, type_panne, titre, symptomes, codes_erreur,
                    causes_probables, procedure_test, solution, pieces_conseillees,
                    difficulte, duree_estimee, cout_estime, tags, source, verifie_le)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    p["marque"], p["modele"], p["type_panne"], p["titre"],
                    p["symptomes"], p["codes_erreur"],
                    _json(p["causes"]), _json(p["procedure"]),
                    p["solution"], p["pieces"], p["difficulte"],
                    p["duree"], p["cout"], p["tags"],
                    SOURCES_PANNES.get(p["marque"], ""), VERIFIE_LE,
                ),
            )

    # Pièces
    if conn.execute("SELECT COUNT(*) FROM pieces").fetchone()[0] == 0:
        for p in PIECES:
            reference, designation, categorie = p[0], p[1], p[2]
            conn.execute(
                """INSERT INTO pieces
                   (reference, designation, categorie, compatibilite, stock, stock_min,
                    prix_achat, prix_vente, emplacement, fournisseur,
                    image, equivalences)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    *p,
                    IMAGE_PAR_CATEGORIE.get(categorie, "divers.svg"),
                    EQUIVALENCES.get(reference, ""),
                ),
            )

    # Compatibilités et codes d'erreur (idempotent : on complète les bases existantes)
    _remplir_compatibilites(conn)
    _remplir_codes_erreur(conn)

    # Jeu de démonstration
    if conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0] > 0:
        return

    clients = [
        ("Martin", "Julie", "", "julie.martin@example.fr", "06 12 34 56 78",
         "5 rue des Lilas", "75011", "Paris", "Cliente régulière, préfère être prévenue par SMS."),
        ("Benali", "Karim", "", "karim.benali@example.fr", "06 98 76 54 32",
         "18 avenue du Parc", "93100", "Montreuil", ""),
        ("Lefèvre", "Sophie", "Scoot'Express", "contact@scoot-express.example",
         "01 44 55 66 77", "3 rue de l'Atelier", "75020", "Paris",
         "Flotte de 5 trottinettes, facturation entreprise."),
    ]
    ids_clients = []
    for c in clients:
        cur = conn.execute(
            """INSERT INTO clients (nom, prenom, societe, email, telephone,
                                    adresse, code_postal, ville, notes)
               VALUES (?,?,?,?,?,?,?,?,?)""", c,
        )
        ids_clients.append(cur.lastrowid)

    vehicules = [
        (ids_clients[0], "Xiaomi", "M365", "Trottinette", "XM-M365-2021-8842", "", 2021,
         "Noir", 3400, 36.0, "Pneus neufs, frein réglé."),
        (ids_clients[1], "Ninebot", "Max G30", "Trottinette", "NB-G30-2022-1197", "", 2022,
         "Gris", 5200, 36.0, ""),
        (ids_clients[2], "Niu", "KQi3 Pro", "Trottinette", "NIU-KQI3-2023-0451", "", 2023,
         "Blanc", 1800, 48.0, "Véhicule de flotte n°3."),
    ]
    ids_vehicules = []
    for v in vehicules:
        cur = conn.execute(
            """INSERT INTO vehicules (client_id, marque, modele, type_engin, numero_serie,
                                      immatriculation, annee, couleur, kilometrage,
                                      tension_batterie, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""", v,
        )
        ids_vehicules.append(cur.lastrowid)

    ordres = [
        ("OR-2026-0001", ids_clients[0], ids_vehicules[0], "En cours", "Normale",
         _iso(-2), _iso(1), None,
         "Autonomie très faible et coupure en montée.", "", "", "Nao",
         45.0, 0.0),
        ("OR-2026-0002", ids_clients[1], ids_vehicules[1], "En attente pièce", "Haute",
         _iso(-1), _iso(3), None,
         "Bruit de roulement à l'avant, vibration au-delà de 20 km/h.", "", "", "Nao",
         30.0, 0.0),
        ("OR-2026-0003", ids_clients[2], ids_vehicules[2], "Terminé", "Normale",
         _iso(-7), _iso(-4), _iso(-4),
         "Frein arrière mou, course du levier excessive.",
         "Plaquettes usées et câble détendu.",
         "Remplacement des plaquettes, réglage du câble, essai de freinage.",
         "Nao", 35.0, 0.0),
    ]
    ids_ordres = []
    for o in ordres:
        cur = conn.execute(
            """INSERT INTO ordres (numero, client_id, vehicule_id, statut, priorite,
                                   date_reception, date_prevue, date_cloture, symptomes,
                                   diagnostic, travaux, technicien, main_oeuvre_ht, remise)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", o,
        )
        ids_ordres.append(cur.lastrowid)

    # Pièces utilisées sur l'ordre terminé
    conn.execute(
        "INSERT INTO ordre_pieces (ordre_id, piece_id, quantite, prix_unitaire) "
        "SELECT ?, id, 1, prix_vente FROM pieces WHERE reference = 'PLAQ-FREIN'",
        (ids_ordres[2],),
    )
    conn.execute(
        "INSERT INTO ordre_pieces (ordre_id, piece_id, quantite, prix_unitaire) "
        "SELECT ?, id, 1, prix_vente FROM pieces WHERE reference = 'CABLE-FREIN'",
        (ids_ordres[2],),
    )
    conn.execute(
        "UPDATE pieces SET stock = stock - 1 WHERE reference IN ('PLAQ-FREIN', 'CABLE-FREIN')"
    )
    conn.execute(
        "INSERT INTO mouvements_stock (piece_id, type, quantite, motif, ordre_id) "
        "SELECT id, 'Sortie', -1, 'Ordre OR-2026-0003', ? FROM pieces WHERE reference = 'PLAQ-FREIN'",
        (ids_ordres[2],),
    )
    conn.execute(
        "INSERT INTO interventions (ordre_id, date, description, duree_min, technicien) "
        "VALUES (?, ?, 'Dépose de la roue arrière et remplacement des plaquettes', 45, 'Nao')",
        (ids_ordres[2], _iso(-5)),
    )
    conn.execute(
        "INSERT INTO interventions (ordre_id, date, description, duree_min, technicien) "
        "VALUES (?, ?, 'Réglage du câble de frein et essai routier', 20, 'Nao')",
        (ids_ordres[2], _iso(-4)),
    )

    # Devis et facture de démonstration
    doc_devis = conn.execute(
        """INSERT INTO documents (numero, type, ordre_id, client_id, date, echeance,
                                  statut, tva, remise, notes)
           VALUES ('DEV-2026-0001', 'devis', ?, ?, ?, ?, 'Accepté', 20, 0, ?)""",
        (ids_ordres[2], ids_clients[2], _iso(-6), _iso(24), PARAMS_DEFAUT["mentions_devis"]),
    ).lastrowid
    conn.executemany(
        "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
        "VALUES (?,?,?,?,?)",
        [
            (doc_devis, "Main d'œuvre - remplacement plaquettes et réglage frein", 1, 35.0, 20),
            (doc_devis, "Plaquettes de frein à disque", 1, 12.0, 20),
            (doc_devis, "Câble de frein universel", 1, 7.0, 20),
        ],
    )
    doc_fact = conn.execute(
        """INSERT INTO documents (numero, type, ordre_id, client_id, date, echeance,
                                  statut, tva, remise, notes, origine_id)
           VALUES ('FAC-2026-0001', 'facture', ?, ?, ?, ?, 'Payée', 20, 0, ?, ?)""",
        (ids_ordres[2], ids_clients[2], _iso(-4), _iso(-4),
         PARAMS_DEFAUT["mentions_facture"], doc_devis),
    ).lastrowid
    conn.execute(
        "INSERT INTO document_lignes (document_id, designation, quantite, prix_unitaire, tva) "
        "SELECT ?, designation, quantite, prix_unitaire, tva FROM document_lignes WHERE document_id = ?",
        (doc_fact, doc_devis),
    )

    # Rendez-vous
    conn.executemany(
        """INSERT INTO rendez_vous (client_id, vehicule_id, debut, duree_min, motif, statut, notes)
           VALUES (?,?,?,?,?,?,?)""",
        [
            (ids_clients[0], ids_vehicules[0], _dt(0, 14, 0), 30,
             "Point sur l'autonomie", "Prévu", "Rapporter le chargeur."),
            (ids_clients[1], ids_vehicules[1], _dt(2, 9, 30), 60,
             "Remplacement roulements", "Prévu", ""),
            (ids_clients[2], ids_vehicules[2], _dt(4, 11, 0), 45,
             "Contrôle de sécurité flotte", "Prévu", "Véhicule n°3."),
        ],
    )

    # Un diagnostic déjà enregistré
    conn.execute(
        """INSERT INTO diagnostics (ordre_id, vehicule_id, panne_id, marque, modele,
                                    type_panne, reponses, resultat)
           SELECT ?, ?, id, 'Xiaomi', 'M365', 'Batterie / BMS', ?, ?
           FROM pannes WHERE marque = 'Xiaomi' AND modele = 'M365'
             AND type_panne = 'Batterie / BMS' LIMIT 1""",
        (
            ids_ordres[0], ids_vehicules[0],
            _json([{"test": "Tension pack", "reponse": "Oui", "valeur": "41,6 V"}]),
            "Pack déséquilibré, rééquilibrage à prévoir.",
        ),
    )
