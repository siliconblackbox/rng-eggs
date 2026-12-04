# Protocole — P0.2 : Comparaison et correction des capteurs de température

> **Règle :** ce protocole est rédigé et **gelé par un commit** avant toute mesure.
> Toute modification après le gel est consignée dans la section « Révisions »
> et justifiée dans le rapport (section « Écarts au protocole »).

| Champ | Valeur |
|---|---|
| Identifiant | P0.2 |
| Version | 1.1 |
| Auteur | Steve Beaulieu, ing. |
| Date de rédaction | 2026-12-02, révisé le 2026-12-03 |
| Commit de gel | *(à remplir)* |
| Dossier de l'expérience | `experiments/P0.2_capteurs_temperature/` |
| Prérequis | P0.1 conforme ; poste `daq-win11` avec USB-6210, Phidget 1018 + 1124, SDM3045X et SPD3303X-E joignables |

## 1. Objectif

Établir, pour chaque capteur de température du projet, sa **correction** (décalage et
pente) par rapport à une **référence vérifiée au point de glace**, afin que les mesures de
température des expériences suivantes (J1.1 et après) soient exprimées dans une échelle
commune et documentée. Accessoirement : vérifier l'authenticité des LM35DZ et mesurer le
paramètre B réel des NTC.

Capteurs concernés :

