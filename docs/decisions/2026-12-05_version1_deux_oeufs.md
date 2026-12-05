# Décision — Version 1 : deux œufs côte à côte (5 décembre 2026)

## Décision

- **Deux œufs presque identiques**, chacun sur son breadboard : œuf A avec source 2N3904,
  œuf B avec source Zener. La source est la seule différence de conception.
- La **tension de la Zener** sera choisie au banc (6,8 V ou plus, parmi 1N4736A–1N4740A).
- Chaque œuf a son **W5500-EVB-Pico2** sur le réseau filaire, une **microSD** (tampon et repli)
  et un **LM35** près de la source, branché du côté numérique (covariable de température).
- **Alimentations séparées** : 12 V analogique par œuf (sorties CH1 et CH2 du SPD3303X-E,
  isolées entre elles) ; un adaptateur USB par Pico. Aucun rail commun.
- **Horodatage** : serveur NTP local unique (Pi 3B + shield Adafruit Ultimate GPS, PPS).
- **Collecte** : récupération des fichiers à heure fixe par une machine du labo
  (daq-win11 ou conteneur sur pve-bureau), puis analyse.
- Pas de CD4053 : un cavalier (JP1) choisit la source ou la masse (témoin).
- Télémétrie MCP3424 : reportée à la version 2 (exige une isolation I²C).

## Remplace

- Plan du 5 décembre (matin) : « version 1 sans Zener, Zener en version 2 ». La Zener entre
  en version 1 comme source de l'œuf B, conformément à la décision du 2 décembre
  (sources mixtes, deux types au plus).

## Justification

- Deux types de source dès le départ permettent de comparer les types (comparaisons
  pré-enregistrées) sans retarder la collecte.
- Les deux œufs côte à côte forment la phase groupée prévue le 2 décembre : elle mesure la
  corrélation due aux facteurs communs avant la dispersion dans les pièces.
- Les alimentations séparées et l'absence de rail commun évitent de créer une corrélation
  par le circuit.

## Références

- Schéma : `hardware/rng-egg/` (révision 0.1).
- Procédure de mise en service : `docs/procedures/RNG-01_procedure_mise_en_service_breadboard.md`.
