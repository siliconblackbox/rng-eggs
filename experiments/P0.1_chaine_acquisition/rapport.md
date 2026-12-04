# Rapport — P0.1 : Chaîne d'acquisition USB-6210, vérification croisée et plancher de bruit

| Champ | Valeur |
|---|---|
| Identifiant | P0.1 |
| Protocole | [`protocole.md`](protocole.md) v1.1 — commit `b928c32` (v1.0 : `e665c0b`) |
| Session | `20261201-164337` — 2026-12-01, 16 h 43 à 18 h 45 (UTC−5) |
| Données | Commit « P0.1 : données de la session 20261201-164337 et rapport » (fiches, SHA256SUMS, CSV, journal) ; échantillons bruts `.bin` hors de Git (voir § 4) |
| Logiciel d'acquisition | `software/acquisition/p01_acquisition.py` — commit `e62626f` (dépôt propre) |
| Logiciel d'analyse | `software/analysis/p01_analyse.py` — commit `3b60576` |
| Verdict | **Conforme** (critères C1 à C8 respectés) |

## 1. Résumé

La chaîne d'acquisition NI USB-6210 + poste `daq-win11` a été caractérisée entrée en
court-circuit (partie A), pendant une heure (partie B) et contre le multimètre SDM3045X
sur 15 points de tension continue (partie C). Les huit critères fixés avant la mesure sont
respectés avec une marge d'au moins un facteur 2,8. Dans la bande 1–34 kHz, le plancher de
bruit vaut 8,9 µV eff. sur la gamme ±0,2 V (densité ≈ 47 nV/√Hz, blanche, sans raie) ; le
décalage est de +3,2 µV et dérive de moins de 3 µV en une heure ; l'écart avec le SDM3045X
ne dépasse pas 0,040 %. La chaîne n'est le maillon limitant d'aucune mesure prévue en
phase 1. Une raie à 28,9 Hz (≈ 4,8 µV eff.), hors bande, est relevée en analyse
exploratoire ; son origine reste à identifier.

## 2. Écarts au protocole

| Écart | Raison | Impact estimé sur le résultat |
|---|---|---|
| Photos du montage (§ 4, § 8) prises mais pas encore versées dans `figures/` | Transfert depuis le téléphone en cours | Aucun sur les mesures |
| Stockage des `.bin` : le protocole (§ 8) laissait le choix entre Git LFS et une archive externe | Décision du 2026-12-01 : Google Drive pour le travail courant, Zenodo à la publication ([`gestion_donnees.md`](../../docs/procedures/gestion_donnees.md)) | Aucun ; l'intégrité est garantie par les SHA-256 versionnés |
| Fichier `*_ambiance.csv` : la colonne « source » contient des virgules non échappées (défaut du script, corrigé au commit `09f115f`) | Défaut de format | Aucun : seules les deux premières colonnes (horodatage, température) sont utilisées ; le fichier brut n'est pas modifié |

Aucun écart dans l'exécution des étapes 1 à 11 : toutes les parties ont été réalisées,
dans l'ordre et avec les réglages prévus. Un essai à blanc (`--essai`, durées réduites,
hors données) a précédé la session.

## 3. Conditions de la mesure

- **Instruments** (relevés par le script) : NI USB-6210 SN 013271B1 (`Dev1`) ; SPD3303X-E
  SPD3XIED5R8322, micrologiciel 1.01.01.02.07R2 ; SDM3045X SDM34FBX5R1459, micrologiciel
  5.01.01.06R1 ; InterfaceKit Phidget 1018 SN 317239, voie 0, sonde 1124.
- **Auto-étalonnage** de la 6210 : 2026-12-01 16 h 37, carte à 32,4 °C. Étalonnage externe :
  2008-01-15 (échu).
- **Températures** : carte 6210 de 32,6 °C (début) à 32,0 °C (fin) ; ambiance (sonde 1124)
  de 23,0 °C à 22,0 °C ; relevé manuel 23,0 °C → 22,7 °C. La pièce s'est refroidie en
  soirée.
- **Témoins** : début et fin de session, configuration en court-circuit, ±0,2 V, 10 s.

## 4. Données

Les 21 fichiers `.bin` (≈ 108 Mo) sont conservés hors de Git (Google Drive,
`Conscience_globale/donnees_brutes/P0.1_chaine_acquisition/20261201-164337/`) ; leurs
empreintes sont dans [`data/raw/20261201-164337_P0.1_SHA256SUMS`](data/raw/20261201-164337_P0.1_SHA256SUMS)
et dans la fiche `.meta.yaml` de chacun. Le script d'analyse vérifie chaque empreinte au
chargement.