| Capteur | Nombre | Repères | Lecture |
|---|---|---|---|
| PT100 à 3 fils (rouge / rouge / blanc), origine et classe inconnues | 4 candidates ; une seule servira de référence | G1, G2 (câble gris) ; B1, B2 (câble blanc) | SDM3045X, résistance (Ω) |
| LM35DZ (RobotShop RB-Oel-83, marquage National Semiconductor) | 3 | L1, L2, L3 | USB-6210 |
| NTC 10 kΩ à 25 °C, B nominal 3435 **ou** 3470 (lot non identifié) | 3 | N1, N2, N3 | USB-6210 (pont diviseur, ratiométrique) |
| Phidget 1124 | 1 | P1 | InterfaceKit 1018 |
| Capteur interne de la USB-6210 | 1 | — | DAQmx (relevé seulement : il mesure la carte, pas l'ambiance) |

Les repères sont inscrits sur chaque capteur (ruban) avant la session.

**Identification préliminaire des PT100** (Fluke, 2 fils, ambiante, 2026-12-03, avant le gel) :

| Sonde | R rouge–rouge | R rouge–blanc | R rouge–blanc − R rouge–rouge | T équivalente |
|---|---|---|---|---|
| G1 | 4,0 Ω | 112,7 Ω | 108,7 Ω | ≈ 22,6 °C |
| G2 | 4,1 Ω | 112,8 Ω | 108,7 Ω | ≈ 22,6 °C |
| B2 | 8,2 Ω | 117,0 Ω | 108,8 Ω | ≈ 22,9 °C |
| B1 | 30 Ω | 140 Ω | 110 Ω | ≈ 26 °C — **suspecte** (fils ou connexion anormaux) |

Les quatre sont des PT100 (et non des PT1000 ni des thermocouples). B1 passe quand même
au point de glace, mais elle ne peut devenir référence que si sa résistance de fils est
expliquée et stable.

Hors du périmètre de cette version : capteurs I²C (SHT35, DPS310, BME688), qui demandent un
hôte supplémentaire ; les 2 sondes NTC à 2 fils (noir / blanc) des bacs d'automatisation,
qui ne servent pas aux œufs. Ils feront l'objet d'une révision ou d'un P0.2b.

## 2. Question et hypothèses

- **Question :** quels sont le décalage et la pente de chaque capteur par rapport à la
  référence, et ces corrections ramènent-elles tous les capteurs à moins de 0,1 °C les uns
  des autres sur la plage ≈ 8–38 °C ?
- **H0 :** chaque capteur suit la référence selon une droite T_capteur = a·T_réf + b, avec
  des résidus faibles ; les LM35DZ et la 1124 respectent leurs tolérances de fabricant.
- **H1 :** au moins un capteur sort de sa tolérance, présente une pente anormale (LM35
  contrefait, NTC hors spécification) ou des résidus trop grands pour une correction
  linéaire.

## 3. Critères d'acceptation (fixés avant la mesure)

| # | Grandeur | Seuil | Méthode |
|---|---|---|---|
| C1 | Stabilité du bain de glace | Écart-type de T_PT100 sur la fenêtre de 5 min ≤ 0,02 °C | Partie A |
| C2 | Écart de la PT100 au point de glace (fils compensés, avant correction ΔR₀) | \|T_PT100 − 0 °C\| ≤ 1,0 °C | Partie A, conversion IEC 60751. Au-delà : sonde ou câblage suspect |
| C3 | Pente de chaque LM35DZ | 10,0 mV/°C ± 2 % | Partie B, droite V_LM35 = f(T_réf) sur les paliers |
| C4 | Décalage de chaque LM35DZ à 20 °C | ≤ ±1,5 °C | Partie B |
| C5 | Écart de la Phidget 1124 | ≤ ±2,0 °C sur chaque palier | Partie B |
| C6 | B réel de chaque NTC | 3435 ± 3 % (accepte les deux lots possibles) | Parties A et B : point de glace + paliers |
| C7 | Qualité de la correction | Résidus (après correction) ≤ 0,10 °C eff. pour chaque capteur, sur l'ensemble des paliers | Partie B |
| C8 | Stabilité de chaque palier | Dérive de T_réf ≤ 0,03 °C/min sur la fenêtre de 5 min | Partie B |

C1 et C2 conditionnent la validité de la référence : s'ils ne sont pas respectés, la partie B
n'est pas analysée et la session est reprise. C8 conditionne la validité de chaque palier :
un palier qui échoue est repris (§ 8) ou exclu de l'ajustement, et l'exclusion est signalée.
C3 à C7 qualifient chaque capteur individuellement : un capteur qui échoue est **déclassé**
(non utilisé dans les expériences), sans invalider les autres.

## 4. Montage

### 4.1 Référence : PT100 à 3 fils sur le SDM3045X (pseudo-4 fils)

Le SDM3045X n'a pas de mode 3 fils. On utilise le mode **« 4W Ω »**, gamme fixe **600 Ω**,
vitesse lente, câblé ainsi :

| Borne du SDM | Fil de la sonde |
|---|---|
| HI **et** HI Sense (reliées ensemble à la sonde) | **blanc** |
| LO | **rouge A** |
| LO Sense | **rouge B** |

Le courant passe par le fil blanc et le rouge A ; le rouge B, sans courant, ramène la tension
du bas de l'élément. La valeur lue vaut **R_lue = R_PT100 + R_blanc**.

**Compensation des fils :** on mesure la boucle rouge A – rouge B en 4W (HI + HI Sense sur
rouge A, LO + LO Sense sur rouge B) : R_rr. Elle est mesurée juste avant chaque branchement
en pseudo-4 fils (étapes 6a et 7b) et, pour la référence, une dernière fois à la fin de la
partie B (étape 10), une fois qu'il n'y a plus rien à enregistrer.
En supposant les trois fils identiques, R_PT100 = R_lue − R_rr / 2.

Les fils ne sont **jamais** changés ni débranchés entre les parties A et B pour la sonde de
référence : la correction au point de glace (ΔR₀) absorbe aussi toute dissymétrie
résiduelle entre les fils.

Conversion à l'analyse : IEC 60751 (Callendar–Van Dusen, α = 0,003 85), puis correction
au point de glace.

### 4.2 Capteurs sur la USB-6210 (mesures différentielles)

Alimentation des capteurs : **SPD3303X-E, CH3 réglé à 5 V**, sortie flottante ; son **−**
est le **commun des capteurs** et est relié à **AI GND (borne 28)**, en un seul point.

| Voie | Bornes (+ / −) | Capteur | Gamme |
|---|---|---|---|
| `ai0` | 15 / 16 | **Témoin** : court-circuit 15–16, 16 relié à 28 | ±0,2 V |
| `ai1` | 17 / 18 | L1 : sortie → 17 ; commun → 18 | ±1 V |
| `ai2` | 19 / 20 | L2 | ±1 V |
| `ai3` | 21 / 22 | L3 | ±1 V |
| `ai4` | 24 / 25 | N1 : point milieu du pont → 24 ; commun → 25 | ±5 V |
| `ai5` | 26 / 27 | N2 | ±5 V |
| `ai6` | 29 / 30 | Rail +5 V du SPD CH3 → 29 ; commun → 30 | ±10 V |
| `ai7` | 31 / 32 | N3 | ±5 V |

Toutes les bornes « − » (18, 20, 22, 25, 27, 30, 32) vont au **commun**, lui-même relié à la
borne **28 (AI GND)**. Bornes 9, 13 (D GND) et 23 (AI SENSE) : non utilisées.

**LM35DZ** (brochage TO-92, face plate vers soi, pattes en bas : +Vs, Vout, GND) :
- +Vs → +5 V ; GND → commun ; condensateur de 100 nF entre +Vs et GND.
- Amortisseur recommandé par la fiche technique : **75 Ω en série avec 1 µF** entre Vout
  et GND (protège contre l'oscillation due à la capacité du câble).
- Ces composants sont placés sur une **plaque d'essai sans soudure (breadboard)**, au sec,
  à côté du bornier. Le LM35 est relié à la plaque par environ 50 cm de fil (3 conducteurs
  torsadés) soudés à ses pattes, chaque soudure gainée de thermorétractable, puis
  l'ensemble sous une gaine plus large (le capteur va dans l'eau, dans un sachet, § 4.4).
- Comme les composants ne sont pas au pied du capteur, l'absence d'oscillation est
  **vérifiée à l'oscilloscope** à la préparation (§ 8, étape 2). Un LM35 qui oscille reçoit
  ses composants soudés directement aux pattes, et le fait est consigné.
- Sortie attendue : ≈ 10 mV/°C (≈ 80 mV à 8 °C, ≈ 380 mV à 38 °C).

**NTC en pont diviseur :**
- +5 V → **NTC** → point milieu → **10 kΩ (film métallique 1 %)** → commun.
- Tension au point milieu : V = 5 V × 10 kΩ / (R_NTC + 10 kΩ) ≈ 2,5 V à 25 °C,
  ≈ 1,29 V à 0 °C, ≈ 3,4 V à 38 °C.
- R_NTC est calculée à l'analyse par le **rapport** V_milieu / V_rail (voie `ai6`), ce qui
  élimine les variations du rail. La valeur réelle de chaque résistance de 10 kΩ est
  **mesurée au SDM3045X (4W) avant la session** et consignée.
- Les résistances de 10 kΩ restent **au sec**, sur la plaque d'essai ; seule la NTC va dans
  le bain, reliée par une paire torsadée d'environ 50 cm soudée à ses pattes et gainée.
- Auto-échauffement : ≈ 0,16 mW à 25 °C, de l'ordre de 0,01 à 0,02 °C dans l'eau ;
  absorbé par la correction.

**Câbles :** paires torsadées d'environ 50 cm entre les capteurs et le bornier ; aucune
boucle de masse supplémentaire (le SPD CH3 est flottant, le commun touche AI GND en un seul
point).

### 4.3 Phidget 1124

Sur l'entrée analogique 0 de l'InterfaceKit 1018 (configuration habituelle), câble
d'origine. La carte n'est pas étanche : elle va dans le sachet avec les autres capteurs.

### 4.4 Regroupement thermique (partie B)

Tous les capteurs de la partie B (PT100 de référence, L1–L3, N1–N3, P1) sont **regroupés** :
pointes serrées autour de la pointe de la PT100 de référence et maintenues par du ruban
d'aluminium. Le bloc est placé dans un **double sachet étanche** (type Ziploc), l'air chassé
au maximum, fils sortant par le haut. Le sachet est plongé dans un **thermos à soupe** à large
ouverture rempli d'eau à la température du palier ; le bouchon est posé sans être vissé, les
fils passant par le côté.

## 5. Matériel

- **Thermos à soupe** (large ouverture) : partie A et partie B.
- **Glace faite d'eau distillée**, pilée finement ; eau distillée froide ; petite cuillère.
- Eau du réfrigérateur et eau chaude du robinet (paliers de la partie B).
- Sachets étanches (type Ziploc) ; gaine thermorétractable ; ruban d'aluminium.
- Plaque d'essai sans soudure (breadboard) ; fer à souder (15 soudures : 3 × 3 pour les LM35,
  3 × 2 pour les NTC).
