# P0.2 — Procédure de l'opérateur (liste à cocher)

> Mise en pratique du protocole `protocole.md` v1.1 (commit `56ea843`). En cas de
> divergence, **le protocole fait foi**. Cette liste ne fixe aucun critère et ne change
> aucune étape ; elle détaille seulement les gestes.

Repères à utiliser partout : **G1, G2, B1, B2** (PT100), **L1, L2, L3** (LM35),
**N1, N2, N3** (NTC), **P1** (Phidget 1124).

---

## A. La veille (ou au moins 12 h avant)

- [ ] Remplir un bac à glaçons d'**eau distillée** et le mettre au congélateur (il en faut
      assez pour remplir le thermos à soupe deux fois).
- [ ] Mettre au réfrigérateur une bouteille d'environ 1 L d'eau (palier ≈ 8 °C).
- [ ] Mettre de l'eau distillée au réfrigérateur (pour compléter le bain de glace).
- [ ] Vérifier qu'il reste de la place sur le disque de daq-win11 (≈ 50 Mo suffisent).

## B. Matériel à réunir

- [ ] 3 LM35DZ, 3 NTC 10 kΩ, 4 PT100 (G1, G2, B1, B2), sonde Phidget 1124
- [ ] 3 résistances de 10 kΩ à 1 % (film métallique)
- [ ] 3 condensateurs de 100 nF, 3 résistances de 75 Ω, 3 condensateurs de 1 µF
- [ ] Breadboard, fils de breadboard
- [ ] Fil pour les rallonges : 3 × 3 conducteurs (LM35) et 3 × 2 conducteurs (NTC), ≈ 50 cm
      chacun ; idéalement de couleurs différentes (rouge = +5 V, jaune ou blanc = signal,
      noir = commun)
