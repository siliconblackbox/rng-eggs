"""P0.2 — Acquisition : comparaison et correction des capteurs de température.

Exécute les étapes 6 à 10 du protocole
experiments/P0.2_capteurs_temperature/protocole.md (voir PROTOCOLE_COMMIT),
et fournit deux outils pour la préparation (étapes 1 et 2).

Usage (sur daq-win11, environnement conda « rng ») :
    python p02_acquisition.py resistances           # étape 1 : valeur réelle des 3 × 10 kΩ (SDM, 4 fils)
    python p02_acquisition.py controle              # étape 2 : lecture rapide de toutes les voies
    python p02_acquisition.py session               # parties A et B (≈ 4 h)
    python p02_acquisition.py session --essai       # durées réduites, fichiers dans essais/
    python p02_acquisition.py session --simulation  # sans matériel : teste la chaîne logicielle
    python p02_acquisition.py session --parties B --reference G1 --rrr 4.012
                                                    # partie B seule (écart au protocole)

Principe : pour chaque PT100 (partie A) et chaque palier (partie B), un enregistrement
CONTINU couvre l'attente et la ou les fenêtres de 5 min. Les fenêtres sont repérées dans
la fiche .meta.yaml (instants et indices d'échantillons) ; l'analyse n'utilise que la
dernière fenêtre, les données d'attente servent aux analyses exploratoires (constantes
de temps).

Fichiers produits par enregistrement :
  *.bin        USB-6210, int16 brut petit-boutiste, 8 voies ENTRELACÉES (un échantillon
               de chaque voie dans l'ordre de `acquisition.canaux`, puis le suivant).
               V = somme(c[i] * brut**i), coefficients propres à chaque voie.
  *_lent.csv   SDM3045X (résistance lue, Ω, pseudo-4 fils) et sonde 1124 (°C), toutes les 2 s.
  *.meta.yaml  fiche de métadonnées.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from p01_acquisition import (DaqReel, Scpi, commit_logiciel, demander, git,  # noqa: E402
                             horodatage, lecteur_phidget, maintenant, nombre_ou_rien,
                             pause, sha256)

DEPOT = ICI.parents[1]
EXPERIENCE = "P0.2_capteurs_temperature"
DOSSIER_EXP = DEPOT / "experiments" / EXPERIENCE
PROTOCOLE_COMMIT = "56ea843"   # v1.1 (v1.0 : 5a094fd)
LOGICIEL = "software/acquisition/p02_acquisition.py"

CANAUX = [  # (voie, repère, gamme ±V, bornes) — protocole § 4.2
    ("ai0", "temoin", 0.2, "15/16, 16 reliée à 28"),
    ("ai1", "L1", 1.0, "17/18"),
    ("ai2", "L2", 1.0, "19/20"),
    ("ai3", "L3", 1.0, "21/22"),
    ("ai4", "N1", 5.0, "24/25"),
    ("ai5", "N2", 5.0, "26/27"),
    ("ai6", "rail", 10.0, "29/30"),
    ("ai7", "N3", 5.0, "31/32"),
]
NTC = ["N1", "N2", "N3"]
LM35 = ["L1", "L2", "L3"]
FS = 200.0              # éch./s par voie
CONV_HZ = 20_000.0      # horloge de conversion : 50 µs d'établissement par voie
PERIODE_LENTE = 2.0     # s, SDM et 1124
GAMME_SDM_PT100 = 600   # Ω
GAMME_SDM_10K = 60000   # Ω
SONDES = ["G1", "G2", "B2", "B1"]
PALIERS = [("palier1", "≈ 8 °C (eau du réfrigérateur)"),
           ("palier2", "≈ 15 °C"),
           ("palier3", "≈ ambiante"),
           ("palier4", "≈ 30 °C"),
           ("palier5", "≈ 38 °C")]
SEUIL_C8 = 0.03         # °C/min
MAX_REPRISES = 2
DUREES = {  # s
    "normal": {"attente_A": 600, "attente_ref": 600, "attente_B": 900, "fenetre": 300,
               "prolongation": 600, "rappels_B": (300, 600), "affichage": 30},
    "essai": {"attente_A": 20, "attente_ref": 20, "attente_B": 30, "fenetre": 30,
              "prolongation": 20, "rappels_B": (10, 20), "affichage": 10},
    "simulation": {"attente_A": 3, "attente_ref": 3, "attente_B": 4, "fenetre": 10,
                   "prolongation": 3, "rappels_B": (1, 2), "affichage": 2},
}

# --------------------------------------------------------------------------- conversions
# Pour l'affichage et le contrôle sur le moment seulement : l'analyse du protocole est
# faite par software/analysis/p02_analyse.py.
A_CVD, B_CVD, R0_PT = 3.9083e-3, -5.775e-7, 100.0


def r_pt100(t: float) -> float:
    return R0_PT * (1 + A_CVD * t + B_CVD * t * t)


def t_pt100(r: float) -> float:
    """IEC 60751, branche T ≥ 0 (écart < 1 mK près de 0 °C)."""
    return (-A_CVD + math.sqrt(A_CVD ** 2 - 4 * B_CVD * (1 - r / R0_PT))) / (2 * B_CVD)


def r_ntc(t: float, b: float = 3435.0, r25: float = 10_000.0) -> float:
    return r25 * math.exp(b * (1 / (t + 273.15) - 1 / 298.15))


def t_ntc(r: float, b: float = 3435.0, r25: float = 10_000.0) -> float:
    return 1 / (1 / 298.15 + math.log(r / r25) / b) - 273.15


def physique(volts: dict, r_pont: dict) -> dict:
    """Volts moyens par repère → grandeurs lisibles (nominales, sans correction)."""
    out = {"temoin_uV": volts["temoin"] * 1e6, "rail_V": volts["rail"]}
    for rep in LM35:
        out[rep] = volts[rep] * 100.0
    for rep in NTC:
        v = volts[rep]
        try:
            r = r_pont[rep] * (volts["rail"] - v) / v
            out[rep] = t_ntc(r)
            out[rep + "_R"] = r
        except (ValueError, ZeroDivisionError):
            out[rep], out[rep + "_R"] = float("nan"), float("nan")
    return out


def f(x, fmt=".3f") -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, fmt)


# --------------------------------------------------------------------------- matériel réel
class Daq8(DaqReel):
    """USB-6210 : 8 voies différentielles, enregistrement continu dans un fil séparé."""

    def demarrer(self, chemin: Path) -> dict:
        tache = self.nidaqmx.Task()
        voies = []
        for v, _rep, g, _b in CANAUX:
            voies.append(tache.ai_channels.add_ai_voltage_chan(
                f"{self.device}/{v}", terminal_config=self.diff, min_val=-g, max_val=g))
        tache.timing.cfg_samp_clk_timing(FS, sample_mode=self.AcquisitionType.CONTINUOUS,
                                         samps_per_chan=int(FS * 60))
        try:
            tache.timing.ai_conv_rate = CONV_HZ
        except Exception:  # noqa: BLE001
            pass
        coeffs = [[float(c) for c in vo.ai_dev_scaling_coeff] for vo in voies]
        info = {"frequence_reelle_Hz": float(tache.timing.samp_clk_rate),
                "frequence_conversion_Hz": float(tache.timing.ai_conv_rate),
                "coefficients": coeffs,
                "gammes_reelles_V": [[float(vo.ai_rng_low), float(vo.ai_rng_high)] for vo in voies]}
        self._preparer(chemin, coeffs)
        lecteur = self.Reader(tache.in_stream)
        self._tache = tache
        self.t0 = maintenant()
        tache.start()

        def lire_bloc(n):
            tampon = np.zeros((len(CANAUX), n), dtype=np.int16)
            lecteur.read_int16(tampon, number_of_samples_per_channel=n, timeout=10.0)
            return tampon
        self._lancer(lire_bloc)
        return info

    def _preparer(self, chemin, coeffs):
        self.chemin, self.coeffs = chemin, coeffs
        self.n = 0
        self.dernier: dict | None = None
        self.erreur: Exception | None = None
        self._arret = threading.Event()

    def _lancer(self, lire_bloc):
        def boucle():
            bloc = int(FS)
            try:
                with open(self.chemin, "wb") as fbin:
                    while not self._arret.is_set():
                        t = lire_bloc(bloc)
                        fbin.write(np.ascontiguousarray(t.T).astype("<i2").tobytes())
                        self.n += bloc
                        self.dernier = {rep: float(np.polynomial.polynomial.polyval(
                            t[i].astype(np.float64), self.coeffs[i]).mean())
                            for i, (_v, rep, _g, _b) in enumerate(CANAUX)}
            except Exception as e:  # noqa: BLE001
                self.erreur = e
        self._fil = threading.Thread(target=boucle, daemon=True)
        self._fil.start()

    def arreter(self) -> int:
        self._arret.set()
        self._fil.join(timeout=15)
        tache = getattr(self, "_tache", None)
        if tache is not None:
            tache.stop()
            tache.close()
            self._tache = None
        return self.n


class SdmOhm(Scpi):
    """SDM3045X en résistance 4 fils (« 4W Ω »)."""

    def __init__(self, cfg: dict):
        super().__init__(cfg)
        self.verrou = threading.Lock()
        self.mode = None

    def configurer(self, gamme: int) -> list[str]:
        notes = []
        with self.verrou:
            self.ecrire(f"CONFigure:FRESistance {gamme}")
            try:
                self.ecrire("SENSe:FRESistance:NPLC 10")
            except Exception as e:  # noqa: BLE001
                notes.append(f"NPLC 10 : {e}")
            err = self.demander("SYSTem:ERRor?")
        if not err.startswith(("0", "+0")):
            notes.append(f"SYST:ERR? → {err}")
        return notes

    def lire(self) -> float:
        with self.verrou:
            return float(self.demander("READ?"))

    def regler_mode(self, _mode: str) -> None:   # utile seulement en simulation
        pass


# --------------------------------------------------------------------------- simulation
class Monde:
    """État physique fictif partagé par les instruments simulés."""

    def __init__(self):
        self.rng = np.random.default_rng(20261203)
        self.t_bain = 0.0          # température de l'eau ou de la glace
        self.t_air = 21.0
        self.lm35_dans_bain = False
        self.ntc_dans_bain = True
        self.sdm_mode = "pt"       # pt | rrr | res
        self.r_blanc = 2.03
        self.r_rr = 4.05
        self.r_res_courante = 10_000.0
        self.r_pont = {"N1": 9987.0, "N2": 10012.0, "N3": 10004.0}
        self.b = {"N1": 3435.0, "N2": 3470.0, "N3": 3435.0}
        self.offs_lm35 = {"L1": 0.002, "L2": -0.003, "L3": 0.001}
        self.t0_sim = time.monotonic()

    def temperature_bain(self) -> float:
        return self.t_bain + 0.002 * (time.monotonic() - self.t0_sim) / 60


class SimDaq(Daq8):
    def __init__(self, monde: Monde):  # noqa: D107 — pas d'appel à DaqReel.__init__
        self.m = monde

    def identite(self) -> str:
        return "SIMULATION (NI USB-6210 fictive)"

    def temperature(self):
        return 25.0

    def demarrer(self, chemin: Path) -> dict:
        lsb = {g: 2 * g / 65536 for _v, _r, g, _b in CANAUX}
        coeffs = [[0.0, lsb[g], 0.0, 0.0] for _v, _r, g, _b in CANAUX]
        self._preparer(chemin, coeffs)
        self.t0 = maintenant()
        m = self.m

        def lire_bloc(n):
            time.sleep(n / FS)
            tb = m.temperature_bain()
            t_lm = tb if m.lm35_dans_bain else m.t_air
            t_ntc = tb if m.ntc_dans_bain else m.t_air
            v = {"temoin": 0.0, "rail": 5.0012}
            for rep in LM35:
                v[rep] = 0.01 * t_lm + m.offs_lm35[rep]
            for rep in NTC:
                r = r_ntc(t_ntc, m.b[rep])
                v[rep] = v["rail"] * m.r_pont[rep] / (r + m.r_pont[rep])
            t = np.zeros((len(CANAUX), n), dtype=np.int16)
            for i, (_vo, rep, g, _b) in enumerate(CANAUX):
                bruit = m.rng.normal(0, 9e-6 + lsb[g] / 3, n)
                t[i] = np.clip(np.round((v[rep] + bruit) / lsb[g]), -32768, 32767)
            return t
        self._lancer(lire_bloc)
        return {"frequence_reelle_Hz": FS, "frequence_conversion_Hz": CONV_HZ,
                "coefficients": coeffs,
                "gammes_reelles_V": [[-g, g] for _v, _r, g, _b in CANAUX]}

    def arreter(self) -> int:
        return super().arreter()


class SimSdm:
    def __init__(self, monde: Monde):
        self.m = monde

    def demander(self, _cmd):
        return "SIMULATION (SDM3045X fictif)"

    def configurer(self, _gamme):
        return []

    def regler_mode(self, mode: str) -> None:
        self.m.sdm_mode = mode

    def lire(self) -> float:
        m = self.m
        time.sleep(0.05)
        if m.sdm_mode == "rrr":
            return round(m.r_rr + m.rng.normal(0, 0.001), 4)
        if m.sdm_mode == "res":
            return round(m.r_res_courante + m.rng.normal(0, 0.3), 2)
        return round(r_pt100(m.temperature_bain() + 0.05) + m.r_blanc + m.rng.normal(0, 0.002), 4)


# --------------------------------------------------------------------------- lectures lentes
class Lent:
    """SDM et 1124 toutes les 2 s dans un fil séparé, vers un CSV ; garde les lignes en mémoire."""

    COLONNES = ["horodatage", "t_rel_s", "etape", "R_lue_ohm", "T_1124_C", "rapport_1124"]

    def __init__(self, chemin: Path, sdm, lire_1124, t0: datetime):
        self.chemin, self.sdm, self.lire_1124, self.t0 = chemin, sdm, lire_1124, t0
        self.etape = "attente"
        self.lignes: list[dict] = []
        self.notes: list[str] = []
        self._arret = threading.Event()
        self._fil = threading.Thread(target=self._boucle, daemon=True)

    def demarrer(self) -> None:
        with open(self.chemin, "w", newline="", encoding="utf-8") as fc:
            csv.writer(fc).writerow(self.COLONNES)
        self._fil.start()

    def _mesurer(self) -> None:
        t = maintenant()
        try:
            r = self.sdm.lire()
        except Exception as e:  # noqa: BLE001
            r = None
            self.notes.append(f"{t.isoformat(timespec='seconds')} SDM : {e}")
        t1124 = ratio = None
        if self.lire_1124:
            try:
                t1124, ratio = self.lire_1124()
            except Exception as e:  # noqa: BLE001
                self.notes.append(f"{t.isoformat(timespec='seconds')} 1124 : {e}")
        ligne = {"horodatage": t.isoformat(timespec="milliseconds"),
                 "t_rel_s": (t - self.t0).total_seconds(), "etape": self.etape,
                 "R_lue_ohm": r, "T_1124_C": t1124, "rapport_1124": ratio}
        self.lignes.append(ligne)
        with open(self.chemin, "a", newline="", encoding="utf-8") as fc:
            csv.writer(fc).writerow([
                ligne["horodatage"], f"{ligne['t_rel_s']:.3f}", ligne["etape"],
                "" if r is None else f"{r:.5f}",
                "" if t1124 is None else f"{t1124:.3f}",
                "" if ratio is None else f"{ratio:.6f}"])

    def _boucle(self) -> None:
        prochain = time.monotonic()
        while not self._arret.is_set():
            self._mesurer()
            prochain += PERIODE_LENTE
            self._arret.wait(max(0.0, prochain - time.monotonic()))

    def arreter(self) -> None:
        self._arret.set()
        self._fil.join(timeout=15)

    def derniere(self) -> dict | None:
        return self.lignes[-1] if self.lignes else None


def qualite_fenetre(lignes: list[dict], t1: float, t2: float, rrr: float) -> dict:
    """T_réf (PT100, fils compensés, SANS correction ΔR₀) sur [t1, t2] : moyenne, écart-type, pente."""
    pts = [(l["t_rel_s"], t_pt100(l["R_lue_ohm"] - rrr / 2)) for l in lignes
           if t1 <= l["t_rel_s"] <= t2 and l["R_lue_ohm"] is not None]
    if len(pts) < 3:
        return {"n_lectures_sdm": len(pts)}
    t, temp = np.array(pts).T
    pente = float(np.polyfit(t / 60.0, temp, 1)[0])
    r = [l["R_lue_ohm"] for l in lignes if t1 <= l["t_rel_s"] <= t2 and l["R_lue_ohm"] is not None]
    t1124 = [l["T_1124_C"] for l in lignes if t1 <= l["t_rel_s"] <= t2 and l["T_1124_C"] is not None]
    return {"n_lectures_sdm": len(pts),
            "R_lue_moyenne_ohm": round(float(np.mean(r)), 5),
            "T_ref_moyenne_C": round(float(temp.mean()), 4),
            "T_ref_ecart_type_C": round(float(temp.std(ddof=1)), 4),
            "T_ref_pente_C_par_min": round(pente, 4),
            "T_1124_moyenne_C": round(float(np.mean(t1124)), 3) if t1124 else None}


# --------------------------------------------------------------------------- session
class Session:
    def __init__(self, args, dossier: Path, daq, sdm, lire_1124, idn: dict, r_pont: dict,
                 monde: Monde | None):
        self.args, self.dossier, self.daq, self.sdm = args, dossier, daq, sdm
        self.lire_1124, self.idn, self.r_pont, self.monde = lire_1124, idn, r_pont, monde
        self.auto = args.oui
        self.D = DUREES["simulation" if args.simulation else ("essai" if args.essai else "normal")]
        self.type = "essai_preliminaire" if (args.essai or args.simulation) else "mesure"
        self.protocole_commit = git("rev-parse", PROTOCOLE_COMMIT) or PROTOCOLE_COMMIT
        self.logiciel_commit = commit_logiciel()
        self.fichiers: list[dict] = []
        self.rrr: list[dict] = []
        self.sdm_notes: list[str] = []
        self.debut = maintenant()
        self.rrr_csv = dossier / f"{horodatage(self.debut)}_P0.2_Rrr.csv"

    # ---------------------------------------------------------------- aides
    def ajouter(self, chemin: Path, role: str) -> None:
        self.fichiers.append({"fichier": chemin.name, "role": role, "sha256": sha256(chemin)})

    def mode_sdm(self, mode: str) -> None:
        self.sdm.regler_mode(mode)

    def statut(self, reste: float, lent: Lent | None, rrr: float, partie: str) -> str:
        mm, ss = divmod(int(reste), 60)
        txt = f"  {mm:02d}:{ss:02d} restantes"
        d = lent.derniere() if lent else None
        if d and d["R_lue_ohm"] is not None:
            txt += f" | T_réf {t_pt100(d['R_lue_ohm'] - rrr / 2):.3f} °C"
        if self.daq.dernier:
            p = physique(self.daq.dernier, self.r_pont)
            if partie == "B":
                txt += " | " + " ".join(f"{k} {f(p[k], '.2f')}" for k in LM35 + NTC)
                if d and d["T_1124_C"] is not None:
                    txt += f" P1 {d['T_1124_C']:.2f}"
            else:
                txt += " | " + " ".join(f"{k} {f(p[k], '.2f')}" for k in NTC)
        return txt

    def attendre(self, duree: float, lent: Lent | None, rrr: float, partie: str,
                 rappels=()) -> None:
        fin = time.monotonic() + duree
        rappels = sorted(rappels)
        prochain = time.monotonic()
        while (reste := fin - time.monotonic()) > 0:
            if self.daq.erreur:
                raise RuntimeError(f"USB-6210 : {self.daq.erreur}")
            ecoule = duree - reste
            while rappels and ecoule >= rappels[0]:
                rappels.pop(0)
                print("\a  >>> Agiter doucement le sachet maintenant (quelques secondes).", flush=True)
            if time.monotonic() >= prochain:
                print(self.statut(reste, lent, rrr, partie), flush=True)
                prochain += self.D["affichage"]
            time.sleep(min(1.0, reste))

    def mesurer_rrr(self, sonde: str, moment: str, recabler: bool) -> float:
        pause(f"Mesure de R_rr de la sonde {sonde} ({moment}) — SDM en 4W Ω :\n"
              "  HI + HI Sense ensemble sur ROUGE A ; LO + LO Sense ensemble sur ROUGE B.", self.auto)
        self.mode_sdm("rrr")
        self.sdm_notes += self.sdm.configurer(GAMME_SDM_PT100)
        vals = [self.sdm.lire() for _ in range(10)]
        med = float(np.median(vals))
        print(f"  R_rr({sonde}) = {med:.4f} Ω (étendue {max(vals) - min(vals):.4f} Ω)")
        ligne = {"horodatage": maintenant().isoformat(timespec="seconds"), "sonde": sonde,
                 "moment": moment, "R_rr_mediane_ohm": round(med, 5),
                 "lectures": " ".join(f"{v:.5f}" for v in vals)}
        self.rrr.append(ligne)
        nouveau = not self.rrr_csv.exists()
        with open(self.rrr_csv, "a", newline="", encoding="utf-8") as fc:
            w = csv.DictWriter(fc, fieldnames=list(ligne))
            if nouveau:
                w.writeheader()
            w.writerow(ligne)
        if recabler:
            pause(f"Recâbler {sonde} en pseudo-4 fils :\n"
                  "  HI + HI Sense ensemble sur BLANC ; LO sur ROUGE A ; LO Sense sur ROUGE B.",
                  self.auto)
        self.mode_sdm("pt")
        return med

    # ---------------------------------------------------------------- un enregistrement
    def enregistrer(self, nom: str, partie: str, sonde: str, rrr: float, attente: float,
                    consigne: str, rappels=(), reprises: int = 0) -> dict:
        debut = maintenant()
        base = f"{horodatage(debut)}_P0.2_{nom}"
        fbin, fcsv = self.dossier / f"{base}.bin", self.dossier / f"{base}_lent.csv"
        print(f"\n  → {fbin.name} (enregistrement continu : attente puis fenêtre)", flush=True)
        temp_carte_debut = self.daq.temperature()
        self.sdm_notes += self.sdm.configurer(GAMME_SDM_PT100)
        info = self.daq.demarrer(fbin)
        lent = Lent(fcsv, self.sdm, self.lire_1124, self.daq.t0)
        lent.demarrer()
        fenetres: list[dict] = []
        interrompu = False
        try:
            lent.etape = "attente"
            self.attendre(attente, lent, rrr, partie, rappels)
            for k in range(reprises + 1):
                if k > 0:
                    lent.etape = f"prolongation{k}"
                    print(f"  Prolongation {k} : {self.D['prolongation'] // 60 or self.D['prolongation']}"
                          f"{' min' if self.D['prolongation'] >= 60 else ' s'}")
                    self.attendre(self.D["prolongation"], lent, rrr, partie)
                if partie == "A":
                    pause("Remuer doucement la glace AUTOUR de la sonde (pas pendant la fenêtre).\n"
                          "Entrée = début de la fenêtre de 5 min.", self.auto)
                else:
                    pause("Ne plus toucher au montage. Entrée = début de la fenêtre de 5 min.", self.auto)
                lent.etape = f"fenetre{k + 1}"
                t1 = (maintenant() - self.daq.t0).total_seconds()
                self.attendre(self.D["fenetre"], lent, rrr, partie)
                t2 = (maintenant() - self.daq.t0).total_seconds()
                lent.etape = "apres"
                q = qualite_fenetre(lent.lignes, t1, t2, rrr)
                fen = {"nom": f"fenetre{k + 1}",
                       "t_debut_s": round(t1, 3), "t_fin_s": round(t2, 3),
                       "indice_debut": int(round(t1 * info["frequence_reelle_Hz"])),
                       "indice_fin": int(round(t2 * info["frequence_reelle_Hz"])), **q}
                fenetres.append(fen)
                print(f"  Fenêtre {k + 1} : T_réf {f(q.get('T_ref_moyenne_C'), '.4f')} °C, "
                      f"écart-type {f(q.get('T_ref_ecart_type_C'), '.4f')} °C, "
                      f"pente {f(q.get('T_ref_pente_C_par_min'), '+.4f')} °C/min")
                if partie != "B":
                    break
                pente = q.get("T_ref_pente_C_par_min")
                ok = pente is not None and abs(pente) <= SEUIL_C8
                fen["C8_respecte"] = ok
                if ok:
                    break
                if k < reprises:
                    print(f"  Dérive > {SEUIL_C8} °C/min : prolongation et nouvelle fenêtre.")
                else:
                    print(f"  Dérive toujours > {SEUIL_C8} °C/min après {reprises} reprises : "
                          "palier signalé (C8), on continue.")
        except KeyboardInterrupt:
            interrompu = True
            print("\nInterrompu par l'opérateur.")
        finally:
            lent.arreter()
            n = self.daq.arreter()
        fin = maintenant()
        if self.daq.erreur:
            print(f"ATTENTION : erreur de la USB-6210 : {self.daq.erreur}")
        self.ajouter(fbin, f"{partie} {nom}")
        self.ajouter(fcsv, f"{partie} {nom} (lent)")
        meta = {
            "schema_version": 1,
            "mesure": {
                "fichier": fbin.name, "sha256": sha256(fbin),
                "experience": EXPERIENCE, "partie": partie, "enregistrement": nom,
                "protocole_commit": self.protocole_commit,
                "logiciel_commit": self.logiciel_commit, "logiciel": LOGICIEL,
                "type": self.type, "operateur": "Steve Beaulieu",
                "debut": debut.isoformat(timespec="seconds"), "fin": fin.isoformat(timespec="seconds"),
                "interrompu": interrompu,
                "erreur_daq": None if not self.daq.erreur else str(self.daq.erreur),
            },
            "montage": {
                "sonde_pt100": sonde, "consigne": consigne,
                "pt100_cablage": "pseudo-4 fils : HI + HI Sense sur blanc, LO sur rouge A, "
                                 "LO Sense sur rouge B ; R_PT100 = R_lue − R_rr/2",
                "R_rr_ohm": round(rrr, 5),
                "dans_le_bain": ("PT100 " + sonde + ", N1–N3" if partie == "A"
                                 else f"bloc : {sonde}, L1–L3, N1–N3, P1 (double sachet)"),
                "resistances_pont_ohm": self.r_pont,
                "alimentation_capteurs": "SPD3303X-E CH3, 5 V, flottant ; − relié à AI GND (28)",
            },
            "acquisition": {
                "instrument": "NI USB-6210", "idn": self.idn.get("daq", ""),
                "configuration_entree": "DIFF", "frequence_echantillonnage_Hz": FS,
                "frequence_reelle_Hz": info["frequence_reelle_Hz"],
                "frequence_conversion_Hz": info["frequence_conversion_Hz"],
                "debut_horloge_poste": self.daq.t0.isoformat(timespec="milliseconds"),
                "nombre_echantillons_par_voie": n,
                "disposition": "entrelacée : échantillon k de chaque voie, dans l'ordre de `canaux`",
                "format": "int16 brut petit-boutiste, V = somme(c[i]*brut**i)",
                "canaux": [{"voie": v, "repere": rep, "gamme_V": g, "bornes": b,
                            "gamme_reelle_V": info["gammes_reelles_V"][i],
                            "coefficients_echelle": info["coefficients"][i]}
                           for i, (v, rep, g, b) in enumerate(CANAUX)],
                "temperature_carte_C": {"debut": temp_carte_debut, "fin": self.daq.temperature()},
            },
            "lent": {
                "fichier": fcsv.name, "sha256": sha256(fcsv), "periode_s": PERIODE_LENTE,
                "sdm": {"idn": self.idn.get("sdm", ""), "fonction": "FRES (4W Ω)",
                        "gamme_ohm": GAMME_SDM_PT100, "nplc_demande": 10},
                "sonde_1124": self.idn.get("p1124", "absente"),
                "erreurs": lent.notes or None,
            },
            "fenetres": fenetres,
            "fenetre_retenue": fenetres[-1]["nom"] if fenetres else None,
            "environnement": {"remarques": self.args.remarques},
        }
        with open(fbin.with_suffix(".meta.yaml"), "w", encoding="utf-8") as fy:
            yaml.safe_dump(meta, fy, allow_unicode=True, sort_keys=False)
        if interrompu:
            raise KeyboardInterrupt
        return {"nom": nom, "sonde": sonde, "R_rr_ohm": rrr,
                "fenetre": fenetres[-1] if fenetres else {}}

    # ---------------------------------------------------------------- parties
    def partie_a(self, sondes: list[str]) -> tuple[str, float]:
        m = self.monde
        pause("[4–5] Bain de glace prêt (glace tassée, baignée, 10 min de repos).\n"
              "  N1, N2, N3 dans leur sachet, au centre de la glace.\n"
              "  LM35 et 1124 HORS du bain.", self.auto)
        if m:
            m.t_bain, m.ntc_dans_bain, m.lm35_dans_bain = 0.0, True, False
        resultats = []
        for sonde in sondes:
            print(f"\n[6] PT100 {sonde}")
            rrr = self.mesurer_rrr(sonde, "partie A, 6a", recabler=True)
            pause(f"[6b] Plonger {sonde} d'au moins 5 cm au centre de la glace, sans toucher la paroi.\n"
                  "Entrée = début de l'attente de 10 min.", self.auto)
            r = self.enregistrer(f"A_{sonde}", "A", sonde, rrr, self.D["attente_A"],
                                 "point de glace")
            fen = r["fenetre"]
            t0 = fen.get("T_ref_moyenne_C")
            sd = fen.get("T_ref_ecart_type_C")
            r["C1"] = sd is not None and sd <= 0.02
            r["C2"] = t0 is not None and abs(t0) <= 1.0
            print(f"  {sonde} : T(0 °C) = {f(t0, '+.4f')} °C → C1 {'OK' if r['C1'] else 'NON'}, "
                  f"C2 {'OK' if r['C2'] else 'NON'}   (contrôle sur le moment, pas le verdict)")
            resultats.append(r)
            if m:
                m.r_blanc, m.r_rr = 2.0 + 0.1 * len(resultats), 4.0 + 0.2 * len(resultats)

        valides = [r for r in resultats if r["C1"] and r["C2"]]
        if valides:
            meilleur = min(valides, key=lambda r: (round(abs(r["fenetre"]["T_ref_moyenne_C"]), 3),
                                                   r["R_rr_ohm"]))
            suggestion = meilleur["sonde"]
        else:
            suggestion = ""
            print("ATTENTION : aucune PT100 ne respecte C1 et C2. Selon le protocole, la session "
                  "devrait être reprise.")
        print("\n[7] Choix de la référence (C1, C2, puis plus petit |écart| à 0 °C, puis plus petite R_rr)")
        for r in resultats:
            fen = r["fenetre"]
            print(f"  {r['sonde']} : T0 {f(fen.get('T_ref_moyenne_C'), '+.4f')} °C, "
                  f"σ {f(fen.get('T_ref_ecart_type_C'), '.4f')} °C, R_rr {r['R_rr_ohm']:.4f} Ω")
        choix = demander(f"Sonde de référence [{suggestion or 'aucune suggestion'}] :",
                         self.auto, suggestion) or suggestion
        self.choix_reference = {"suggestion": suggestion, "choix": choix,
                                "sondes": [{"sonde": r["sonde"], "R_rr_ohm": round(r["R_rr_ohm"], 5),
                                            "C1": r["C1"], "C2": r["C2"], **{
                                                k: r["fenetre"].get(k) for k in
                                                ("T_ref_moyenne_C", "T_ref_ecart_type_C")}}
                                           for r in resultats]}

        print(f"\n[7b] Référence {choix} : rebranchement définitif")
        rrr = self.mesurer_rrr(choix, "partie A, 7b", recabler=True)
        pause(f"Plonger {choix} au centre de la glace. À PARTIR D'ICI, NE PLUS LA DÉBRANCHER.\n"
              "Entrée = début de l'attente de 10 min.", self.auto)
        r = self.enregistrer(f"A_ref-{choix}", "A", choix, rrr, self.D["attente_ref"],
                             "point de glace, référence (fixe ΔR₀)")
        q = r["fenetre"]
        if q.get("R_lue_moyenne_ohm") is not None:
            d_r0 = q["R_lue_moyenne_ohm"] - rrr / 2 - R0_PT
            print(f"  ΔR₀ provisoire = {d_r0:+.4f} Ω ({d_r0 / 0.391:+.3f} °C)")
        return choix, rrr

    def partie_b(self, ref: str, rrr: float) -> None:
        m = self.monde
        pause(f"[8] Sortir {ref} de la glace et la sécher SANS la débrancher.\n"
              "  Former le bloc autour de sa pointe (L1–L3, N1–N3, P1), ruban d'aluminium,\n"
              "  double sachet étanche, air chassé.", self.auto)
        if m:
            m.lm35_dans_bain = m.ntc_dans_bain = True
        self.t_amb_debut_b = nombre_ou_rien(demander(
            "Température ambiante au début de la partie B (°C, vide si inconnue) :", self.auto))
        cibles = [8.0, 15.0, 21.0, 30.0, 38.0]
        for (nom, consigne), cible in zip(PALIERS, cibles):
            print(f"\n[9] {nom} : {consigne}")
            pause(f"Vider le thermos, le remplir d'eau {consigne}. Plonger le sachet, bloc au centre,\n"
                  "sans toucher la paroi ; poser le bouchon.\n"
                  "Entrée = début de l'attente de 15 min (rappels pour agiter à 5 et 10 min).",
                  self.auto)
            if m:
                m.t_bain, m.t0_sim = cible, time.monotonic()
            self.enregistrer(f"B_{nom}", "B", ref, rrr, self.D["attente_B"], consigne,
                             rappels=self.D["rappels_B"], reprises=MAX_REPRISES)


def charger_resistances(args) -> tuple[dict, str]:
    """Dernier fichier *_P0.2_resistances_pont.yaml ; sinon saisie manuelle."""
    dossiers = [DOSSIER_EXP / "data" / "raw"] + ([DOSSIER_EXP / "essais"] if args.essai else [])
    trouves = sorted((p for d in dossiers if d.exists()
                      for p in d.rglob("*_P0.2_resistances_pont.yaml")), key=lambda p: p.name)
    if args.simulation:
        return {"N1": 9987.0, "N2": 10012.0, "N3": 10004.0}, "simulation"
    if trouves:
        with open(trouves[-1], encoding="utf-8") as fy:
            d = yaml.safe_load(fy)
        r = {k: float(v["mediane_ohm"]) for k, v in d["resistances"].items()}
        print(f"  Résistances de pont ({trouves[-1].name}) : "
              + ", ".join(f"{k} {v:.1f} Ω" for k, v in r.items()))
        return r, trouves[-1].name
    print("  Aucun fichier de résistances : saisie manuelle (à consigner comme écart).")
    r = {}
    for k in NTC:
        r[k] = nombre_ou_rien(demander(f"  Résistance de pont de {k} (Ω) :", args.oui, "10000")) or 10000.0
    return r, "saisie manuelle"


def ouvrir_materiel(args, monde: Monde | None):
    if monde:
        daq, sdm = SimDaq(monde), SimSdm(monde)
        lire_1124 = None if args.sans_phidget else (
            lambda: (monde.t_air + 0.3 if not monde.lm35_dans_bain else monde.temperature_bain() + 0.4,
                     0.37))
        idn = {"daq": daq.identite(), "sdm": sdm.demander("*IDN?")}
        if lire_1124:
            idn["p1124"] = "SIMULATION (sonde 1124 fictive)"
        return daq, sdm, lire_1124, idn
    from instruments import charger_config
    cfg = charger_config()
    daq = Daq8(cfg["daq"]["usb6210"]["device"])
    sdm = SdmOhm(cfg["instruments"]["multimetre"])
    idn = {"daq": daq.identite(), "sdm": sdm.demander("*IDN?")}
    lire_1124 = None
    if not args.sans_phidget:
        lire_1124, idn["p1124"] = lecteur_phidget(cfg["phidget"])
    return daq, sdm, lire_1124, idn


# --------------------------------------------------------------------------- commandes
def cmd_resistances(args) -> int:
    """Étape 1 : valeur réelle des résistances de pont, au SDM en 4 fils."""
    monde = Monde() if args.simulation else None
    _daq, sdm, _l, idn = ouvrir_materiel(argparse.Namespace(**{**vars(args), "sans_phidget": True}), monde)
    dossier = (DOSSIER_EXP / "essais" / "resistances") if args.essai else (DOSSIER_EXP / "data" / "raw")
    if args.sortie:
        dossier = args.sortie
    dossier.mkdir(parents=True, exist_ok=True)
    debut = maintenant()
    notes = sdm.configurer(GAMME_SDM_10K)
    sdm.regler_mode("res")
    res = {}
    for k in NTC:
        pause(f"Résistance de pont de {k} : HI + HI Sense sur une patte, LO + LO Sense sur l'autre\n"
              "(pinces au plus près du corps de la résistance ; ne pas la tenir dans les doigts).", args.oui)
        if monde:
            monde.r_res_courante = monde.r_pont[k]
        vals = [sdm.lire() for _ in range(10)]
        res[k] = {"mediane_ohm": round(float(np.median(vals)), 3),
                  "etendue_ohm": round(max(vals) - min(vals), 3),
                  "lectures": [round(v, 3) for v in vals]}
        print(f"  {k} : {res[k]['mediane_ohm']:.2f} Ω")
    chemin = dossier / f"{horodatage(debut)}_P0.2_resistances_pont.yaml"
    with open(chemin, "w", encoding="utf-8") as fy:
        yaml.safe_dump({"experience": EXPERIENCE, "etape": "§ 8, étape 1",
                        "type": "essai_preliminaire" if (args.essai or args.simulation) else "mesure",
                        "protocole_commit": git("rev-parse", PROTOCOLE_COMMIT) or PROTOCOLE_COMMIT,
                        "logiciel_commit": commit_logiciel(), "logiciel": LOGICIEL,
                        "date": debut.isoformat(timespec="seconds"),
                        "instrument": idn["sdm"], "fonction": "FRES (4W Ω)",
                        "gamme_ohm": GAMME_SDM_10K, "notes_sdm": notes or None,
                        "resistances": res}, fy, allow_unicode=True, sort_keys=False)
    print(f"Enregistré : {chemin}")
    return 0


def cmd_controle(args) -> int:
    """Étape 2 : 3 s sur les 8 voies, une lecture SDM et 1124. Rien n'est conservé."""
    monde = Monde() if args.simulation else None
    if monde:
        monde.ntc_dans_bain = False
    daq, sdm, lire_1124, idn = ouvrir_materiel(args, monde)
    r_pont, _src = charger_resistances(args)
    for k, v in idn.items():
        print(f"  {k} : {v}")
    with tempfile.TemporaryDirectory() as tmp:
        chemin = Path(tmp) / "controle.bin"
        info = daq.demarrer(chemin)
        time.sleep(3.2)
        n = daq.arreter()
        if daq.erreur:
            print(f"ERREUR USB-6210 : {daq.erreur}")
            return 1
        brut = np.fromfile(chemin, dtype="<i2").reshape(-1, len(CANAUX)).T.astype(np.float64)
    print(f"\n  USB-6210 : {n} éch./voie à {info['frequence_reelle_Hz']:g} éch./s, "
          f"conversion {info['frequence_conversion_Hz']:g} Hz")
    volts = {}
    for i, (v, rep, g, b) in enumerate(CANAUX):
        x = np.polynomial.polynomial.polyval(brut[i], info["coefficients"][i])
        volts[rep] = float(x.mean())
        sat = np.mean(np.abs(x) > 0.98 * g) * 100
        print(f"  {v} {rep:7s} (bornes {b:22s}) : {x.mean():+.6f} V, écart-type {x.std() * 1e6:7.1f} µV"
              + (f"   ← SATURATION {sat:.0f} %" if sat > 0 else ""))
    p = physique(volts, r_pont)
    print("\n  Lecture nominale (sans correction) :")
    print(f"    témoin {p['temoin_uV']:+.1f} µV (attendu ≈ 0) ; rail {p['rail_V']:.4f} V (attendu ≈ 5)")
    for k in LM35:
        print(f"    {k} : {f(p[k], '.2f')} °C")
    for k in NTC:
        print(f"    {k} : {f(p[k], '.2f')} °C  (R ≈ {f(p[k + '_R'], '.0f')} Ω, B = 3435 supposé)")
    try:
        sdm.configurer(GAMME_SDM_PT100)
        r = sdm.lire()
        print(f"  SDM (4W Ω, 600 Ω) : {r:.4f} Ω  → sans compensation des fils ≈ {t_pt100(r):.2f} °C"
              if r < 1e6 else f"  SDM : {r:g} Ω (circuit ouvert ?)")
    except Exception as e:  # noqa: BLE001
        print(f"  SDM : {e}")
    if lire_1124:
        t, ratio = lire_1124()
        print(f"  1124 : {t:.2f} °C (rapport {ratio:.5f})")
    return 0