- Pinces crocodile ou adaptateurs à fiches bananes pour raccorder les fils nus des PT100 au
  SDM3045X ; oscilloscope SDS (vérification des LM35).
- 3 résistances de 10 kΩ (1 %) ; 3 × 100 nF ; 3 × 75 Ω ; 3 × 1 µF (céramique X7R acceptable).
- Paires torsadées, fil de câblage.
- Thermomètre d'appoint (facultatif) pour préparer l'eau des paliers ; il n'entre pas dans
  l'analyse.

## 6. Variables

- **Indépendante :** température (point de glace, puis 5 paliers d'eau de ≈ 8 à ≈ 38 °C).
- **Dépendantes :** R_PT100 ; V des LM35 ; rapport des NTC ; T de la 1124.
- **Covariables :** température interne de la 6210 ; rail +5 V ; voie témoin `ai0` ; R_rr de
  la PT100 de référence ; température ambiante ; heure.
- **Maintenues constantes :** câblage et fils (surtout ceux de la PT100 de référence),
  position des capteurs dans le bloc.

## 7. Témoins

- Voie `ai0` en court-circuit, enregistrée en continu dans la même tâche que les capteurs :
  révèle toute perturbation commune (diaphonie entre voies, parasite).
- Rail +5 V enregistré en continu (`ai6`).
- R_rr de la référence mesurée à l'étape 7b et à l'étape 10 : révèle un changement des fils
  ou des contacts pendant la partie B.

## 8. Procédure

**Préparation (la veille ou 1 h avant)**
1. Inscrire les repères (G1, G2, B1, B2, L1–L3, N1–N3, P1). Mesurer au SDM3045X (4W) la
   valeur réelle des trois résistances de 10 kΩ ; noter.
2. Souder les rallonges des LM35 et des NTC, gainer. Monter la plaque d'essai, câbler la
   6210. Mettre sous tension (SPD CH3 à 5 V, ON) et vérifier au contrôle rapide du script que
   chaque voie lit une valeur plausible. **Vérification à l'oscilloscope** de chaque Vout de
   LM35, au bornier : couplage CA, ≈ 10 mV/div, base de temps de 1 µs/div puis 1 ms/div ;
   aucune oscillation (typiquement de quelques dizaines à quelques centaines de kHz) ne doit
   être visible. Capture d'écran de chaque voie versée dans `data/raw/`.
3. Réchauffement des instruments : 30 min.

**Partie A — Point de glace (≈ 20 min par PT100, plus ≈ 15 min pour la référence)**
4. Préparer le bain : remplir le thermos de glace pilée, ajouter de l'eau distillée froide
   jusqu'à ce que la glace **baigne** sans flotter (une « bouillie » compacte). Attendre
   10 min en remuant de temps en temps. Retirer l'excès d'eau au besoin : la glace doit
   rester tassée jusqu'en haut.
5. Plonger les **3 NTC** (N1–N3), dans un sachet étanche, au centre de la glace. Elles y
   restent pendant toute la partie A.
   *Les LM35 ne vont pas au point de glace : en montage simple, leur sortie ne descend pas
   sous ≈ +2 °C. La 1124 non plus (carte non étanche, inutile pour C5).*
6. Le SDM3045X ne lit qu'**une PT100 à la fois**. Pour chaque PT100, dans l'ordre G1, G2, B2,
   B1 (les sondes en attente peuvent rester dans la glace) :
   a. brancher la sonde au SDM (§ 4.1) ; mesurer R_rr ;
   b. plonger la pointe d'au moins 5 cm, au centre de la glace, sans toucher la paroi ;
   c. attendre 10 min, puis enregistrer **5 min** (une lecture SDM toutes les 2 s ; 6210 en
      continu). Remuer doucement juste avant, pas pendant.
7. La PT100 qui respecte C1 et C2 avec l'écart au point de glace le plus faible devient la
   **référence** ; à égalité, on préfère la plus faible R_rr. *(Choix consigné dans le
   journal ; il ne dépend que de C1, C2 et R_rr.)*
7b. **Rebrancher la référence** au SDM (elle a été débranchée pour les sondes suivantes),
   mesurer R_rr, la laisser dans la glace 10 min, puis enregistrer une dernière fenêtre de
   **5 min**. C'est cette fenêtre, faite avec le câblage définitif, qui fixe ΔR₀ ; à partir
   d'ici la sonde de référence n'est **plus débranchée** jusqu'à la fin de la partie B.

**Partie B — Paliers d'eau dans le thermos (≈ 2 h 15)**
8. Sécher la PT100 de référence **sans la débrancher**. Former le bloc (§ 4.4) et le mettre
   en double sachet. R_rr n'est pas remesurée ici : la valeur de l'étape 7b sert de valeur de
   début de partie B (la mesurer obligerait à déplacer les pinces du fil blanc).
9. Pour chaque palier, dans l'ordre croissant — **≈ 8 °C** (eau du réfrigérateur),
   **≈ 15 °C**, **≈ ambiante**, **≈ 30 °C**, **≈ 38 °C** (mélanges avec l'eau chaude du
   robinet) :
   a. vider le thermos, le remplir d'eau à la température visée ;
   b. plonger le sachet, le bloc au centre de l'eau, sans toucher la paroi ; poser le
      bouchon ;
   c. attendre **15 min**, en agitant doucement le sachet à 5 et à 10 min ;
   d. enregistrer **5 min** sans toucher au montage.
   Si la dérive de la référence dépasse 0,03 °C/min (affichée par le script à la fin de la
   fenêtre), attendre 10 min de plus et enregistrer une nouvelle fenêtre de 5 min ; au plus
   deux reprises par palier, consignées.
10. Sortir le sachet, vérifier qu'il est sec à l'intérieur. Mesurer R_rr. Relever la
    température ambiante au début et à la fin de la partie B.

Les enregistrements des étapes 6c, 7b et 9d sont exécutés par
`software/acquisition/p02_acquisition.py`, qui demande à l'opérateur de confirmer chaque
étape et note l'heure de début et de fin de chaque fenêtre.

**Cadences :** 6210, 8 voies à 200 éch./s par voie ; enregistrement brut int16 + coefficients
DAQmx, comme P0.1. SDM : une lecture toutes les 2 s. 1124 : toutes les 2 s.

## 9. Analyse prévue (pré-enregistrée)

Script : `software/analysis/p02_analyse.py`.

1. **Mise en commun du temps** : toutes les grandeurs sont ramenées à des moyennes sur des
   fenêtres de 10 s, horodatées sur l'horloge de `daq-win11`.
2. **PT100** : R_PT100 = R_lue − R_rr / 2 (partie A : R_rr de l'étape 6a, ou 7b pour la
   fenêtre de la référence ; partie B : moyenne des R_rr des étapes 7b et 10) ;
   R → T par IEC 60751 (α = 0,003 85, R₀ = 100 Ω) ; correction au point de glace :
   T_corr = T(R_PT100 − ΔR₀), où ΔR₀ = R_PT100(0 °C) − 100,000 Ω, calculé sur la fenêtre de
   l'étape 7b. L'écart entre les fenêtres 6c et 7b de la sonde de référence (effet du
   rebranchement) est rapporté en analyse exploratoire.
3. **Partie A** : C1 (écart-type de T_PT100 sur 5 min), C2 (écart à 0 °C avant correction
   ΔR₀) ; R_NTC(0 °C) pour chaque NTC.
4. **Partie B** : pour chaque palier, la dernière fenêtre de 5 min enregistrée ; C8 (pente de
   T_réf par régression sur la fenêtre). Chaque capteur est résumé par sa moyenne sur la
   fenêtre, ce qui donne un point (T_réf, valeur du capteur) par palier valide.
5. **LM35** : droite V = a·T_réf + b sur les paliers ; pente a (C3) ; décalage à 20 °C (C4) ;
   résidus après correction (C7).
6. **1124** : écart T_1124 − T_réf par palier (C5) ; droite de correction ; résidus (C7).
7. **NTC** : R_NTC = 10 kΩ_mesurée × (V_rail − V_milieu) / V_milieu ; ajustement de B et de
   R₂₅ par moindres carrés sur ln(R) = ln(R₂₅) + B·(1/T − 1/298,15), avec le point de la
   partie A (0 °C) et les paliers de la partie B (C6) ; résidus (C7).
8. **Sortie** : `software/acquisition/etalonnage_capteurs.yaml`, versionné : pour chaque
   capteur (identifié par son repère), sa correction, son incertitude et son statut (retenu
   ou déclassé).

**Analyses exploratoires** (hors verdict) : lot probable des NTC (B ajusté plus proche de
3435 ou de 3470, avec l'incertitude de l'ajustement) ; écarts entre les PT100 au point de
glace ; constantes de temps des capteurs (montée à chaque changement de palier) ; bruit de
chaque capteur ; comportement du témoin `ai0` ; dérive du rail +5 V ; stabilité de R_rr ;
température interne de la 6210.

## 10. Critères d'arrêt et risques

- **Arrêt :** eau dans le sachet, sur la 6210 ou sur le bornier ; capteur arraché ; perte
  d'une voie.
- **Risques :**
  - bain mal préparé (glace qui flotte, eau trop abondante) → température > 0 °C : vérifié
    par C1 et la cohérence entre PT100 ;
  - résistance de fils mal compensée (fils inégaux, contact oxydé, cas de B1) → erreur de
    ≈ 2,6 °C par ohm : R_rr suivie, correction ΔR₀ ;
  - dérive du thermos aux paliers éloignés de l'ambiante → écart dû aux constantes de temps :
    limité par C8 (0,03 °C/min × ≈ 1 min de constante de temps ≈ 0,03 °C) ;
  - air resté dans le sachet → couplage thermique moins bon : air chassé, attente de 15 min ;
  - auto-échauffement (PT100, NTC) : faible dans l'eau, absorbé par la correction ;
  - PT100 d'origine inconnue : la référence n'est **pas traçable** ; elle est seulement
    vérifiée en un point fixe (0 °C).

## 11. Ce que cette mesure ne permet pas de conclure

- L'exactitude absolue au-delà du point de glace : la pente de la PT100 est supposée
  conforme à IEC 60751. Une vérification en un second point fixe (par exemple l'ébullition,
  corrigée de la pression avec le DPS310) serait une extension possible.
- Le comportement des capteurs au-delà d'environ 38 °C ou en dessous de 0 °C (les œufs
  extérieurs peuvent descendre à −30 °C : extrapolation non validée).
- Le comportement dans l'air : les constantes de temps et l'auto-échauffement y sont plus
  grands que dans l'eau.

## 12. Révisions

| Version | Date | Modification | Justification |
|---|---|---|---|
| 1.0 | 2026-12-03 | Version initiale, approuvée avant mesure | — |
| 1.1 | 2026-12-03 | R_rr de la référence : plus de mesure à l'étape 8 ; valeurs de 7b et 10 (§ 4.1, 7, 8, 9) | Incohérence relevée à l'écriture du script, avant toute mesure : mesurer R_rr à l'étape 8 obligeait à débrancher la référence, ce que l'étape 7b interdit |
