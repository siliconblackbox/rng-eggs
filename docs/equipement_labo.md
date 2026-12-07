# Équipement de laboratoire — Projet Conscience globale

Document vivant. Dernière mise à jour : 2026-12-06.
Rôle : inventaire des instruments, de leur connectivité et de leur usage prévu dans le projet.
Les adresses utilisées par les scripts sont dans `software/acquisition/instruments.yaml`.

## 1. Instruments de banc Siglent (réseau local, SCPI)

| Instrument | Modèle | Caractéristiques clés | Interface | Adresse IP | Usage prévu dans le projet |
|---|---|---|---|---|---|
| Oscilloscope | SDS1104X-E | 4 canaux, 100 MHz, 1 GSa/s, 14 Mpts, ADC 8 bits, FFT intégrée, Bode avec générateur Siglent | LAN / USB, SCPI | 192.168.1.50 | Visualisation du bruit brut, captures d'écran pour rapports, FFT rapide, Bode (avec SDG1032X), mesure des transitions du slicer |
| Multimètre | SDM3045X | 4½ chiffres (60 000 points) | LAN / USB, SCPI | 192.168.1.51 | Mesure précise du courant de polarisation de la jonction (µA), tension d'avalanche, points de repos |
| Générateur de fonctions | SDG1032X | 2 canaux, 30 MHz, 150 MSa/s, 14 bits, arbitraire | LAN / USB, SCPI | 192.168.1.52 | Caractérisation des étages NE5532 (réponse en fréquence, gain), injection de signaux de test au slicer |
| Alimentation | SPD3303X-E | 2 × 30 V / 3 A + sortie fixe (2,5 / 3,3 / 5 V), résolution 10 mV / 10 mA | LAN / USB, SCPI | 192.168.1.53 | Alimentation du montage, balayages de tension contrôlés par script, journalisation V/I |

### Identification (`*IDN?`, 2026-11-22, tous joignables en VXI-11 `TCPIP::<ip>::INSTR`)

| Instrument | Numéro de série | Firmware | Latence `*IDN?` |
|---|---|---|---|
| SDS1104X-E | SDSMMFCD5R9811 | 8.1.6.1.37R2 | 8 ms |
| SDM3045X | SDM34FBX5R1459 | 5.01.01.06R1 | 23 ms |
| SDG1032X | SDG1XCBD5R5645 | 1.01.01.33R1B6 | 13 ms |
| SPD3303X-E | SPD3XIED5R8322 | 1.01.01.02.07R2 (matériel V3.0) | 9 ms |

Trace : `software/acquisition/logs/idn_20261122-230239.yaml`.

Notes :
- La résolution de 10 mA de la SPD3303X-E est insuffisante pour le courant de la jonction en avalanche (ordre du µA à quelques dizaines de µA) → le courant se mesure au SDM3045X.
- L'ADC 8 bits du SDS1104X-E limite la précision des histogrammes d'amplitude → utiliser l'AD2 ou la USB-6210 pour les analyses statistiques du signal analogique.
- Bruit du SPD3303X-E mesuré en P0.1 : ≈ 75 µV eff. (0–5 kHz).

## 2. Acquisition (DAQ)

| Instrument | Caractéristiques clés | Interface logicielle | Usage prévu |
|---|---|---|---|
| Digilent Analog Discovery 2 NI Edition (SN 210321A298CE) | Oscilloscope 2 canaux 14 bits / 100 MS/s, AWG 2 canaux, analyseur de réseau (Bode), analyseur de spectre, analyseur logique 16 canaux, alim ±5 V | WaveForms + SDK Python (`dwf`) | Bode automatisé, captures 14 bits pour histogrammes et PSD, analyse logique du flux de bits |
| NI USB-6210 (`Dev1`, SN 013271B1) | 16 entrées analogiques, 16 bits, 250 kS/s (agrégé) ; étalonnage externe 2008-01-15 (échu) ; caractérisée en P0.1 (conforme) | NI-DAQmx, Python `nidaqmx` | Acquisitions longues du bruit amplifié (bande 1–34 kHz) et caractérisation statistique |
| Phidget InterfaceKit 1018 (SN 317239, firmware 904) + sonde de température 1124 | 8 entrées analogiques ratiométriques | Phidget22 | Température ambiante (covariable) |
| NI USB-6001 | DAQ d'entrée de gamme | NI-DAQmx | Appoint (journalisation lente : température, tension) |
| NI myDAQ | DAQ éducatif | NI-DAQmx | Appoint |

