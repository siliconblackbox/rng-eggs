# RNG-01 — Séance 2 : feuille de banc (étapes 4 et 5)

Référence : procédure de mise en service, étapes 4 et 5 ; schéma page 2 (U1B, C3, R3, R4, RV1, C4, TP2).
Version 1 : source SRC_A seulement (l'étape 5.5, Zener, est reportée à la version 2).
Durée visée : 2 h.

## Valeurs attendues (calculées à partir du schéma)

| Grandeur | Valeur |
| --- | --- |
| Gain étage 1 | R2/R1 = 220 k / 4,7 k = 46,8 (33,4 dB), inverseur |
| Gain étage 2 | (R4 + RV1)/R3 : 2,13 (RV1 = 0) à 49,1 (RV1 = 220 k) |
| Gain total | 100 (40,0 dB) à 2 300 (67,2 dB) |
| Passe-haut, chaque étage | 1/(2π·4,7 k·33 nF) = 1,03 kHz ; deux étages en cascade : −3 dB vers 1,6 kHz |
| Passe-bas étage 1 | 1/(2π·220 k·22 pF) = 32,9 kHz |
| Passe-bas étage 2 | 1/(2π·(10 k + RV1)·22 pF) : 723 kHz (RV1 = 0) à 31,5 kHz (RV1 max) |
| Bande totale, RV1 max | −3 dB vers 1,6 kHz et vers 21 kHz (deux pôles ≈ 32 kHz) |
| Gain de l'étage 2 pour 1 V eff. à TP2 | G2 = 1 000 mV / Stdev(TP1 avec la source) |
| RV1 correspondante | RV1 = 4,7 k·G2 − 10 k |

Si Stdev(TP1 avec la source) < 20 mV, 1 V eff. à TP2 est hors d'atteinte (G2 max = 49) : on
note le maximum obtenu et on en discute avant l'étape 6.

## Préparation (10 min)

- [ ] RV1 (3296, 220 k) préréglé **hors circuit** au SDM : ≈ 0 Ω entre le curseur et la borne côté R4. Noter le sens de rotation qui augmente la résistance.
- [ ] Diviseur 100:1 pour le Bode : 10 kΩ en série depuis W1, 100 Ω vers GND (1/101).
- [ ] Condensateur de liaison 1 µF (film ou céramique) en série sur l'entrée 2 du AD2 (le AD2 est couplé en continu ; TP2 est à 6 V). Attendre ≈ 5 s après le branchement.
- [ ] Masse du AD2 et des sondes sur **GND** seulement.

## Étape 4 — Étage 2, entrée à la masse (C1 → GND)

| # | Mesure | Attendu | Mesuré |
| --- | --- | --- | --- |
| 4.0 | Courant total après montage | ≈ 8 à 10 mA (inchangé) | |
| 4.1 | DC à TP2 (SDM) | VREF ± 50 mV | |
| 4.1b | Oscillation à TP2, RV1 min puis max (limite 20 MHz désactivée) | aucune | |
| 4.2a | Bode chaîne complète, RV1 min (AD2, W1 = 100 mV, 100 Hz à 200 kHz) | ≈ 40 dB (lecture ≈ 0 dB si C1 = W1 avant le diviseur) | |
| 4.2b | Bode, RV1 max | ≈ 67 dB (lecture ≈ 27 dB), −3 dB vers 1,6 et 21 kHz | |

Bode : C1 débranché de GND et relié à la sortie du diviseur ; canal 1 sur W1 (avant le
diviseur), canal 2 sur TP2 par le condensateur de liaison. Exporter les deux courbes en CSV.

## Étape 5 — Source branchée (C1 → SRC_A), réglage du gain

Ordre modifié : on règle le gain d'abord, puis on mesure le plancher (4.3) à la même position
de RV1, parce que la « position de travail visée » n'est connue qu'après 5.1.

Oscilloscope : CH1 sur TP1, CH2 sur TP2, couplage AC, mode Normal, **limite 20 MHz activée**
pour les mesures Stdev, base de temps ≈ 1 ms/div, statistiques des mesures activées
(moyenne de Stdev, jamais le mode d'acquisition Average).

| # | Mesure | Attendu | Mesuré |
| --- | --- | --- | --- |
| 5.1 | Stdev TP1 | (valeur de la séance 1) | |
| 5.1 | Monter RV1 jusqu'à Stdev TP2 ≈ 1 V | ≈ 1 V | |
| 5.1 | G2 = Stdev TP2 / Stdev TP1 ; gain total = 46,8 × G2 | | |
| 5.1 | Nombre de tours de RV1 depuis le minimum | | |
| 5.1 | Crêtes à TP2 en couplage DC (Max / Min) | à l'intérieur de 1,5 à 10,5 V, sans écrêtage | |
| 4.3 | **Plancher** : C1 → GND, même RV1 ; Stdev TP2 | | |
| 4.3b | Bruit propre de l'oscillo : pointe de la sonde sur sa propre masse, mêmes réglages | | |
| 5.2 | Rapport Stdev TP2 (source) / Stdev TP2 (plancher) | ≥ 10 | |
| 5.3 | Spectre AD2 à TP2, source puis plancher (0 à 100 kHz, gamme 5 V) | plateau ≈ plat de 1,6 à ≈ 30 kHz ; aucune raie dominante | |
| 5.4 | Histogramme (capture de TP2 en CSV, source) | gaussien, symétrique, non tronqué | |

## Fichiers à enregistrer (sur daq-win11)

Dossier : `journal/RNG-01/donnees/<date>_seance2/`

- `bode_RV1min.csv`, `bode_RV1max.csv`
- `spectre_source.csv`, `spectre_plancher.csv`
- `capture_TP2_source.csv` (le plus long tampon possible du AD2)
- photos : `hardware/rng-01/photos/<date>_seance2_*.jpg`

## Conditions à noter

Date, heures, température ambiante, CH1, R_bias A, position de RV1, sonde x1/x10,
toute anomalie (appareils allumés près du montage, éclairage).
