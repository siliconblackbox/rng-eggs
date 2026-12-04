# Acquisition

Scripts de contrôle des instruments et d'acquisition. Ils tournent sous Windows
(Anaconda), sur le poste relié au réseau du labo.

## Installation (une fois)

```bat
conda create -n rng python=3.12
conda activate rng
cd D:\Projets\Conscience_globale\software\acquisition
pip install -r requirements.txt
```

Le pilote **NI-DAQmx** doit être installé séparément pour la USB-6210.

## Fichiers

| Fichier | Rôle |
|---|---|
| `instruments.yaml` | Adresses IP et protocole de chaque instrument |
| `instruments.py` | Fonctions communes : lecture de la config, ouverture des connexions VISA |
| `idn_check.py` | Vérifie que chaque instrument répond à `*IDN?` |
| `p01_acquisition.py` | Expérience P0.1 : plancher de bruit, stabilité et vérification croisée de la USB-6210 (`--simulation`, `--essai`) |
| `diag_spectre.py` | Diagnostic rapide des raies parasites sur `ai0` (exploratoire) |
| `p02_acquisition.py` | Expérience P0.2 : capteurs de température — commandes `resistances`, `controle`, `session` (`--simulation`, `--essai`) |

## Vérification des instruments

```bat
python idn_check.py            :: tous
python idn_check.py --sauver   :: + trace dans logs\idn_<date>.yaml
```
