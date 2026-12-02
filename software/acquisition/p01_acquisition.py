"""P0.1 — Acquisition : plancher de bruit, stabilité et vérification croisée de la USB-6210.

Exécute les étapes 5 à 11 du protocole
experiments/P0.1_chaine_acquisition/protocole.md (v1.1, commit b928c32 ; v1.0 : e665c0b).
Les étapes 1 à 4 (réchauffement 30 min, auto-étalonnage, température,
câblage CC) se font à la main AVANT de lancer le script.

Usage (sur daq-win11, environnement conda « rng ») :
    python p01_acquisition.py                 # session complète (~1 h 15)
    python p01_acquisition.py --essai         # essai à blanc : durées réduites, fichiers dans essais/
    python p01_acquisition.py --simulation    # sans matériel (bruit simulé) : teste la chaîne logicielle
    python p01_acquisition.py --parties A,C   # sous-ensemble (à consigner comme écart au protocole)
    python p01_acquisition.py --sans-phidget  # sans la sonde d'ambiance 1124 (écart au protocole v1.1)

Ambiance (protocole v1.1) : la sonde Phidget 1124, lue par l'InterfaceKit 1018,
est journalisée toutes les 10 s pendant toute la session (fichier *_ambiance.csv)
et sa dernière valeur est inscrite dans chaque fiche .meta.yaml.

Format des données : échantillons bruts int16 (petit-boutiste), une voie,
fichier .bin + fichier .meta.yaml du même nom. Conversion en volts :
V = somme(c[i] * brut**i), avec les coefficients DAQmx des métadonnées.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
EXPERIENCE = "P0.1_chaine_acquisition"
DOSSIER_EXP = DEPOT / "experiments" / EXPERIENCE
PROTOCOLE_COMMIT = "b928c32"   # v1.1 (v1.0 : e665c0b)
VOIE = "ai0"

GAMMES = [0.2, 1.0, 10.0]                     # ±V, gammes de la 6210
POINTS_C = {                                   # protocole §8, étape 9 : montée puis descente
    0.2: [0.05, 0.10, 0.18, 0.10, 0.05],
    1.0: [0.25, 0.50, 0.90, 0.50, 0.25],
    10.0: [2.5, 5.0, 9.0, 5.0, 2.5],
}
DUREES = {                                     # (fréquence Hz, durée s)
    "normal": {"temoin": (100_000, 10), "A": (100_000, 60), "B": (10_000, 3600),
               "C": (10_000, 1), "stabilisation": 10, "lectures_sdm": 10},
    "essai":  {"temoin": (100_000, 1), "A": (100_000, 2), "B": (10_000, 20),
               "C": (10_000, 0.5), "stabilisation": 2, "lectures_sdm": 3},
}


# --------------------------------------------------------------------------- outils
def maintenant() -> datetime:
    return datetime.now().astimezone()


def horodatage(t: datetime) -> str:
    return t.strftime("%Y%m%d-%H%M%S")


def etiquette_gamme(g: float) -> str:
    return {0.2: "0p2V", 1.0: "1V", 10.0: "10V"}[g]


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=DEPOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def commit_logiciel() -> str:
    h = git("rev-parse", "HEAD") or "inconnu"
    return h + ("-dirty" if git("status", "--porcelain") else "")


def nombre_ou_rien(texte: str):
    try:
        return float(texte.replace(",", "."))
    except ValueError:
        return None


def demander(question: str, auto: bool, defaut: str = "") -> str:
    if auto:
        print(f"{question} [auto : {defaut!r}]")
        return defaut
    return input(f"{question} ").strip()


def pause(message: str, auto: bool) -> None:
    print("\n" + "=" * 70 + f"\n{message}\n" + "=" * 70)
    if not auto:
        input("Appuyer sur Entrée quand c'est fait… ")


# --------------------------------------------------------------------------- matériel réel
class DaqReel:
    def __init__(self, device: str):
        import nidaqmx
        from nidaqmx.constants import AcquisitionType, TerminalConfiguration
        from nidaqmx.stream_readers import AnalogUnscaledReader
        self.nidaqmx, self.AcquisitionType = nidaqmx, AcquisitionType
        self.Reader = AnalogUnscaledReader
        self.diff = getattr(TerminalConfiguration, "DIFF", None) or TerminalConfiguration.DIFFERENTIAL
        self.device = device
        self.dev = nidaqmx.system.Device(device)

    def identite(self) -> str:
        sn = getattr(self.dev, "serial_num", None)
        if sn is None:  # nidaqmx < 0.7
            sn = self.dev.dev_serial_num
        return f"{self.dev.product_type}, SN {sn:08X}"

    def temperature(self):
        try:
            return round(float(self.dev.cal_dev_temp), 2)
        except Exception:  # noqa: BLE001
            return None

    def acquerir(self, gamme: float, fs: float, duree: float, chemin: Path) -> dict:
        n_total = int(round(fs * duree))
        with self.nidaqmx.Task() as tache:
            voie = tache.ai_channels.add_ai_voltage_chan(
                f"{self.device}/{VOIE}", terminal_config=self.diff,
                min_val=-gamme, max_val=gamme)
            tache.timing.cfg_samp_clk_timing(
                fs, sample_mode=self.AcquisitionType.CONTINUOUS,
                samps_per_chan=int(fs * 10))
            lecteur = self.Reader(tache.in_stream)
            info = {
                "coefficients_echelle": [float(c) for c in voie.ai_dev_scaling_coeff],
                "frequence_reelle_Hz": float(tache.timing.samp_clk_rate),
                "gamme_reelle_V": [float(voie.ai_rng_low), float(voie.ai_rng_high)],
            }
            bloc = max(1, int(fs))
            tache.start()
            with open(chemin, "wb") as f:
                restant = n_total
                while restant > 0:
                    n = min(bloc, restant)
                    tampon = np.zeros((1, n), dtype=np.int16)
                    lecteur.read_int16(tampon, number_of_samples_per_channel=n,
                                       timeout=max(10.0, 2 * n / fs))
                    f.write(tampon.astype("<i2").tobytes())
                    restant -= n
            tache.stop()
        info["nombre_echantillons"] = n_total
        return info


class Scpi:
    def __init__(self, cfg: dict):
        from instruments import gestionnaire, ouvrir
        self.inst = ouvrir(cfg, gestionnaire(), timeout_ms=10000)

    def ecrire(self, cmd: str, delai: float = 0.15) -> None:
        self.inst.write(cmd)
        time.sleep(delai)

    def demander(self, cmd: str) -> str:
        return self.inst.query(cmd).strip()


class SpdReel(Scpi):
    def configurer(self) -> None:
        self.ecrire("OUTPut CH1,OFF")
        self.ecrire("CH1:CURRent 0.010")

    def regler(self, v: float) -> None:
        self.ecrire(f"CH1:VOLTage {v:.3f}")

    def sortie(self, active: bool) -> None:
        self.ecrire(f"OUTPut CH1,{'ON' if active else 'OFF'}", delai=0.5)


class SdmReel(Scpi):
    def configurer(self, gamme: float) -> list[str]:
        self.ecrire(f"CONFigure:VOLTage:DC {gamme}")
        notes = []
        try:
            self.ecrire("VOLTage:DC:IMPedance 10G")
        except Exception as e:  # noqa: BLE001
            notes.append(f"impédance 10G : {e}")
        err = self.demander("SYSTem:ERRor?")
        if not err.startswith(("0", "+0")):
            notes.append(f"SYST:ERR? → {err}")
        return notes

    def lire(self, n: int) -> list[float]:
        return [float(self.demander("READ?")) for _ in range(n)]


# --------------------------------------------------------------------------- simulation
class Simulation:
    """Remplace la 6210, le SPD et le SDM : bruit gaussien, aucune attente réelle."""

    def __init__(self):
        self.v = 0.0
        self.active = False
        self.cablage = "CC"
        self.rng = np.random.default_rng(20261125)

    # 6210
    def identite(self) -> str:
        return "SIMULATION (NI USB-6210 fictive)"

    def temperature(self):
        return 25.0

    def acquerir(self, gamme, fs, duree, chemin):
        n = int(round(fs * duree))
        lsb = 2 * gamme / 65536
        vrai = self.v if (self.cablage == "SPD" and self.active) else 0.0
        v = vrai * 1.0009 + 20e-6 + self.rng.normal(0, 9e-6 + lsb / 3, n)
        brut = np.clip(np.round(v / lsb), -32768, 32767).astype("<i2")
        brut.tofile(chemin)
        return {"coefficients_echelle": [0.0, lsb, 0.0, 0.0], "frequence_reelle_Hz": float(fs),
                "gamme_reelle_V": [-gamme, gamme], "nombre_echantillons": n}

    # SPD
    def configurer(self, *_):
        return []

    def regler(self, v):
        self.v = v

    def sortie(self, active):
        self.active = active

    # SDM
    def lire(self, n):
        vrai = self.v if self.active else 0.0
        return [round(vrai + self.rng.normal(0, 20e-6), 5) for _ in range(n)]

    def demander(self, _cmd):
        return "SIMULATION"


# --------------------------------------------------------------------------- ambiance (v1.1)
class Ambiance:
    """Journalise la température ambiante toutes les `periode` secondes dans un fil séparé."""

    def __init__(self, lire, chemin: Path, periode: float = 10.0, source: str = ""):
        self.lire, self.chemin, self.periode, self.source = lire, chemin, periode, source
        self.derniere: float | None = None
        self.n = 0
        self._arret = threading.Event()
        self._fil = threading.Thread(target=self._boucle, daemon=True)

    def demarrer(self) -> None:
        with open(self.chemin, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["horodatage", "temperature_C", "rapport_tension", "source"])
        self._mesurer()
        self._fil.start()

    def _mesurer(self) -> None:
        try:
            t, ratio = self.lire()
        except Exception as e:  # noqa: BLE001
            t, ratio = None, None
            print(f"     (ambiance : lecture impossible : {e})")
        self.derniere = t
        with open(self.chemin, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([maintenant().isoformat(timespec="seconds"),
                                    "" if t is None else f"{t:.3f}",
                                    "" if ratio is None else f"{ratio:.6f}",
                                    self.source])
        self.n += 1

    def _boucle(self) -> None:
        while not self._arret.wait(self.periode):
            self._mesurer()

    def arreter(self) -> None:
        self._arret.set()
        if self._fil.is_alive():
            self._fil.join(timeout=5)
        self._mesurer()


def lecteur_phidget(cfg: dict):
    """Ouvre la voie de la sonde 1124 sur l'InterfaceKit 1018 ; renvoie une fonction de lecture."""
    from Phidget22.Devices.VoltageRatioInput import VoltageRatioInput
    from Phidget22.VoltageRatioSensorType import VoltageRatioSensorType
    ch = VoltageRatioInput()
    if cfg.get("numero_serie"):
        ch.setDeviceSerialNumber(int(cfg["numero_serie"]))
    ch.setChannel(int(cfg["capteurs"]["ambiance_1124"]["canal"]))
    ch.openWaitForAttachment(5000)
    ch.setSensorType(VoltageRatioSensorType.SENSOR_TYPE_1124)
    time.sleep(0.5)  # première valeur disponible
    identite = f"Phidget {ch.getDeviceName()} SN {ch.getDeviceSerialNumber()}, voie {ch.getChannel()}, sonde 1124"
    return (lambda: (float(ch.getSensorValue()), float(ch.getVoltageRatio()))), identite