| Fichiers | Contenu | Taille |
|---|---|---|
| `*_temoin-debut_0p2V_01.bin`, `*_temoin-fin_0p2V_01.bin` | Témoins, 10 s à 100 kS/s | 2 × 2 Mo |
| `*_A_0p2V_01.bin`, `*_A_1V_01.bin`, `*_A_10V_01.bin` | Partie A, 60 s à 100 kS/s | 3 × 12 Mo |
| `*_B_0p2V_01.bin` | Partie B, 3600 s à 10 kS/s | 72 Mo |
| `*_C_<gamme>_<point>.bin` (15) | Partie C, 1 s à 10 kS/s | 15 × 20 ko |
| `*_C_resume.csv`, `*_ambiance.csv`, `*_session.yaml` | Lectures du SDM, ambiance, journal | — |

Résultats complets : [`data/processed/P0.1_20261201-164337_resultats.yaml`](data/processed/P0.1_20261201-164337_resultats.yaml).

## 5. Résultats

### 5.1 Analyse pré-enregistrée

| # | Critère | Seuil | Mesuré | Respecté ? |
|---|---|---|---|---|
| C1 | Décalage, A ±0,2 V | ≤ 100 µV | +3,2 µV | Oui |
| C2 | Bruit 1–34 kHz, A ±0,2 V | ≤ 30 µV eff. | 8,94 µV eff. | Oui |
| C3 | Bruit 1–34 kHz, A ±1 V | ≤ 60 µV eff. | 21,1 µV eff. | Oui |
| C4 | Puissance des raies / puissance de bande, A ±0,2 V | ≤ 10 % | 0 % (aucune raie) | Oui |
| C5 | Coefficient de variation du RMS (blocs de 10 s), B | ≤ 5 % | 0,25 % | Oui |
| C6 | Dérive du décalage (blocs de 60 s), B | ≤ 20 µV | 2,9 µV | Oui |
| C7 | \|6210 − SDM\|, C | ≤ 0,2 % + 2 LSB | ≤ 0,040 % (15/15 points) | Oui |
| C8 | Résidus de la droite 6210 = f(SDM), C | ≤ 3 LSB | 0,29 LSB (±1 V) ; 0,14 LSB (±10 V) | Oui |

**Partie A — plancher de bruit (entrée en court-circuit)**

| Gamme | Moyenne | Écart-type (0–50 kHz) | RMS 1–34 kHz | LSB nominal |
|---|---|---|---|---|
| ±0,2 V | +3,2 µV | 12,1 µV | 8,94 µV | 6,10 µV |
| ±1 V | +0,1 µV | 26,5 µV | 21,1 µV | 30,5 µV |
| ±10 V | −36,5 µV | 229,8 µV | 185,4 µV | 305 µV |

![Densité spectrale, partie A](figures/P0.1_20261201-164337_dsp_A.png)

*Figure 1 — Densité spectrale de bruit (Welch, Hann, 2¹⁶ points, recouvrement 50 %,
résolution 1,5 Hz), entrée en court-circuit, trois gammes. Zone grise : bande 1–34 kHz.*

Dans la bande, la densité est plate (≈ 47 nV/√Hz à ±0,2 V). Sur les gammes ±1 V et ±10 V,
le niveau plus élevé correspond au bruit de quantification du convertisseur, dont le pas
est 5 et 50 fois plus grand. Aucun pic ne dépasse la médiane locale de plus de 20 dB dans
la bande ; quelques pics plus faibles apparaissent vers 25, 28 et 40 kHz.

**Témoins.** Début : +2,9 µV, 8,95 µV eff. (1–34 kHz). Fin : +2,2 µV, 9,08 µV eff.
Différence fin − début : −0,7 µV et +0,13 µV eff.

**Partie B — stabilité sur 1 h (±0,2 V, 10 kS/s)**

![Stabilité, partie B](figures/P0.1_20261201-164337_stabilite_B.png)

*Figure 2 — En haut : RMS par bloc de 10 s. En bas : moyenne par bloc de 60 s et
température ambiante (sonde 1124).*

RMS moyen 12,03 µV (bande 0–5 kHz), coefficient de variation 0,25 % ; moyennes par minute
comprises entre +2,4 et +5,2 µV. La température ambiante a baissé de 23,0 à 22,4 °C
pendant la partie B, sans corrélation apparente avec la moyenne.

**Partie C — vérification croisée avec le SDM3045X**

![Vérification croisée, partie C](figures/P0.1_20261201-164337_verification_C.png)

*Figure 3 — Écart relatif 6210 − SDM3045X pour les 15 points (montée puis descente).*

| Gamme de la 6210 | Pente (6210 / SDM) | Erreur de gain | Ordonnée à l'origine | Résidu max |
|---|---|---|---|---|
| ±1 V | 1,000 111 | +0,011 % | −4,2 µV | 9,0 µV (0,29 LSB) |
| ±10 V | 1,000 402 | +0,040 % | −68,9 µV | 41,7 µV (0,14 LSB) |

Les écarts à la montée et à la descente concordent (par exemple +60 et +50 µV à 0,5 V),
ce qui exclut une dérive ou une hystérésis notable pendant la partie C. Sur la gamme
±0,2 V, les écarts (−0,6 à +32,6 µV) sont dominés par le décalage et le bruit de la source.

### 5.2 Analyses exploratoires

