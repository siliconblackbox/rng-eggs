"""P0.1 — Analyse pré-enregistrée (protocole v1.1, §9).

Lit les fichiers bruts de experiments/P0.1_chaine_acquisition/data/raw/,
vérifie leurs empreintes SHA-256, applique les traitements fixés par le
protocole et évalue les critères C1 à C8. Les analyses exploratoires sont
calculées à part et n'interviennent pas dans le verdict.

Usage :
    python p01_analyse.py                    # session la plus récente de type « mesure »
    python p01_analyse.py --session 20261201-164337

Sorties :
    data/processed/P0.1_<session>_resultats.yaml
    data/processed/P0.1_<session>_raies.csv
    figures/P0.1_<session>_*.png
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from scipy import ndimage, signal, stats  # noqa: E402

DEPOT = Path(__file__).resolve().parents[2]
EXP = DEPOT / "experiments" / "P0.1_chaine_acquisition"
RAW, PROC, FIG = EXP / "data" / "raw", EXP / "data" / "processed", EXP / "figures"

# --- Paramètres fixés par le protocole (§3 et §9) ---------------------------------
BANDE = (1_000.0, 34_000.0)          # Hz
NPERSEG = 2 ** 16                     # Welch : segments de 65 536 échantillons
RECOUVREMENT = 0.5                    # 50 %
SEUIL_RAIE_DB = 20.0                  # raie = pic > 20 dB au-dessus de la médiane glissante
FENETRE_MEDIANE_HZ = 150.0            # largeur de la médiane glissante
BLOC_RMS_S, BLOC_MOY_S = 10.0, 60.0   # partie B
CRITERES = {
    "C1": "|moyenne| ≤ 100 µV (A, ±0,2 V)",
    "C2": "bruit 1–34 kHz ≤ 30 µV eff. (A, ±0,2 V)",
    "C3": "bruit 1–34 kHz ≤ 60 µV eff. (A, ±1 V)",
    "C4": "puissance des raies ≤ 10 % de la puissance de bande (A, ±0,2 V)",
    "C5": "CV du RMS par blocs de 10 s ≤ 5 % (B)",
    "C6": "max − min des moyennes par blocs de 60 s ≤ 20 µV (B)",
    "C7": "|6210 − SDM| ≤ 0,2 % de la lecture + 2 LSB (C, chaque point)",
    "C8": "résidus de la droite 6210 = f(SDM) ≤ 3 LSB (C, ±1 V et ±10 V)",
}


def natif(o):
    """Convertit récursivement les types numpy en types Python (pour YAML)."""
    if isinstance(o, dict):
        return {k: natif(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [natif(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    return o


def lsb(gamme: float) -> float:
    return 2 * gamme / 65536


def charger(meta_path: Path) -> tuple[np.ndarray, dict]:
    m = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
    fichier = meta_path.parent / m["mesure"]["fichier"]
    brut = fichier.read_bytes()
    if hashlib.sha256(brut).hexdigest() != m["mesure"]["sha256"]:
        raise SystemExit(f"SHA-256 incorrect : {fichier.name}")
    x = np.frombuffer(brut, dtype="<i2").astype(np.float64)
    v = np.polynomial.polynomial.polyval(x, m["acquisition"]["coefficients_echelle"])
    return v, m


def dsp(v: np.ndarray, fs: float):
    nper = min(NPERSEG, len(v))
    f, p = signal.welch(v, fs=fs, window="hann", nperseg=nper,
                        noverlap=int(nper * RECOUVREMENT), detrend="constant",
                        scaling="density")
    return f, p


def rms_bande(f, p, bande=BANDE) -> float:
    df = f[1] - f[0]
    m = (f >= bande[0]) & (f <= bande[1])
    return float(np.sqrt(np.sum(p[m]) * df))


def raies(f, p, bande=BANDE) -> tuple[list[dict], float, float]:
    """Raies = groupes de cases > 20 dB au-dessus de la médiane glissante, dans la bande."""
    df = f[1] - f[0]
    n_med = max(3, int(round(FENETRE_MEDIANE_HZ / df)) | 1)
    fond = ndimage.median_filter(p, size=n_med, mode="nearest")
    dans = (f >= bande[0]) & (f <= bande[1])
    dessus = dans & (p > fond * 10 ** (SEUIL_RAIE_DB / 10))
    liste = []
    etiq, n = ndimage.label(dessus)
    for k in range(1, n + 1):
        idx = np.where(etiq == k)[0]
        # élargir d'une case de chaque côté (fenêtre de Hann : la raie déborde)
        idx = np.arange(max(idx[0] - 1, 0), min(idx[-1] + 2, len(p)))
        puissance = float(np.sum(np.clip(p[idx] - fond[idx], 0, None)) * df)
        i_max = idx[np.argmax(p[idx])]
        liste.append({"frequence_Hz": round(float(f[i_max]), 1),
                      "amplitude_uV_eff": round(np.sqrt(puissance) * 1e6, 3),
                      "depassement_dB": round(float(10 * np.log10(p[i_max] / fond[i_max])), 1)})
    p_bande = float(np.sum(p[dans]) * df)
    p_raies = sum((r["amplitude_uV_eff"] * 1e-6) ** 2 for r in liste)
    return liste, p_raies, p_bande


def verdict(ok: bool) -> str:
    return "respecté" if ok else "NON respecté"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--session", help="horodatage de la session (AAAAMMJJ-HHMMSS)")
    args = ap.parse_args()

    journaux = sorted(RAW.glob("*_P0.1_session.yaml"))
    journaux = [j for j in journaux if yaml.safe_load(j.read_text(encoding="utf-8"))["type"] == "mesure"]
    if args.session:
        journaux = [j for j in journaux if j.name.startswith(args.session)]
    if not journaux:
        raise SystemExit("Aucune session de type « mesure » trouvée.")
    j = journaux[-1]
    session = yaml.safe_load(j.read_text(encoding="utf-8"))
    sid = j.name.split("_")[0]
    fichiers_session = {e["fichier"] for e in session["fichiers"]}
    metas = [RAW / (Path(n).stem + ".meta.yaml") for n in sorted(fichiers_session) if n.endswith(".bin")]
    PROC.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    print(f"Session {sid} — {len(metas)} fichiers de données (SHA-256 vérifiés au chargement)")

    res: dict = {"session": sid, "protocole_commit": session["protocole_commit"],
                 "logiciel_acquisition_commit": session["logiciel_commit"],
                 "logiciel_analyse_commit": subprocess.run(
                     ["git", "rev-parse", "HEAD"], cwd=DEPOT, capture_output=True, text=True).stdout.strip(),
                 "parametres": {"bande_Hz": list(BANDE), "welch_nperseg": NPERSEG,
                                "welch_recouvrement": RECOUVREMENT, "fenetre": "hann",
                                "seuil_raie_dB": SEUIL_RAIE_DB,
                                "fenetre_mediane_Hz": FENETRE_MEDIANE_HZ}}
    par_partie: dict[str, list] = {}
    for mp in metas:
        m = yaml.safe_load(mp.read_text(encoding="utf-8"))
        par_partie.setdefault(m["mesure"]["partie"], []).append(mp)

    # ---------------------------------------------------------------- A et témoins
    res["A"], res["temoins"], lignes_raies = {}, {}, []
    fig, ax = plt.subplots(figsize=(9, 5))
    for partie in ("temoin-debut", "A", "temoin-fin"):
        for mp in par_partie.get(partie, []):
            v, m = charger(mp)
            g, fs = m["acquisition"]["gamme_V"], m["acquisition"]["frequence_reelle_Hz"]
            f, p = dsp(v, fs)
            r = {"gamme_V": g, "moyenne_uV": round(v.mean() * 1e6, 3),
                 "ecart_type_uV": round(v.std() * 1e6, 3),
                 "rms_1_34kHz_uV": round(rms_bande(f, p) * 1e6, 3),
                 "lsb_uV": round(lsb(g) * 1e6, 3),
                 "temperature_carte_C": m["acquisition"].get("temperature_carte_C"),
                 "temperature_ambiante_C": m["environnement"].get("temperature_C")}
            if partie == "A":
                lst, p_r, p_b = raies(f, p)
                r["raies"] = lst
                r["fraction_puissance_raies"] = round(p_r / p_b, 5) if p_b > 0 else None
                for x in lst:
                    lignes_raies.append({"gamme_V": g, **x})
                res["A"][f"{g:g}V"] = r
                ax.loglog(f[1:], np.sqrt(p[1:]) * 1e9, lw=0.8, label=f"±{g:g} V")
            else:
                res["temoins"][partie] = r
    ax.axvspan(*BANDE, color="0.9", zorder=0, label="bande 1–34 kHz")
    ax.set_xlabel("Fréquence (Hz)")
    ax.set_ylabel("DSP (nV/√Hz)")
    ax.set_title(f"P0.1 partie A — entrée en court-circuit ({sid})")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / f"P0.1_{sid}_dsp_A.png", dpi=150)
    plt.close(fig)
    with open(PROC / f"P0.1_{sid}_raies.csv", "w", newline="", encoding="utf-8") as fcsv:
        w = csv.DictWriter(fcsv, fieldnames=["gamme_V", "frequence_Hz", "amplitude_uV_eff", "depassement_dB"])
        w.writeheader()
        w.writerows(lignes_raies)
    td, tf = res["temoins"].get("temoin-debut"), res["temoins"].get("temoin-fin")
    if td and tf:
        res["temoins"]["difference_fin_moins_debut"] = {
            "moyenne_uV": round(tf["moyenne_uV"] - td["moyenne_uV"], 3),
            "rms_1_34kHz_uV": round(tf["rms_1_34kHz_uV"] - td["rms_1_34kHz_uV"], 3)}

    # ---------------------------------------------------------------- B
    vB, mB = charger(par_partie["B"][0])
    fsB = mB["acquisition"]["frequence_reelle_Hz"]
    n10, n60 = int(BLOC_RMS_S * fsB), int(BLOC_MOY_S * fsB)
    rms10 = vB[: len(vB) // n10 * n10].reshape(-1, n10).std(axis=1)
    moy60 = vB[: len(vB) // n60 * n60].reshape(-1, n60).mean(axis=1)
    res["B"] = {"duree_s": len(vB) / fsB, "moyenne_uV": round(vB.mean() * 1e6, 3),
                "ecart_type_uV": round(vB.std() * 1e6, 3),
                "rms_blocs_10s_moyen_uV": round(rms10.mean() * 1e6, 3),
                "cv_rms_blocs_10s_pct": round(rms10.std() / rms10.mean() * 100, 3),
                "moyennes_blocs_60s_min_uV": round(moy60.min() * 1e6, 3),
                "moyennes_blocs_60s_max_uV": round(moy60.max() * 1e6, 3),
                "derive_max_moins_min_uV": round((moy60.max() - moy60.min()) * 1e6, 3)}
    amb = list(RAW.glob(f"{sid}_P0.1_ambiance.csv"))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    t10 = (np.arange(len(rms10)) + 0.5) * BLOC_RMS_S / 60
    t60 = (np.arange(len(moy60)) + 0.5) * BLOC_MOY_S / 60
    a1.plot(t10, rms10 * 1e6, ".", ms=3)
    a1.set_ylabel("RMS par bloc de 10 s (µV)")
    a1.grid(alpha=0.3)
    a2.plot(t60, moy60 * 1e6, "o-", ms=3, label="moyenne par bloc de 60 s")
    a2.set_ylabel("Moyenne (µV)")
    a2.set_xlabel("Temps depuis le début de la partie B (min)")
    a2.grid(alpha=0.3)
    if amb:
        import datetime as dt
        t0 = dt.datetime.fromisoformat(mB["mesure"]["debut"])
        tt, TT = [], []
        for ligne in csv.DictReader(open(amb[0], encoding="utf-8")):
            if ligne["temperature_C"]:
                t = (dt.datetime.fromisoformat(ligne["horodatage"]) - t0).total_seconds() / 60
                if 0 <= t <= res["B"]["duree_s"] / 60:
                    tt.append(t)
                    TT.append(float(ligne["temperature_C"]))
        if tt:
            a3 = a2.twinx()
            a3.plot(tt, TT, color="tab:red", lw=1, label="ambiance (1124)")
            a3.set_ylabel("Température ambiante (°C)", color="tab:red")
            res["B"]["temperature_ambiante_C"] = {"min": min(TT), "max": max(TT)}
    a1.set_title(f"P0.1 partie B — stabilité sur 1 h, ±0,2 V ({sid})")
    fig.tight_layout()
    fig.savefig(FIG / f"P0.1_{sid}_stabilite_B.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- C
    resume = list(RAW.glob(f"{sid}_P0.1_C_resume.csv"))[0]
    lignes = list(csv.DictReader(open(resume, encoding="utf-8")))
    points = []
    for ligne in lignes:
        v, m = charger(RAW / (Path(ligne["fichier"]).stem + ".meta.yaml"))
        g, sdm = float(ligne["gamme_6210_V"]), float(ligne["sdm_moy_V"])
        e = v.mean() - sdm
        seuil = 0.002 * abs(sdm) + 2 * lsb(g)
        points.append({"gamme_V": g, "point": int(ligne["point"]), "sens": ligne["sens"],
                       "sdm_V": sdm, "daq_V": float(v.mean()), "ecart_uV": round(e * 1e6, 2),
                       "ecart_pct": round(e / sdm * 100, 4), "seuil_C7_uV": round(seuil * 1e6, 2),
                       "C7": abs(e) <= seuil, "sdm_derive_uV": round(float(ligne["sdm_ecart_avant_apres_V"]) * 1e6, 2)})
    droites = {}
    for g in (1.0, 10.0):
        pts = [q for q in points if q["gamme_V"] == g]
        x, y = np.array([q["sdm_V"] for q in pts]), np.array([q["daq_V"] for q in pts])
        b, a = np.polyfit(x, y, 1)
        resid = y - (a + b * x)
        droites[f"{g:g}V"] = {"pente": round(float(b), 7), "erreur_gain_pct": round((b - 1) * 100, 4),
                              "ordonnee_uV": round(float(a) * 1e6, 2),
                              "residu_max_uV": round(float(np.abs(resid).max()) * 1e6, 2),
                              "residu_max_lsb": round(float(np.abs(resid).max() / lsb(g)), 3)}
    res["C"] = {"points": points, "droites": droites}
    fig, ax = plt.subplots(figsize=(9, 5))
    for g, mk in ((0.2, "o"), (1.0, "s"), (10.0, "^")):
        pts = [q for q in points if q["gamme_V"] == g]
        ax.plot([q["sdm_V"] for q in pts], [q["ecart_pct"] for q in pts], mk, label=f"±{g:g} V")
    ax.set_xscale("log")
    ax.set_xlabel("Tension (SDM3045X, V)")
    ax.set_ylabel("Écart 6210 − SDM (% de la lecture)")
    ax.set_title(f"P0.1 partie C — vérification croisée ({sid})")
    ax.axhline(0, color="0.5", lw=0.8)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / f"P0.1_{sid}_verification_C.png", dpi=150)
    plt.close(fig)

    # ---------------------------------------------------------------- critères
    A02, A1 = res["A"]["0.2V"], res["A"]["1V"]
    c = {
        "C1": (abs(A02["moyenne_uV"]) <= 100, f"{A02['moyenne_uV']:+.1f} µV"),
        "C2": (A02["rms_1_34kHz_uV"] <= 30, f"{A02['rms_1_34kHz_uV']:.2f} µV eff."),
        "C3": (A1["rms_1_34kHz_uV"] <= 60, f"{A1['rms_1_34kHz_uV']:.2f} µV eff."),
        "C4": (A02["fraction_puissance_raies"] <= 0.10,
               f"{A02['fraction_puissance_raies']*100:.2f} % ({len(A02['raies'])} raie(s))"),
        "C5": (res["B"]["cv_rms_blocs_10s_pct"] <= 5, f"{res['B']['cv_rms_blocs_10s_pct']:.2f} %"),
        "C6": (res["B"]["derive_max_moins_min_uV"] <= 20, f"{res['B']['derive_max_moins_min_uV']:.2f} µV"),
        "C7": (all(q["C7"] for q in points),
               f"{sum(q['C7'] for q in points)}/{len(points)} points ; écart max "
               f"{max(abs(q['ecart_pct']) for q in points):.3f} %"),
        "C8": (all(d["residu_max_lsb"] <= 3 for d in droites.values()),
               " ; ".join(f"±{k} : {d['residu_max_lsb']:.2f} LSB" for k, d in droites.items())),
    }
    res["criteres"] = {k: {"enonce": CRITERES[k], "valeur": val, "verdict": verdict(ok)}
                       for k, (ok, val) in c.items()}
    res["verdict_global"] = "conforme" if all(ok for ok, _ in c.values()) else "non conforme"

    # ---------------------------------------------------------------- exploratoire
    vA, _ = charger(par_partie["A"][0] if "0p2V" in par_partie["A"][0].name else
                    [p for p in par_partie["A"] if "0p2V" in p.name][0])
    r_ac = [float(np.corrcoef(vA[:-k], vA[k:])[0, 1]) for k in (1, 2, 3, 5, 10)]
    res["exploratoire"] = {
        "avertissement": "Analyses exploratoires : sans incidence sur le verdict.",
        "A_0p2V_asymetrie": round(float(stats.skew(vA)), 4),
        "A_0p2V_aplatissement_exces": round(float(stats.kurtosis(vA)), 4),
        "A_0p2V_autocorrelation_decalages_1_2_3_5_10": [round(x, 4) for x in r_ac],
        "A_rms_0_1kHz_uV": {k: round(rms_bande(*dsp(charger(mp)[0], 100_000), bande=(0.5, 1000)) * 1e6, 3)
                            for k, mp in ((p.name.split("_")[3], p) for p in par_partie["A"])},
    }
    # histogramme par code du convertisseur (une barre par code, à sa tension étalonnée)
    codes, nb = np.unique(vA, return_counts=True)
    pas_reel = float(np.median(np.diff(codes)))
    res["exploratoire"]["A_0p2V_pas_reel_apres_etalonnage_uV"] = round(pas_reel * 1e6, 3)
    res["exploratoire"]["A_0p2V_codes_absents_entre_min_et_max"] = int(round((codes[-1] - codes[0]) / pas_reel)) + 1 - len(codes)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(codes * 1e6, nb, width=pas_reel * 0.8e6)
    ax.set_xlabel("Tension (µV) — une barre par code du convertisseur")
    ax.set_ylabel("Nombre d'échantillons")
    ax.set_title(f"P0.1 A, ±0,2 V — histogramme (exploratoire) ({sid})")
    fig.tight_layout()
    fig.savefig(FIG / f"P0.1_{sid}_histogramme_A0p2V_exploratoire.png", dpi=150)
    plt.close(fig)

    sortie = PROC / f"P0.1_{sid}_resultats.yaml"
    res = natif(res)
    sortie.write_text(yaml.safe_dump(res, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print("\nCritères :")
    for k, v in res["criteres"].items():
        print(f"  {k}  {v['verdict']:<13} {v['valeur']:<40} ({v['enonce']})")
    print(f"\nVerdict : {res['verdict_global']}\nRésultats : {sortie.relative_to(DEPOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