# --------------------------------------------------------------------------- métadonnées
class Session:
    def __init__(self, args, dossier: Path, daq, idn: dict):
        self.args, self.dossier, self.daq, self.idn = args, dossier, daq, idn
        self.type = "essai_preliminaire" if (args.essai or args.simulation) else "mesure"
        self.fichiers: list[dict] = []
        self.ambiance: Ambiance | None = None
        self.protocole_commit = git("rev-parse", PROTOCOLE_COMMIT) or PROTOCOLE_COMMIT
        self.logiciel_commit = commit_logiciel()

    def meta(self, fichier: Path, partie: str, gamme: float, fs: float, duree: float,
             debut: datetime, fin: datetime, info: dict, extra: dict | None = None) -> None:
        m = {
            "schema_version": 1,
            "mesure": {
                "fichier": fichier.name, "sha256": sha256(fichier),
                "experience": EXPERIENCE, "partie": partie,
                "protocole_commit": self.protocole_commit,
                "logiciel_commit": self.logiciel_commit,
                "logiciel": "software/acquisition/p01_acquisition.py",
                "type": self.type, "operateur": "Steve Beaulieu",
                "debut": debut.isoformat(timespec="seconds"),
                "fin": fin.isoformat(timespec="seconds"),
            },
            "montage": {"unite": "aucune (chaîne d'acquisition seule)",
                        "configuration": "SPD" if partie.startswith("C") else "CC",
                        "point_de_mesure": f"Dev1/{VOIE} différentiel, bornes 15/16, 16 reliée à 28"},
            "acquisition": {
                "instrument": "NI USB-6210", "idn": self.idn.get("daq", ""),
                "canaux": [VOIE], "configuration_entree": "DIFF",
                "gamme_V": gamme, "frequence_echantillonnage_Hz": fs, "duree_s": duree,
                "format": "int16 brut petit-boutiste, V = somme(c[i]*brut**i)",
                "temperature_carte_C": self.daq.temperature(), **info,
            },
            "environnement": {
                "temperature_C": (None if not self.ambiance or self.ambiance.derniere is None
                                  else round(self.ambiance.derniere, 3)),
                "source_temperature": (self.ambiance.source if self.ambiance
                                       else "manuelle (début de session)"),
                "temperature_C_manuelle_debut_session": self.args.temp_debut,
                "remarques": self.args.remarques},
        }
        if extra:
            m.update(extra)
        chemin_meta = fichier.with_suffix(".meta.yaml")
        with open(chemin_meta, "w", encoding="utf-8") as f:
            yaml.safe_dump(m, f, allow_unicode=True, sort_keys=False)
        self.fichiers.append({"fichier": fichier.name, "partie": partie, "gamme_V": gamme,
                              "sha256": m["mesure"]["sha256"]})

    def acquerir(self, partie: str, gamme: float, fs: float, duree: float, essai: int = 1,
                 extra: dict | None = None) -> Path:
        debut = maintenant()
        nom = f"{horodatage(debut)}_P0.1_{partie}_{etiquette_gamme(gamme)}_{essai:02d}.bin"
        fichier = self.dossier / nom
        print(f"  → {nom}  ({duree:g} s à {fs/1000:g} kS/s, ±{gamme:g} V)", flush=True)
        info = self.daq.acquerir(gamme, fs, duree, fichier)
        self.meta(fichier, partie, gamme, fs, duree, debut, maintenant(), info, extra)
        controle_rapide(fichier, info)
        return fichier


