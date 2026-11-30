# Télémétrie analogique des œufs — MCP3424 (DFRobot DFR0316)

Statut : **proposition** (28 novembre 2026), à intégrer dans `RNG_egg_architecture_et_RNG-01.md`.
Emplacement prévu dans le dépôt : `docs/architecture/telemetrie_analogique.md`.

## 1. Rôle dans la chaîne

Couche « covariables » du cadre en couches : le module **n'échantillonne pas le bruit**. Il enregistre lentement les grandeurs qui peuvent faire dériver le biais des bits, pour pouvoir les régresser ou les exclure plus tard.

| Ce qu'il fait | Ce qu'il ne fait pas |
|---|---|
| Suivre la dérive lente (s à h) du point de fonctionnement | Numériser le bruit 1–34 kHz (trop lent d'un facteur ~100) |
| Fournir une mesure de biais **indépendante** du flux numérique | Remplacer la USB-6210 pour la caractérisation |
| Journaliser en autonomie, dans l'œuf | Servir de référence de mesure (étalonnage contre SDM3045X) |

## 2. Rappel du composant

- MCP3424 : CAN delta-sigma, 4 voies différentielles, I²C, référence interne 2,048 V, PGA ×1/×2/×4/×8.
- Pleine échelle différentielle : ±2,048 V / PGA. Chaque broche doit rester entre VSS − 0,3 V et VDD + 0,3 V.
- Résolution / cadence : 12 bits 240 éch./s · 14 bits 60 · 16 bits 15 · 18 bits 3,75.
- Impédance d'entrée différentielle ≈ 2,25 MΩ / PGA (entrée à capacités commutées) → **toute source > ~1 kΩ introduit une erreur de gain** ; tamponner ou étalonner en place.
- Carte DFR0316 : adresse I²C par cavaliers (0x68 par défaut), alimentation 3,3–5 V. **Alimenter en 3,3 V** (plage d'entrée limitée en conséquence).

À vérifier sur la fiche technique Microchip et la page DFRobot avant le montage : impédance d'entrée exacte, présence de résistances de rappel I²C sur la carte.

## 3. Affectation des voies

Valeurs reprises de `RNG_egg_architecture_et_RNG-01.md` (§3.3, §3.6, §3.11) : +15 V pour la polarisation avalanche (R_bias 100 kΩ, I ≈ 70 µA), +12 V pour NE5532 et LM393, mi-rail 6 V, V_EB ≈ 7–9 V. Le MCP3424 est alimenté par un 3,3 V linéaire **côté analogique** (voir §4).

| Voie | Grandeur | Conditionnement | PGA | Mode | Pleine échelle utile |
|---|---|---|---|---|---|
| CH1 | Tension de la jonction B-E (nœud avalanche) | Diviseur 10 MΩ / 2,2 MΩ + 100 nF, suiveur LMC6482 | ×1 | 18 bits | nœud 0–11,3 V |
| CH2 | Température du montage | Pont complet NTC 10 kΩ MF52-103 (B = 3435) | ×1 | 16 ou 18 bits | −30 à +60 °C |
| CH3 | Mi-rail V_A/2 (seuil du LM393) | Diviseur 27 kΩ / 10 kΩ + 1 µF | ×1 | 18 bits | mi-rail 0–7,5 V |
| CH4 | Rapport cyclique moyen des bits | Tampon HC14 → RC 10 kΩ / 10 µF, différentiel contre VDD/2 | ×8 | 18 bits | D = 0,5 ± 0,078 |

### CH1 — nœud avalanche

```
nœud B-E ──[10 MΩ]──┬──► LMC6482 (+)   suiveur ──► CH1+
                    │                  
                  [2,2 MΩ] ║ 100 nF            CH1− ──► GND analogique
                    │
                   GND
```
- Rapport 0,180 → 8 V donne 1,44 V. Résolution 18 bits : 15,6 µV à l'ADC, ≈ 87 µV au nœud.
- τ = (10 M ∥ 2,2 M) × 100 nF ≈ 0,18 s : le bruit est filtré, seule la composante continue passe.
- **Perturbation** : le diviseur tire ≈ 0,66 µA, soit ≈ 0,9 % des 70 µA de polarisation ((15 − 8) V / 100 kΩ) ; ≈ 4 % au bas du balayage (R_bias = 470 kΩ, ≈ 15 µA). Constant, mais à vérifier : spectre de la source **avec et sans** le diviseur branché (complément de J1.1).
- Résistances de 10 MΩ : fuites de surface sur breadboard et en humidité → garder propre, prévoir un anneau de garde sur le PCB.
- Le LMC6482 restant (2 ampli-op libres sur les 2 boîtiers après tampon source et tampon VREF) fonctionne à 3,3 V, entrée et sortie rail à rail.

### CH2 — température

```
3,3 V ──[NTC 10k]──┬── CH2+        3,3 V ──[10k]──┬── CH2−
                   │                              │
                 [10k]                          [10k]
                   │                              │
                  GND                            GND
```
- Sortie différentielle = 3,3 V × (r − 0,5) : nulle à 25 °C, donc peu sensible au rail près de la température nominale.
- NTC en main : **MF52-103, 10 kΩ à 25 °C, B = 3435** (générique ; B et tolérance à vérifier en P0.2).
- Sensibilité ≈ 32 mV/K à 25 °C → 2 mK par LSB en 16 bits. On cherche la **stabilité relative**, pas l'exactitude absolue.
- Bornes : −30 °C → ≈ −1,42 V ; +60 °C → ≈ +0,89 V. Dans ±2,048 V à PGA ×1.
- Auto-échauffement ≈ 0,27 mW → ≈ 0,2 K de décalage constant ; acceptable. Coller la NTC sur la carte, près du 2N3904.

### CH3 — mi-rail

- 27 kΩ / 10 kΩ (rapport 0,270) : 6 V → 1,62 V.
- **Exige le mi-rail tamponné** (LMC6482, l'« upgrade propre » du §3.6). Sur le diviseur nu 10 k / 10 k (Thévenin 5 kΩ), ce diviseur de 37 kΩ abaisserait le mi-rail d'environ 0,7 V. Sans tampon : prendre 1 MΩ / 270 kΩ et étalonner en place (≈ 0,5 % de décalage, Thévenin 213 kΩ → erreur de gain ≈ 9 % à corriger par étalonnage).
- Avec tampon : charge ≈ 160 µA, sans problème.
- Thévenin 7,3 kΩ → erreur de gain ≈ 0,3 % constante ; étalonnée en place contre le SDM3045X.
- Le seuil du LM393 est référencé à ce nœud : sa dérive est la première suspecte si le biais bouge.

### CH4 — rapport cyclique (biais analogique)

```
sortie LM393 (pull-up +12 V) ──[27k]──┬──► HC14 (×2, non-inverseur net, alim 3,3 V) ──[10 kΩ]──┬── CH4+
                                    [10k]                                                     │
                                     GND                                                      │
                                                         10 µF film
                                                          │
                                                         GND
3,3 V ──[10k]──┬── CH4−   (VDD/2)
             [10k]
              GND
```
- La sortie du LM393 monte à 12 V : le diviseur 27 k / 10 k la ramène à ≈ 3,2 V (VIH du HC14 à 3,3 V ≈ 2,3 V). Valeurs à confirmer selon la topologie réelle pull-up → LED opto (le diviseur ne doit pas voler le courant de la LED).
- Mesure le rapport cyclique **en temps continu** du comparateur ; les bits sont des échantillons à 200 Hz de ce même signal, donc même espérance.
- V = VDD × (D − 0,5) × k, où k ≈ 0,97 (charge de l'entrée ADC à PGA ×8). Comme pour le pont, l'erreur de rail est proportionnelle à (D − 0,5) ≈ 0.
- Résolution 18 bits à PGA ×8 : 1,95 µV → D à ~6 × 10⁻⁷ près (bien au-delà du besoin).
- **Étalonnage de k** : remplacer la sortie du HC14 par le SDG1032X (carré 0–3,3 V, rapports cycliques 45,0 / 50,0 / 55,0 %).
- C'est un **contrôle croisé** du comptage numérique des bits, par un chemin physique indépendant ; un écart entre les deux signale un problème de chaîne, pas un effet.

## 4. Isolation et masses — point critique

L'optocoupleur sépare le domaine analogique du domaine numérique (§2.5 : le calculateur ne voit jamais la masse analogique). Les voies CH1–CH4 sont toutes **côté analogique**, donc brancher le MCP3424 directement sur le Pi viole cette règle :

- **Banc (Phase 1, Pi 3B)** : masse commune acceptée temporairement, en le notant comme écart dans le protocole.
- **Déploiement** : le MCP3424 vit **côté analogique**, alimenté par un régulateur 3,3 V linéaire dérivé de V_A, et l'I²C traverse une barrière d'isolation (ISO1540 ou ADuM1250 — à commander).

## 5. Le MCP3424 comme source de confusion

Le trafic I²C et les conversions sont une activité périodique près de la source de bruit. Mesures :

1. Mode **one-shot**, lecture en rafale, puis bus silencieux.
2. **Horodater chaque transaction I²C** (même base de temps PPS que les bits).
3. Test pré-enregistré : biais et autocorrélation des bits **pendant vs hors** des rafales I²C. Attendu : aucune différence ; sinon, le module se tait pendant les fenêtres d'intérêt.

## 6. Journalisation

- Une lecture par voie toutes les **10 s** suffit (constantes de temps thermiques de l'ordre de la minute).
- Fichier séparé `COVAR`, jamais mélangé à RAW_A / RAW_B / XOR : `t_pps, canal, pga, bits, code_brut, tension_ADC`.
- Les conversions en grandeurs physiques (°C, V au nœud, D) se font **à l'analyse**, avec les coefficients d'étalonnage versionnés ; le brut reste brut.

## 7. Câblage Pi 3B (mise en service)

| DFR0316 | Pi 3B |
|---|---|
| VCC | broche 1 (3,3 V) |
| GND | broche 6 |
| SDA | broche 3 (GPIO2) |
| SCL | broche 5 (GPIO3) |

`sudo raspi-config` → activer I²C ; `i2cdetect -y 1` doit montrer 0x68.
Le Pi a déjà des rappels de 1,8 kΩ sur SDA/SCL ; si la carte en ajoute, le parallèle reste acceptable à 100 kHz.

## 8. Insertion dans les jalons

- **J1.1** : CH1 + CH2 dès la source avalanche (dérive de V_BE avec la température — premier résultat utile).
- **J1.4** : CH3 avec le slicer.
- **J1.5** : CH4 avec la capture des bits ; premier contrôle croisé biais analogique vs numérique.
- **Phase 2** : passage sur W5500-EVB-Pico2 (I²C du RP2040), isolation I²C.
- **Facteurs confondants** : test « I²C pendant vs hors » de la section 5.

## 9. À commander / à vérifier

- ~~NTC 10 kΩ B3950~~ → NTC MF52-103 (B = 3435) déjà en main
- Résistances 10 MΩ et 2,2 MΩ 1 % à faible coefficient de température
- Condensateurs film 10 µF et 1 µF (pas de céramique X7R sur CH4 : effet piézo et dérive)
- Isolateur I²C ISO1540 ou ADuM1250 (déploiement)
- Confirmer sur la fiche Microchip : impédance d'entrée vs PGA et cadence

## 10. Capteurs de covariables retenus (décision du 2026-11-29)

Principe : commencer simple, sur le poste d'acquisition lui-même, puis ajouter des
capteurs quand le montage en a besoin.

| Grandeur | Capteur | Lu par | Cadence | Quand |
|---|---|---|---|---|
| Température de la USB-6210 | Capteur interne (DAQmx `cal_dev_temp`) | Chaque fichier d'acquisition | Par acquisition | En place (P0.1) |
| Ambiance du banc | Phidget 1124 | InterfaceKit Phidget 1018 sur `daq-win11` (USB, port `3-9.4`) | 10 s | P0.1 (protocole v1.1) |
| Température de la source | LM35 collé près du 2N3904 (alimenté ≥ 4 V ; 75 Ω + 1 µF en sortie) | Voie supplémentaire de la USB-6210, dans la même tâche que le signal | Avec le signal | J1.1 |
| Ambiance fine (T, HR, P) | SHT35 (Seeed 101020592) + DPS310 (Seeed Grove) ; BME688 (DFRobot SEN0617, sans chauffage de gaz) en contrôle croisé | UNO Q sur le réseau (I²C Grove), horodatage NTP | 10 s | Avant les longues campagnes |
| Télémétrie de l'œuf | NTC MF52-103 ou LM35, etc. | MCP3424 (sections 1 à 9) | 10 s | Phase 2 |
| Référence de température | PT100 (origine inconnue) vérifiée au point de glace + SDM3045X | Script SCPI | Séances de comparaison seulement | P0.2 |

Réserve et usages particuliers :
- MPL3115A2 (Adafruit) : réserve de pression, ou capteur du 2ᵉ œuf.
- Thermocouple K (MAX31856 Adafruit 3263, ou SDM3045X) : essais hors de la plage ambiante (RNG-03) ; jamais près du nœud de la source (pointe métallique).
- Arduino Nano 33 BLE Sense (ABX00031) : capteur facultatif de vibrations et de sons, à l'écart du banc (radio Bluetooth).

Écartés :
- DHT11 : trop imprécis (±2 °C, résolution 1 °C).
- SensorPush HTP.xw : sans fil (Bluetooth), données hors de la chaîne ; à tenir loin du banc pendant les campagnes.

**P0.2 — comparaison des capteurs de température (à rédiger)** : vérification des PT100 au
point de glace (glace fondante, 0,0 °C à ±0,1 °C ; correction incluant la résistance des
fils), puis comparaison côte à côte (PT100 de référence, Phidget 1124, LM35, NTC, puis SHT35,
DPS310, BME688) pendant 30 à 60 min avec une lente variation de température. Résultat :
`etalonnage_capteurs.yaml` versionné (décalage et pente par capteur ; B réel des NTC ;
tri des LM35 authentiques).
