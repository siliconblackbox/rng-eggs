#!/usr/bin/env python3
"""Vue d'ensemble de la version 1 (deux œufs) en SVG autonome, même contenu que le Whiteboard."""
import sys

W, H = 1600, 960
FONT = "font-family='DejaVu Sans, Arial, sans-serif'"
COL = {  # remplissage, contour, texte
    "source": ("#FBE3D3", "#C2703D", "#5A2E12"),
    "analog": ("#DCEBFA", "#3F7CC0", "#123A66"),
    "digital": ("#E9E4FA", "#6B5BC2", "#2E2466"),
    "infra": ("#FFFFFF", "#6B6B6B", "#222222"),
}
out = []
a = out.append
a(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>")
a("<defs><marker id='fl' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' orient='auto'>"
  "<path d='M0 0L10 5L0 10z' fill='#444'/></marker></defs>")
a(f"<rect width='{W}' height='{H}' fill='#FAFAF7'/>")

def text(x, y, s, size=16, weight=400, fill="#222", anchor="start"):
    a(f"<text x='{x}' y='{y}' {FONT} font-size='{size}' font-weight='{weight}' fill='{fill}' text-anchor='{anchor}'>{s}</text>")

def box(x, y, w, h, kind, lines):
    f, s, t = COL[kind]
    a(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='10' fill='{f}' stroke='{s}' stroke-width='1.5'/>")
    n = len(lines)
    y0 = y + h / 2 - (n - 1) * 11
    for i, ln in enumerate(lines):
        text(x + w / 2, y0 + i * 22 + 5, ln, size=16 if i == 0 else 14, weight=700 if i == 0 else 400,
             fill=t, anchor="middle")
    return (x, y, w, h)

def arrow(x1, y1, x2, y2):
    a(f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='#444' stroke-width='1.6' marker-end='url(#fl)'/>")

def path(d):
    a(f"<path d='{d}' fill='none' stroke='#444' stroke-width='1.6' marker-end='url(#fl)'/>")

text(60, 70, "Œufs RNG — version 1", size=40, weight=700, fill="#0B0B0C")
text(60, 108, "Deux œufs presque identiques, chacun sur son breadboard ; seule la source change. "
     "Chaque œuf produit 200 bits/s horodatés par le NTP local", size=17, fill="#444")
text(60, 132, "(Pi 3B + GPS-PPS) et les garde sur sa microSD ; la collecte récupère les fichiers à heure fixe "
     "et lance l'analyse.", size=17, fill="#444")

chain = [("analog", ["Ampli 2 étages", "NE5532", "gain 100 à 2 300"]),
         ("analog", ["Comparateur", "LM393", "seuil VREF 6 V"]),
         ("digital", ["Isolation", "4N25 + 74HC14", "GND → GND_D"]),
         ("digital", ["W5500-EVB-Pico2", "200 bits/s, microSD", "LM35 (température)"])]
eggs = [("Œuf A — transistor 2N3904 · breadboard 1 · 12 V : SPD CH1 · 5 V : USB", 190,
         ["Source 2N3904", "jonction B-E", "R_bias 100 kΩ"]),
        ("Œuf B — diode Zener · breadboard 2 · 12 V : SPD CH2 · 5 V : USB", 450,
         ["Source Zener", "tension choisie", "au banc"])]
BW, BH, GAP, X0 = 200, 96, 64, 84
picos = []
for title, y, src in eggs:
    a(f"<rect x='60' y='{y}' width='1330' height='200' rx='16' fill='none' stroke='#9A9A9A' "
      f"stroke-width='1.5' stroke-dasharray='8 6'/>")
    text(80, y + 34, title, size=18, weight=700, fill="#333")
    by = y + 72
    boxes = [box(X0, by, BW, BH, "source", src)]
    for i, (k, l) in enumerate(chain):
        boxes.append(box(X0 + (i + 1) * (BW + GAP), by, BW, BH, k, l))
    for b1, b2 in zip(boxes, boxes[1:]):
        arrow(b1[0] + b1[2] + 4, by + BH / 2, b2[0] - 6, by + BH / 2)
    picos.append(boxes[-1])

sx, sw = 1420, 160
pi = box(sx, 170, sw, 96, "infra", ["Pi 3B + GPS", "serveur NTP", "stratum 1 (PPS)"])
sw_ = box(sx, 420, sw, 96, "infra", ["Commutateur", "VLAN des œufs", "IP réservées"])
col = box(sx, 670, sw, 96, "infra", ["Collecte", "et analyse", "daq-win11 / pve"])
arrow(sx + sw / 2, 266 + 4, sx + sw / 2, 420 - 6)
arrow(sx + sw / 2, 516 + 4, sx + sw / 2, 670 - 6)
for p in picos:
    px, py, pw, ph = p
    ymid = py + ph / 2
    path(f"M{px + pw + 4} {ymid} L1400 {ymid} L1400 468 L{sx - 6} 468")

ly = 712
text(60, ly, "Légende", size=15, weight=700, fill="#333")
for i, (k, lab) in enumerate([("source", "Source : seule différence"), ("analog", "Analogique (GND)"),
                              ("digital", "Numérique (GND_D)"), ("infra", "Infrastructure commune")]):
    f, s, t = COL[k]
    x = 60 + i * 300
    a(f"<rect x='{x}' y='{ly + 16}' width='26' height='26' rx='5' fill='{f}' stroke='{s}' stroke-width='1.5'/>")
    text(x + 38, ly + 35, lab, size=15, fill="#333")

text(60, 820, "Indépendance des œufs : deux breadboards, aucun rail commun ; 12 V séparé par œuf (sorties CH1 et CH2 "
     "du SPD, isolées entre elles) ;", size=16, fill="#333")
text(60, 846, "un adaptateur USB par Pico ; GND et GND_D jamais reliés. Seule l'heure (NTP) est commune, comme au GCP.",
     size=16, fill="#333")
text(60, 900, "siliconblackbox · rng-eggs · version 1 · 5 décembre 2026", size=14, fill="#22C55E", weight=700)
a("</svg>")
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