def controle_rapide(fichier: Path, info: dict) -> None:
    """Moyenne et écart-type pour vérifier sur le moment. Ce n'est PAS l'analyse du protocole."""
    brut = np.fromfile(fichier, dtype="<i2").astype(np.float64)
    v = np.polynomial.polynomial.polyval(brut, info["coefficients_echelle"])
    print(f"     contrôle rapide : moyenne {v.mean()*1e6:+.1f} µV, écart-type {v.std()*1e6:.1f} µV")


# --------------------------------------------------------------------------- déroulement
def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--essai", action="store_true", help="durées réduites, fichiers dans essais/")
    p.add_argument("--simulation", action="store_true", help="sans matériel (implique --essai)")
    p.add_argument("--parties", default="A,B,C", help="sous-ensemble de A,B,C (défaut : tout)")
    p.add_argument("--sans-phidget", action="store_true",
                   help="ne pas lire la sonde d'ambiance 1124 (écart au protocole v1.1)")
    p.add_argument("--oui", action="store_true", help="aucune question (tests seulement)")
    p.add_argument("--sortie", type=Path, help="dossier de sortie (tests seulement)")
    args = p.parse_args()
    if args.simulation:
        args.essai = True
    parties = {x.strip().upper() for x in args.parties.split(",") if x.strip()}
    D = DUREES["essai" if args.essai else "normal"]
    auto = args.oui
    attendre = (lambda s: None) if args.simulation else time.sleep

    print(f"P0.1 — protocole gelé au commit {PROTOCOLE_COMMIT}. Parties : {', '.join(sorted(parties))}")
    if not args.essai:
        pause("Vérifier : réchauffement de 30 min fait, auto-étalonnage fait (ou noté),\n"
              "configuration CC câblée (15–16–28 reliées), photo prise.", auto)
    args.temp_debut = nombre_ou_rien(demander("Température ambiante au début (°C, vide si inconnue) :", auto))
    args.remarques = demander("Remarques (appareils en marche, chauffage, etc.) :", auto)

    debut_session = maintenant()
    if args.sortie:
        dossier = args.sortie
    elif args.essai:
        dossier = DOSSIER_EXP / "essais" / horodatage(debut_session)
    else:
        dossier = DOSSIER_EXP / "data" / "raw"
    dossier.mkdir(parents=True, exist_ok=True)

    if args.simulation:
        sim = Simulation()
        daq = spd = sdm = sim
        idn = {"daq": sim.identite(), "spd": "SIMULATION", "sdm": "SIMULATION"}
        lire_amb = None if args.sans_phidget else (
            lambda: (21.0 + 0.01 * sim.rng.normal(), 0.37 + 1e-4 * sim.rng.normal()))
        if lire_amb:
            idn["ambiance"] = "SIMULATION (sonde 1124 fictive)"
    else:
        from instruments import charger_config
        cfg = charger_config()
        daq = DaqReel(cfg["daq"]["usb6210"]["device"])
        spd, sdm = SpdReel(cfg["instruments"]["alimentation"]), SdmReel(cfg["instruments"]["multimetre"])
        idn = {"daq": daq.identite(), "spd": spd.demander("*IDN?"), "sdm": sdm.demander("*IDN?")}
        lire_amb = None
        if not args.sans_phidget:
            lire_amb, idn["ambiance"] = lecteur_phidget(cfg["phidget"])
    for k, v in idn.items():
        print(f"  {k} : {v}")
    s = Session(args, dossier, daq, idn)
    if lire_amb:
        s.ambiance = Ambiance(lire_amb, dossier / f"{horodatage(debut_session)}_P0.1_ambiance.csv",
                              periode=0.2 if args.simulation else 10.0, source=idn["ambiance"])
        s.ambiance.demarrer()
        print(f"  ambiance : {s.ambiance.derniere} °C (journal toutes les 10 s)")

    def set_cablage(c):
        if args.simulation:
            sim.cablage = c

    lignes_c: list[dict] = []
    try:
        print("\n[5] Témoin de début")
        s.acquerir("temoin-debut", 0.2, *D["temoin"])

        if "A" in parties:
            print("\n[6] Partie A — plancher de bruit")
            for g in GAMMES:
                s.acquerir("A", g, *D["A"])

        if "B" in parties:
            print(f"\n[7] Partie B — stabilité ({D['B'][1]} s). Ne pas toucher au banc.")
            s.acquerir("B", 0.2, *D["B"])

        if "C" in parties:
            pause("[8] Câbler la configuration SPD :\n"
                  "  SPD CH1 + → borne 15 et SDM HI ; SPD CH1 − → borne 16, SDM LO, fil vers 28.\n"
                  "  Retirer le court-circuit 15–16. Photo.", auto)
            set_cablage("SPD")
            spd.configurer()
            print("\n[9] Partie C — vérification croisée")
            fs_c, duree_c = D["C"]
            for g in GAMMES:
                for i, v in enumerate(POINTS_C[g], start=1):
                    sens = "montee" if i <= (len(POINTS_C[g]) + 1) // 2 else "descente"
                    g_sdm = 0.6 if v < 0.55 else (6.0 if v < 5.5 else 60.0)
                    notes = sdm.configurer(g_sdm)
                    spd.regler(v)
                    spd.sortie(True)
                    attendre(D["stabilisation"])
                    avant = sdm.lire(D["lectures_sdm"])
                    f = s.acquerir("C", g, fs_c, duree_c, essai=i,
                                   extra={"verification_croisee": {"consigne_V": v, "sens": sens,
                                                                   "gamme_sdm_V": g_sdm}})
                    apres = sdm.lire(D["lectures_sdm"])
                    ligne = {"fichier": f.name, "gamme_6210_V": g, "point": i, "consigne_V": v,
                             "sens": sens, "gamme_sdm_V": g_sdm,
                             "sdm_avant_moy_V": float(np.mean(avant)),
                             "sdm_apres_moy_V": float(np.mean(apres)),
                             "sdm_moy_V": float(np.mean(avant + apres)),
                             "sdm_ecart_avant_apres_V": float(np.mean(apres) - np.mean(avant)),
                             "sdm_lectures": " ".join(f"{x:.6g}" for x in avant + apres),
                             "notes_sdm": " ; ".join(notes)}
                    lignes_c.append(ligne)
                    print(f"     SDM : {ligne['sdm_moy_V']:.6f} V "
                          f"(avant/après : {ligne['sdm_ecart_avant_apres_V']*1e6:+.1f} µV)")
            spd.sortie(False)
            pause("[10] SPD CH1 éteint. Recâbler la configuration CC (15–16–28 reliées).", auto)
            set_cablage("CC")
        print("\n[10] Témoin de fin")
        s.acquerir("temoin-fin", 0.2, *D["temoin"])
    except KeyboardInterrupt:
        print("\nInterrompu par l'opérateur.")
    finally:
        if "C" in parties:
            try:
                spd.sortie(False)
            except Exception:  # noqa: BLE001
                print("ATTENTION : impossible de confirmer l'arrêt du SPD CH1. Le couper à la main.")

    if s.ambiance:
        s.ambiance.arreter()
        s.fichiers.append({"fichier": s.ambiance.chemin.name, "partie": "ambiance",
                           "sha256": sha256(s.ambiance.chemin)})
    temp_fin = nombre_ou_rien(demander("\n[11] Température ambiante à la fin (°C, vide si inconnue) :", auto))

    if lignes_c:
        resume = dossier / f"{horodatage(debut_session)}_P0.1_C_resume.csv"
        with open(resume, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(lignes_c[0]))
            w.writeheader()
            w.writerows(lignes_c)
        s.fichiers.append({"fichier": resume.name, "partie": "C-resume", "sha256": sha256(resume)})

    sommes = dossier / f"{horodatage(debut_session)}_P0.1_SHA256SUMS"
    with open(sommes, "w", encoding="utf-8", newline="\n") as f:
        for e in s.fichiers:
            f.write(f"{e['sha256']}  {e['fichier']}\n")
    journal = dossier / f"{horodatage(debut_session)}_P0.1_session.yaml"
    with open(journal, "w", encoding="utf-8") as f:
        yaml.safe_dump({
            "experience": EXPERIENCE, "type": s.type,
            "protocole_commit": s.protocole_commit, "logiciel_commit": s.logiciel_commit,
            "debut": debut_session.isoformat(timespec="seconds"),
            "fin": maintenant().isoformat(timespec="seconds"),
            "parties_executees": sorted(parties),
            "ecart_protocole": "; ".join(
                e for e in [None if parties == {"A", "B", "C"} else "parties partielles",
                            "sans sonde d'ambiance 1124" if args.sans_phidget else None] if e) or None,
            "instruments": idn,
            "temperature_C": {"debut": args.temp_debut, "fin": temp_fin},
            "remarques": args.remarques, "fichiers": s.fichiers,
        }, f, allow_unicode=True, sort_keys=False)
    print(f"\nTerminé. {len(s.fichiers)} fichiers dans {dossier}\nJournal : {journal.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
