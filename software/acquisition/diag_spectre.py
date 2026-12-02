"""Diagnostic rapide du spectre de la USB-6210 (exploratoire, hors protocole).

Acquiert quelques secondes sur Dev1/ai0 (différentiel, entrée en court-circuit
15–16–28), puis affiche l'amplitude des raies basses fréquences (28,9 Hz et
ses harmoniques, 60 Hz) et les pics entre 20 et 45 kHz. Sert à chercher
l'origine d'une raie en changeant une seule chose à la fois.

Usage (sur daq-win11, env rng) :
    python diag_spectre.py "TP-Link branchés"
    python diag_spectre.py "TP-Link débranchés"

Résultats ajoutés à experiments/P0.1_chaine_acquisition/essais/diag_spectre.csv
(non versionné).
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy import signal

GAMME, FS, DUREE = 0.2, 100_000, 10
RAIES = [28.9, 57.8, 60.0, 86.7, 120.0, 180.0]
SORTIE = Path(__file__).resolve().parents[2] / "experiments" / "P0.1_chaine_acquisition" / "essais"


def acquerir() -> np.ndarray:
    import nidaqmx
    from nidaqmx.constants import AcquisitionType, TerminalConfiguration
    from instruments import charger_config
    dev = charger_config()["daq"]["usb6210"]["device"]
    diff = getattr(TerminalConfiguration, "DIFF", None) or TerminalConfiguration.DIFFERENTIAL
    n = FS * DUREE
    with nidaqmx.Task() as t:
        t.ai_channels.add_ai_voltage_chan(f"{dev}/ai0", terminal_config=diff,
                                          min_val=-GAMME, max_val=GAMME)
        t.timing.cfg_samp_clk_timing(FS, sample_mode=AcquisitionType.FINITE, samps_per_chan=n)
        return np.asarray(t.read(number_of_samples_per_channel=n, timeout=DUREE + 10))


def amplitude(f, p, f0, demi_largeur=1.0) -> float:
    m = (f > f0 - demi_largeur) & (f < f0 + demi_largeur)
    fond = np.median(p[(f > f0 - 10) & (f < f0 + 10)])
    return float(np.sqrt(max(np.sum(p[m] - fond), 0) * (f[1] - f[0])))


def main() -> int:
    etiquette = " ".join(sys.argv[1:]) or "sans étiquette"
    print(f"Acquisition de {DUREE} s ({etiquette})…")
    v = acquerir()
    f, p = signal.welch(v, fs=FS, window="hann", nperseg=2 ** 16, noverlap=2 ** 15)
    ligne = {"horodatage": datetime.now().astimezone().isoformat(timespec="seconds"),
             "etiquette": etiquette, "moyenne_uV": round(v.mean() * 1e6, 2),
             "ecart_type_uV": round(v.std() * 1e6, 2)}
    print(f"  moyenne {ligne['moyenne_uV']:+.2f} µV, écart-type {ligne['ecart_type_uV']:.2f} µV")
    for f0 in RAIES:
        a = amplitude(f, p, f0)
        ligne[f"raie_{f0:g}Hz_uV"] = round(a * 1e6, 3)
        print(f"  raie {f0:>6.1f} Hz : {a * 1e6:6.3f} µV eff.")
    hf = (f > 20_000) & (f < 45_000)
    fond = np.median(p[hf])
    pics = sorted(((p[i] / fond, f[i]) for i in np.where(hf)[0]), reverse=True)
    retenus = []
    for rapport, fr in pics:
        if all(abs(fr - g) > 200 for _, g in retenus):
            retenus.append((rapport, fr))
        if len(retenus) == 3:
            break
    for k, (rapport, fr) in enumerate(retenus, 1):
        ligne[f"pic_hf_{k}"] = f"{fr:.0f} Hz / {10 * np.log10(rapport):.1f} dB"
        print(f"  pic HF {k} : {fr:8.0f} Hz, {10 * np.log10(rapport):5.1f} dB au-dessus du fond")
    SORTIE.mkdir(parents=True, exist_ok=True)
    chemin = SORTIE / "diag_spectre.csv"
    nouveau = not chemin.exists()
    with open(chemin, "a", newline="", encoding="utf-8") as fcsv:
        w = csv.DictWriter(fcsv, fieldnames=list(ligne))
        if nouveau:
            w.writeheader()
        w.writerow(ligne)
    print(f"Ajouté à {chemin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