def cmd_session(args) -> int:
    parties = {x.strip().upper() for x in args.parties.split(",") if x.strip()}
    monde = Monde() if args.simulation else None
    print(f"P0.2 — protocole gelé au commit {PROTOCOLE_COMMIT}. Parties : {', '.join(sorted(parties))}")
    if not (args.essai or args.simulation):
        pause("Vérifier : réchauffement de 30 min fait, résistances de pont mesurées (étape 1),\n"
              "contrôle des voies et oscilloscope faits (étape 2), SPD CH3 à 5 V allumé.", args.oui)
    args.remarques = demander("Remarques (appareils en marche, chauffage, etc.) :", args.oui)
    debut = maintenant()
    if args.sortie:
        dossier = args.sortie
    elif args.essai:
        dossier = DOSSIER_EXP / "essais" / horodatage(debut)
    else:
        dossier = DOSSIER_EXP / "data" / "raw"
    dossier.mkdir(parents=True, exist_ok=True)

    daq, sdm, lire_1124, idn = ouvrir_materiel(args, monde)
    r_pont, src_pont = charger_resistances(args)
    for k, v in idn.items():
        print(f"  {k} : {v}")
    s = Session(args, dossier, daq, sdm, lire_1124, idn, r_pont, monde)
    s.choix_reference = None
    s.t_amb_debut_b = None
    ref, rrr = args.reference, args.rrr
    t_amb_fin = sachet_sec = None
    interrompu = False
    try:
        if "A" in parties:
            ref, rrr = s.partie_a([x.strip() for x in args.sondes.split(",") if x.strip()])
        if "B" in parties:
            if not ref or rrr is None:
                ref = ref or demander("Sonde de référence :", args.oui, "G1")
                rrr = rrr if rrr is not None else nombre_ou_rien(
                    demander("R_rr de la référence (Ω) :", args.oui, "4.0"))
            s.partie_b(ref, rrr)
            print("\n[10] Fin de la partie B")
            s.mesurer_rrr(ref, "partie B, 10", recabler=False)
            sachet_sec = demander("Le sachet est-il sec à l'intérieur ? (o/n)", args.oui, "o")
            t_amb_fin = nombre_ou_rien(demander(
                "Température ambiante à la fin (°C, vide si inconnue) :", args.oui))
    except KeyboardInterrupt:
        interrompu = True
        print("\nSession interrompue. Les fichiers déjà écrits sont conservés et listés.")

    if s.rrr_csv.exists():
        s.ajouter(s.rrr_csv, "R_rr")
    sommes = dossier / f"{horodatage(debut)}_P0.2_SHA256SUMS"
    with open(sommes, "w", encoding="utf-8", newline="\n") as fs_:
        for e in s.fichiers:
            fs_.write(f"{e['sha256']}  {e['fichier']}\n")
    ecarts = [e for e in [
        None if parties == {"A", "B"} else "parties partielles",
        "sans sonde 1124" if args.sans_phidget else None,
        None if src_pont not in ("saisie manuelle",) else "résistances de pont saisies à la main",
        None if args.sondes == ",".join(SONDES) else f"sondes : {args.sondes}",
        "session interrompue" if interrompu else None] if e]
    journal = dossier / f"{horodatage(debut)}_P0.2_session.yaml"
    with open(journal, "w", encoding="utf-8") as fy:
        yaml.safe_dump({
            "experience": EXPERIENCE, "type": s.type,
            "protocole_commit": s.protocole_commit, "logiciel_commit": s.logiciel_commit,
            "debut": debut.isoformat(timespec="seconds"),
            "fin": maintenant().isoformat(timespec="seconds"),
            "parties_executees": sorted(parties),
            "ecart_protocole": "; ".join(ecarts) or None,
            "instruments": idn,
            "resistances_pont_ohm": r_pont, "resistances_pont_source": src_pont,
            "choix_reference": s.choix_reference,
            "reference": ref, "R_rr": s.rrr,
            "temperature_ambiante_C": {"debut_partie_B": s.t_amb_debut_b, "fin": t_amb_fin},
            "sachet_sec_a_la_fin": sachet_sec,
            "notes_sdm": sorted(set(s.sdm_notes)) or None,
            "remarques": args.remarques, "fichiers": s.fichiers,
        }, fy, allow_unicode=True, sort_keys=False)
    print(f"\nTerminé. {len(s.fichiers)} fichiers de données dans {dossier}\nJournal : {journal.name}")
    return 1 if interrompu else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("commande", choices=["resistances", "controle", "session"])
    p.add_argument("--essai", action="store_true", help="durées réduites, fichiers dans essais/")
    p.add_argument("--simulation", action="store_true", help="sans matériel (implique --essai)")
    p.add_argument("--parties", default="A,B", help="sous-ensemble de A,B (défaut : tout)")
    p.add_argument("--sondes", default=",".join(SONDES), help="PT100 de la partie A, dans l'ordre")
    p.add_argument("--reference", help="partie B seule : repère de la PT100 de référence")
    p.add_argument("--rrr", type=float, help="partie B seule : R_rr de la référence (Ω)")
    p.add_argument("--sans-phidget", action="store_true", help="sans la sonde 1124 (écart)")
    p.add_argument("--oui", action="store_true", help="aucune question (tests seulement)")
    p.add_argument("--sortie", type=Path, help="dossier de sortie (tests seulement)")
    args = p.parse_args()
    if args.simulation:
        args.essai = True
    return {"resistances": cmd_resistances, "controle": cmd_controle,
            "session": cmd_session}[args.commande](args)


if __name__ == "__main__":
    sys.exit(main())
