# Gestion des données de mesure

Adopté le 2026-12-01 (première session de mesure, P0.1).

## Principe

Les **petits fichiers lisibles** vont dans Git ; les **échantillons bruts binaires**
(`.bin`) n'y vont jamais. Leur intégrité est garantie par les empreintes SHA-256
versionnées dans Git.

| Contenu | Où | Pourquoi |
|---|---|---|
| Fiches `.meta.yaml` (dont SHA-256), `*_SHA256SUMS`, journaux de session, CSV (résumés, ambiance) | **Git** | Traçabilité, lisibles, légers |
| Résultats d'analyse (`data/processed/`), figures, protocoles, rapports | **Git** | Idem |
| Échantillons bruts `.bin` | **Google Drive** : `Conscience_globale/donnees_brutes/<expérience>/<session>/` | Travail courant, copie hors site, transfert poste d'acquisition → portable |
| Échantillons bruts `.bin` d'un résultat publié | **Zenodo** (DOI inscrit dans le rapport) | Archive permanente et citable |

## Après chaque session (sur `daq-win11`)

1. Les fichiers sont écrits **en local** dans `experiments/<expérience>/data/raw/`
   (jamais directement dans le dossier synchronisé, pour ne pas téléverser un fichier
   en cours d'écriture).
2. Copier les `.bin` de la session vers
   `Google Drive/Conscience_globale/donnees_brutes/<expérience>/<session>/`.
3. Copier aussi les petits fichiers (fiches, CSV, journal, SHA256SUMS) vers le portable,
   où ils sont versionnés.

## Avant d'analyser (sur le portable)

1. Copier les `.bin` depuis Google Drive dans `experiments/<expérience>/data/raw/`.
2. Vérifier : `sha256sum -c <session>_<expérience>_SHA256SUMS` (Linux, Git Bash) ou
   laisser le script d'analyse le faire (il refuse tout fichier dont l'empreinte diffère).

## Publication

Au moment de publier un résultat : déposer les `.bin` et le `SHA256SUMS` de la session
sur Zenodo, puis inscrire le DOI dans le rapport de l'expérience.
