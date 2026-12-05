# Œuf RNG — version 1 (breadboard)

Schéma d'un œuf, commun aux deux œufs de la version 1 ; seule la source change :

| Œuf | Source | Alimentation analogique | Breadboard |
| --- | --- | --- | --- |
| A | Q1, 2N3904 (jonction B-E en inverse) | SPD3303X-E, CH1, 12 V | n° 1 |
| B | DZ1, Zener (tension choisie au banc) | SPD3303X-E, CH2, 12 V | n° 2 |

Chaque W5500-EVB-Pico2 est alimenté par son propre adaptateur USB. Aucun rail n'est commun
aux deux œufs ; GND (analogique) et GND_D (numérique) ne sont jamais reliés.

## Fichiers

- `kicad/rng-egg.kicad_sch` : schéma KiCad (format 7, s'ouvre dans KiCad 7 et plus récent).
- `kicad/rng_eggs.kicad_sym` : symbole du W5500-EVB-Pico2 (brochage du Raspberry Pi Pico,
  broches utilisées seulement), déclaré dans `kicad/sym-lib-table`.
- `schematics/rng-egg_v1_schema.pdf` : export PDF du schéma.
- `tools/gen_rng_egg.py` : script qui a généré le schéma (kiutils + bibliothèques KiCad).
- `bom/rng-egg_v1_bom.csv` : nomenclature des deux œufs (quantités par œuf, repères du schéma).
- Vue d'ensemble de la version 1 : `media/schemas/rng-eggs_v1_vue_ensemble.svg` (et `.png`).

## État du schéma (révision 0.1)

- Généré à partir de `hardware/rng-01/schematics/RNG-01_breadboard_schema.pdf`, sans CD4053 :
  JP1 choisit la source ou la masse (témoin).
- Les liaisons se font par étiquettes de net au bout d'un court fil sur chaque broche. Les
  connexions sont exactes (vérifiées par l'export du netlist) ; le tracé des fils reste à faire.
- Pas d'empreintes (breadboard). Ajout par rapport au RNG-01 : W5500-EVB-Pico2, module
  microSD (SPI1 : GP10–GP13), LM35 sur ADC0 (côté GND_D), découplages.

## Brochage du Pico utilisé

| Broche | GPIO | Rôle |
| --- | --- | --- |
| 4 | GP2 | BIT (sortie du 74HC14) |
| 14, 15, 16, 17 | GP10, GP11, GP12, GP13 | microSD : SCK, MOSI, MISO, CS (SPI1) |
| 31 | GP26 / ADC0 | LM35 (75 Ω + 1 µF) |
| 36 | 3V3_OUT | 74HC14, R8, microSD |
| 40 | VBUS | LM35 (5 V) |
| 3, 38 | GND | GND_D |

GP16 à GP21 sont pris par le W5500 (SPI0) sur la carte.