- [ ] Gaine thermorétractable : petite (une par patte) et moyenne (une par capteur)
- [ ] Fer à souder, soudure, troisième main, pistolet à air chaud ou briquet
- [ ] Ruban adhésif et marqueur (repères), ruban d'aluminium
- [ ] Sachets étanches type Ziploc (au moins 4)
- [ ] Thermos à soupe, petite cuillère, linge propre et maillet (pour piler la glace)
- [ ] Pinces crocodile ou adaptateurs à fiches bananes (4 pour le SDM)
- [ ] Bouilloire ou eau chaude du robinet, pichet ; thermomètre de cuisine (facultatif,
      seulement pour préparer l'eau des paliers)
- [ ] Sonde d'oscilloscope

## C. Repères

- [ ] Coller un drapeau de ruban sur chaque câble, à environ 10 cm de la pointe, avec son
      repère : G1, G2 (câble gris), B1, B2 (câble blanc), L1–L3, N1–N3, P1.
- [ ] Sur chaque PT100, repérer aussi les deux fils rouges : **A** et **B** (n'importe
      lequel, mais toujours le même ensuite).

## D. Soudures

**Avant chaque soudure : enfiler la gaine sur le fil AVANT de souder.** (C'est l'erreur la
plus fréquente.)

### D.1 LM35 (×3) — 9 soudures

Brochage TO-92, face plate vers soi, pattes vers le bas : **gauche +Vs, milieu Vout,
droite GND**.

Pour chaque LM35 :
- [ ] Couper 3 conducteurs d'≈ 50 cm ; les torsader ensemble (≈ 1 tour par 2 cm).
- [ ] Raccourcir les pattes à ≈ 8 mm et les écarter légèrement.
- [ ] Enfiler la grosse gaine sur le faisceau, puis une petite gaine sur chaque conducteur.
- [ ] Souder : rouge → +Vs, jaune/blanc → Vout, noir → GND.
- [ ] Glisser chaque petite gaine sur sa soudure, rétracter ; vérifier qu'aucun cuivre ne
      dépasse.
- [ ] Glisser la grosse gaine sur l'ensemble (corps du LM35 laissé dégagé à la pointe),
      rétracter.
- [ ] Au multimètre : aucune continuité entre les trois fils.
- [ ] Repère sur le câble : L1, puis L2, puis L3.

### D.2 NTC (×3) — 6 soudures

Pour chaque NTC :
- [ ] Couper 2 conducteurs d'≈ 50 cm, les torsader.
- [ ] Enfiler la grosse gaine, puis une petite gaine sur chaque conducteur.
- [ ] Souder un conducteur à chaque patte (pas de polarité).
- [ ] Rétracter les petites gaines, puis la grosse (perle de la NTC dégagée).
- [ ] Au multimètre : ≈ 10 à 12 kΩ à l'ambiante entre les deux fils.
- [ ] Repère : N1, N2, N3.

### D.3 PT100

- [ ] **Ne pas couper** les câbles (≈ 3 m). Dénuder ≈ 1 cm au bout de chaque fil si
      nécessaire pour les pinces.

## E. Résistances de pont (étape 1 du protocole)

Instruments sous tension depuis au moins 30 min.

- [ ] Sur daq-win11 :
      ```powershell
      conda activate rng
      cd C:\Projets\Conscience_globale
      git pull
      cd software\acquisition
      python p02_acquisition.py resistances
      ```
- [ ] Pour chaque résistance (le script dit laquelle) : HI + HI Sense sur une patte, LO +
      LO Sense sur l'autre ; ne pas la tenir dans les doigts.
- [ ] Inscrire N1, N2, N3 sur un bout de ruban collé à chaque résistance (chacune reste
      associée à sa NTC).
- [ ] Noter les trois valeurs affichées : N1 ______ Ω, N2 ______ Ω, N3 ______ Ω

## F. Breadboard et câblage

Tout est **hors tension** pendant le câblage (SPD CH3 sur OFF).

### F.1 Rails de la breadboard

- [ ] Rail **+** = +5 V : SPD **CH3 +** → rail +.
- [ ] Rail **−** = **commun** : SPD **CH3 −** → rail −.
- [ ] **Un seul** fil du rail − vers la borne **28 (AI GND)** de la 6210.

### F.2 LM35 (L1, L2, L3)

Pour chaque LM35 (Lk) :
- [ ] Fil rouge (+Vs) → rail +.
- [ ] Fil noir (GND) → rail −.
- [ ] Fil jaune (Vout) → une rangée libre de la breadboard (« nœud Vout de Lk »).
- [ ] 100 nF entre le fil rouge et le fil noir de Lk, au plus près de leur arrivée.
- [ ] 75 Ω + 1 µF **en série** entre le nœud Vout et le rail − (75 Ω côté Vout).
- [ ] Nœud Vout → borne « + » de la 6210 ; borne « − » → rail −.

| Capteur | Borne + (Vout) | Borne − (→ commun) |
|---|---|---|
| L1 | 17 | 18 |
| L2 | 19 | 20 |
| L3 | 21 | 22 |

### F.3 NTC (N1, N2, N3)

Pour chaque NTC (Nk) :
- [ ] Un fil de la NTC → rail +.
- [ ] L'autre fil → une rangée libre (« point milieu de Nk »).
- [ ] La 10 kΩ **marquée Nk** entre ce point milieu et le rail −.
- [ ] Point milieu → borne « + » de la 6210 ; borne « − » → rail −.

| Capteur | Borne + (point milieu) | Borne − (→ commun) |
|---|---|---|
| N1 | 24 | 25 |
| N2 | 26 | 27 |
| N3 | **31** | **32** |

### F.4 Rail et témoin

- [ ] Rail + → borne **29** ; borne **30** → rail −.
- [ ] Témoin : court-circuit **15–16**, et 16 reliée à **28**.
- [ ] Bornes 9, 13 et 23 : rien.

### F.5 Phidget et SDM

- [ ] Sonde 1124 (P1) sur l'**entrée analogique 0** de l'InterfaceKit 1018.
- [ ] SDM : quatre pinces prêtes (HI, HI Sense, LO, LO Sense), PT100 pas encore branchée.

### F.6 Vérification visuelle

- [ ] Relire chaque ligne des tableaux F.2 et F.3, borne par borne.
- [ ] Une seule liaison vers la borne 28 (rail −), plus le fil du témoin 16–28.
- [ ] Aucun fil dénudé qui touche un voisin.
- [ ] **Photo** de la breadboard et du bornier.

## G. Contrôle (étape 2 du protocole)

- [ ] SPD CH3 à **5 V**, puis **ON**.
- [ ] `python p02_acquisition.py controle`
- [ ] Témoin : quelques µV.
- [ ] Rail : ≈ 5,00 V.
- [ ] L1, L2, L3 : tous à l'ambiante à ± 2 °C.
- [ ] N1, N2, N3 : tous à l'ambiante à ± 2 °C.
- [ ] Aucune mention « SATURATION ».
- [ ] 1124 : à l'ambiante.
- [ ] Une valeur aberrante ? Couper CH3, revoir le câblage de cette voie, recommencer.

### G.1 Oscilloscope

Pour chaque LM35, sonde sur la borne Vout (17, 19, 21), masse de la sonde sur la borne 28 :
- [ ] Couplage **CA**, ≈ 10 mV/div.
- [ ] Base de temps **1 µs/div**, puis **1 ms/div** : aucune oscillation visible.
- [ ] Capture d'écran de chaque voie (clé USB ou capture réseau).
- [ ] Un LM35 oscille ? Souder ses 100 nF et 75 Ω + 1 µF directement à ses pattes, gainer,
      le noter.

## H. Essai à blanc (≈ 20 à 30 min)

Pas besoin de glace : les capteurs peuvent rester à l'air ou dans un verre d'eau.

- [ ] `python p02_acquisition.py session --essai`
- [ ] Suivre chaque consigne du script, en particulier les recâblages du SDM :
  - **R_rr** : HI + HI Sense sur **rouge A** ; LO + LO Sense sur **rouge B**.
  - **Mesure (pseudo-4 fils)** : HI + HI Sense sur **blanc** ; LO sur **rouge A** ;
    LO Sense sur **rouge B**.
- [ ] À la fin : vérifier que le dossier `essais\<date>\` contient des `.bin`, des
      `_lent.csv`, des `.meta.yaml`, le `_Rrr.csv`, le `_session.yaml` et le `_SHA256SUMS`.
- [ ] M'envoyer la sortie du script ou le `_session.yaml`.

## I. Session officielle (≈ 4 h 30)

Prévoir une demi-journée sans interruption. Instruments sous tension depuis au moins
30 min.

### I.1 Préparation du bain (≈ 15 min avant)

- [ ] Envelopper les glaçons d'eau distillée dans un linge propre et les piler finement.
- [ ] Remplir le thermos de glace pilée, tasser.
- [ ] Ajouter de l'eau distillée froide jusqu'à ce que la glace **baigne sans flotter**.
- [ ] Laisser reposer 10 min en remuant de temps en temps ; retirer l'excès d'eau pour que
      la glace reste tassée jusqu'en haut.
- [ ] Mettre N1, N2, N3 ensemble dans un sachet, chasser l'air, plonger au centre de la
      glace.

### I.2 Lancement

- [ ] `python p02_acquisition.py session`
- [ ] Répondre aux questions (remarques : chauffage, appareils en marche, etc.).

### I.3 Partie A — point de glace (le script guide chaque étape)

Pour chaque PT100, dans l'ordre **G1, G2, B2, B1** :
- [ ] Câblage R_rr → Entrée (le script mesure).
- [ ] Recâblage pseudo-4 fils → Entrée.
- [ ] Plonger la pointe d'au moins 5 cm au centre de la glace, sans toucher la paroi → Entrée.
- [ ] 10 min d'attente (ne rien toucher).
- [ ] Remuer doucement **autour** de la sonde → Entrée → 5 min sans toucher.
- [ ] Noter : T(0 °C) ______ °C, C1 ____, C2 ____
- [ ] Ajouter un peu de glace pilée si le niveau baisse (entre deux sondes seulement).

Puis :
- [ ] Choix de la référence (le script propose ; confirmer ou corriger) : ______
- [ ] **7b** : rebrancher la référence (R_rr, puis pseudo-4 fils), la replonger, 10 min,
      puis 5 min de fenêtre.
- [ ] **À partir d'ici, ne plus jamais débrancher la référence.**

### I.4 Partie B — paliers d'eau

- [ ] Sortir la référence de la glace et la sécher **sans la débrancher**.
- [ ] Sortir N1–N3 du sachet et les sécher.
- [ ] Former le bloc : L1–L3, N1–N3 et P1 serrés autour de la pointe de la référence,
      ruban d'aluminium.
- [ ] Mettre le bloc dans un sachet, chasser l'air, fermer ; puis dans un deuxième sachet.
- [ ] Noter la température ambiante quand le script la demande.

Pour chaque palier — **≈ 8 °C** (eau du réfrigérateur), **≈ 15 °C**, **≈ ambiante**,
**≈ 30 °C**, **≈ 38 °C** :
- [ ] Vider le thermos, le remplir d'eau à la température visée (mélanger froide et chaude).
- [ ] Plonger le sachet, bloc au centre, sans toucher la paroi ; poser le bouchon → Entrée.
- [ ] Au signal sonore (5 et 10 min) : agiter doucement le sachet quelques secondes.
- [ ] Après 15 min : ne plus toucher → Entrée → 5 min.
- [ ] Si le script annonce une prolongation : attendre, ne rien toucher.

### I.5 Fin

- [ ] R_rr finale de la référence (étape 10).
- [ ] Sortir le sachet : l'intérieur est-il sec ? (répondre au script)
- [ ] Noter la température ambiante finale.
- [ ] SPD CH3 sur **OFF**.
- [ ] **Photos** : bloc de capteurs, breadboard, branchement du SDM.

## J. Après la session

- [ ] Copier les `.bin` de `data\raw\` vers
      `G:\Mon disque\Conscience_globale\donnees_brutes\P0.2_capteurs_temperature\<session>\`,
      puis vérifier les empreintes (même commande que pour P0.1).
- [ ] Verser les autres fichiers (fiches, CSV, journal, SHA256SUMS) dans Git **depuis la
      VM** ; les `.bin` restent hors de Git. *(Si la VM n'a pas encore d'accès GitHub en
      écriture, le premier `git push` ouvre une fenêtre de connexion : l'accepter.)*
- [ ] M'indiquer le nom de la session : j'écris `p02_analyse.py` et le rapport.
- [ ] Ranger les capteurs avec leurs repères (ils serviront pour les expériences suivantes,
      avec leur correction).