Ces résultats ne font pas partie du verdict.

- **Raie à 28,9 Hz.** Une raie d'environ 4,8 µV eff. apparaît à 28,9 Hz, avec une
  harmonique à 86,7 Hz, avec la même amplitude sur les trois gammes : il s'agit d'un
  signal présent à l'entrée et non d'un artefact du convertisseur. Elle représente
  l'essentiel du bruit sous 1 kHz (RMS 0,5 Hz–1 kHz : 5,1 µV à ±0,2 V) et explique
  l'autocorrélation d'environ 0,165, presque constante aux décalages de 1 à 10
  échantillons. Elle se situe hors de la bande utile de RNG-01.
  *Diagnostic complémentaire du 2026-12-04* (`software/acquisition/diag_spectre.py`, 10 s
  à 100 kS/s sur `ai0`, ±0,2 V, entrée en court-circuit ; 5 essais, résultats dans
  `essais/diag_spectre.csv`, non versionné) : la raie ne change pas quand on éteint
  l'ampoule DEL au-dessus du montage, quand on éloigne la 6210 des blocs d'alimentation
  TP-Link, ni quand on remplace le câble USB. Son amplitude croît régulièrement avec le
  temps depuis la mise sous tension (2,83 → 4,01 µV en 12 min), en même temps que le
  décalage (−25,4 → −11,9 µV) et que la fréquence de deux pics de découpage
  (≈ 26,2 → 27,6 kHz et ≈ 37,7 → 39,1 kHz), vers la valeur mesurée en session après
  30 min de mise sous tension (4,8 µV). Interprétation retenue : une source liée à la
  carte ou à son alimentation, dépendant de sa mise en température, et non à
  l'environnement. La recherche est arrêtée.
- **Distribution** (A, ±0,2 V) : asymétrie −0,023, aplatissement en excès +0,047 ; les
  14 codes du convertisseur entre le minimum et le maximum sont tous présents.
- **Pas réel après étalonnage** : 6,58 µV sur la gamme ±0,2 V (pas nominal 6,10 µV). La
  gamme effective est un peu plus large que ±0,2 V.
- **Bruit de l'alimentation SPD3303X-E** : en partie C, l'écart-type passe à 70–83 µV
  (bande 0–5 kHz, gammes ±0,2 et ±1 V), contre 12 µV en court-circuit, soit environ
  75 µV eff. attribuables à la sortie du SPD.

![Histogramme, exploratoire](figures/P0.1_20261201-164337_histogramme_A0p2V_exploratoire.png)

*Figure 4 — Histogramme des échantillons, partie A, ±0,2 V : une barre par code du
convertisseur.*

## 6. Discussion

Le plancher de la chaîne (8,9 µV eff. dans 1–34 kHz) est environ onze fois plus faible
que le bruit propre attendu du premier étage de RNG-01 (≈ 100 µV eff.) ; ajouté en
quadrature, il le biaise d'environ +0,4 %. Pour la source d'avalanche (quelques mV eff.),
l'effet est négligeable. La stabilité sur une heure (CV 0,25 %, dérive < 3 µV) permet des
acquisitions longues sans correction.

L'erreur de gain diffère d'une gamme à l'autre (+0,011 % à ±1 V, +0,040 % à ±10 V). Les
points des deux groupes ont été lus par le SDM3045X sur la même gamme (6 V) ; la
différence est donc attribuable à la 6210. L'auto-étalonnage n'a pas corrigé cet écart. Il est
sans conséquence pour les mesures de bruit : une erreur de gain de 0,04 % décale un RMS de
0,04 %.

Par rapport aux observations préliminaires du protocole (§ 12, avant auto-étalonnage), le
décalage est passé d'environ +20 µV à +3 µV.

## 7. Limites

- La partie C établit une **concordance** avec le SDM3045X, pas une exactitude absolue :
  aucune référence traçable n'a été utilisée, et l'étalonnage externe de la 6210 est échu.
- L'entrée en court-circuit est à **impédance nulle** ; le comportement avec une source à
  haute impédance sera vérifié avec le tampon LMC6482 lors de J1.1.
- La partie B, à 10 kS/s, ne couvre que 0–5 kHz.
- Une seule session ; les résultats valent pour cet exemplaire de la carte, à cette date et
  dans cet environnement.
- L'origine exacte de la raie à 28,9 Hz n'est pas identifiée ; les causes extérieures
  testées sont écartées (§ 5.2).

## 8. Suite

- Chaîne d'acquisition **validée** pour la phase 1. La partie A, en version courte
  (±0,2 V, 60 s), servira de témoin en début de chaque campagne.
- Raie à 28,9 Hz : recherche close (§ 5.2). Respecter les 30 min de mise sous tension
  avant toute mesure, comme le prévoient les protocoles.
- Tenir compte du bruit du SPD3303X-E (≈ 75 µV eff.) pour l'alimentation de RNG-01.
- P0.2 : comparaison des capteurs de température (point de glace, PT100 de référence).
- Verser les photos du montage dans `figures/`.