## 3. Poste d'acquisition et infrastructure

- **daq-win11** : VM 220 sur pve-bureau (ThinkPad, Proxmox), Windows 11 Pro, IP 192.168.1.16, bureau à distance (utilisateur `.\steve`), environnement conda `rng` (Python 3.12, conda-forge). NI-DAQmx, WaveForms, Phidget22, Git, Google Drive pour ordinateur.
- Transmission USB **par port** depuis le concentrateur de pve-bureau : `3-9.2` = USB-6210, `3-9.3` = AD2, `3-9.4` = Phidget 1018 ; `3-9.1.x` = 4 Cmod A7 vers la VM `fpga-lab`.
- Dépôt de travail : portable `D:\Projets\Conscience_globale` (code) ; clone sur daq-win11 `C:\Projets\Conscience_globale` (données).
- Données brutes `.bin` : Google Drive `Conscience_globale/donnees_brutes/` (voir `docs/procedures/gestion_donnees.md`).

## 4. Cartes FPGA

| Carte | Famille | Usage possible dans le projet |
|---|---|---|
| Cmod A7-35T (×4) | Xilinx Artix-7 | Capture de bits à haute cadence et horodatage sur banc ; compatible breadboard |
| DE0-Nano | Intel Cyclone IV E | Capture / compteurs / tests statistiques matériels en temps réel |
| DE10-Nano | Intel Cyclone V SoC (ARM + FPGA) | Acquisition + traitement embarqué sous Linux |
| DE0-CV | Intel Cyclone V | Appoint |
| Kria KV260 | Xilinx Zynq UltraScale+ | Analyse lourde si nécessaire |
| Ultra96-V2 | Xilinx Zynq UltraScale+ | Appoint |
| Cyclone II Starter Kit | Intel Cyclone II | Ancien — appoint |
| Cyclone IV GX Transceiver Starter Kit | Intel Cyclone IV GX | Appoint |
| Virtex-II Pro | Xilinx (legacy) | Non prévu |
| Nexys 4 | Xilinx Artix-7 (legacy) | Appoint |

## 5. Plateformes numériques et horodatage

- 2 × Raspberry Pi 3B — mise en service de RNG-01/02 ; l'un servira de **serveur NTP local** (gpsd + chrony, shield Adafruit Ultimate GPS câblé directement, PPS sur GPIO18)
- 2 × Arduino UNO Q — Linux + STM32 ; orchestration de banc possible ; pas retenues comme œufs (radio intégrée)
- W5500-EVB-Pico / Pico2 — plateforme visée pour les œufs
- ESP32 (2 × Freenove, 2 × Arduino Nano ESP32), Arduino Portenta H7 — disponibles au besoin
- GPS : Adafruit Ultimate GPS Logger Shield (PPS), 2 × Beitian BN-880 (u-blox M8N, PPS), 1 × VK-162 USB
- RTL-SDR — surveillance de l'environnement RF (covariable), pas une source de temps
- Carte Waveshare High-Precision AD/DA (ADS1256 24 bits + DAC8532) pour Raspberry Pi — appoint

## 6. Pile logicielle de contrôle des instruments

- `pyvisa` + `pyvisa-py` (pas besoin de NI-VISA pour le LAN) — ressources `TCPIP::<ip>::INSTR` ou socket brut `TCPIP::<ip>::5025::SOCKET`
- `nidaqmx` pour les DAQ NI ; SDK WaveForms (`dwf`) pour l'AD2 ; `Phidget22`
- Scripts : `software/acquisition/` — `instruments.yaml`, `instruments.py`, `idn_check.py`, `p01_acquisition.py`, `diag_spectre.py`, `p02_acquisition.py`

## 7. À compléter

- [ ] Adresses IP des UNO Q
- [ ] Dates d'étalonnage, s'il y a lieu
