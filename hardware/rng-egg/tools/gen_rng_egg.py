#!/usr/bin/env python3
"""Génère le schéma KiCad d'un œuf RNG (version 1, breadboard).

Les liaisons se font par étiquettes de net au bout d'un court fil sur chaque broche :
les connexions sont exactes, la mise en forme (vrais fils) reste à faire dans KiCad.
Usage : python3 gen_rng_egg.py <dossier_de_sortie>
"""
import copy, os, sys, uuid

from kiutils.schematic import Schematic
from kiutils.symbol import SymbolLib
from kiutils.items.common import (Position, Property, Effects, Font, Justify, Stroke,
                                  Fill, TitleBlock, PageSettings)
from kiutils.items.schitems import (SchematicSymbol, SymbolProjectInstance, SymbolProjectPath,
                                    Connection, LocalLabel, NoConnect, Text, Rectangle)

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
PROJECT = "rng-egg"
KLIB = "/usr/share/kicad/symbols"
STUB = 2.54
U = lambda: str(uuid.uuid4())

# ---------------------------------------------------------------- symbole maison
PICO_LIB = """(kicad_symbol_lib (version 20220914) (generator rng_eggs)
  (symbol "W5500-EVB-Pico2" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 16.51 0) (effects (font (size 1.27 1.27))))
    (property "Value" "W5500-EVB-Pico2" (at 0 -16.51 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "https://docs.wiznet.io/Product/iEthernet/W5500/w5500-evb-pico2" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "ki_description" "RP2350 + W5500 (Ethernet sur SPI0, GP16-GP21). Brochage du Raspberry Pi Pico ; seules les broches utilisées sont dessinées." (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "W5500-EVB-Pico2_0_1"
      (rectangle (start -15.24 13.97) (end 15.24 -13.97) (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol "W5500-EVB-Pico2_1_1"
      (pin power_out line (at -17.78 11.43 0) (length 2.54) (name "VBUS" (effects (font (size 1.27 1.27)))) (number "40" (effects (font (size 1.27 1.27)))))
      (pin power_out line (at -17.78 3.81 0) (length 2.54) (name "3V3_OUT" (effects (font (size 1.27 1.27)))) (number "36" (effects (font (size 1.27 1.27)))))
      (pin power_in line (at -17.78 -3.81 0) (length 2.54) (name "GND" (effects (font (size 1.27 1.27)))) (number "3" (effects (font (size 1.27 1.27)))))
      (pin passive line (at -17.78 -11.43 0) (length 2.54) (name "GND" (effects (font (size 1.27 1.27)))) (number "38" (effects (font (size 1.27 1.27)))))
      (pin input line (at 17.78 11.43 180) (length 2.54) (name "GP2" (effects (font (size 1.27 1.27)))) (number "4" (effects (font (size 1.27 1.27)))))
      (pin output line (at 17.78 6.35 180) (length 2.54) (name "GP10_SCK1" (effects (font (size 1.27 1.27)))) (number "14" (effects (font (size 1.27 1.27)))))
      (pin output line (at 17.78 3.81 180) (length 2.54) (name "GP11_TX1" (effects (font (size 1.27 1.27)))) (number "15" (effects (font (size 1.27 1.27)))))
      (pin input line (at 17.78 1.27 180) (length 2.54) (name "GP12_RX1" (effects (font (size 1.27 1.27)))) (number "16" (effects (font (size 1.27 1.27)))))
      (pin output line (at 17.78 -1.27 180) (length 2.54) (name "GP13_CS1" (effects (font (size 1.27 1.27)))) (number "17" (effects (font (size 1.27 1.27)))))
      (pin input line (at 17.78 -6.35 180) (length 2.54) (name "GP26_ADC0" (effects (font (size 1.27 1.27)))) (number "31" (effects (font (size 1.27 1.27)))))
    )
  )
)
"""
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "rng_eggs.kicad_sym"), "w") as f:
    f.write(PICO_LIB)
with open(os.path.join(OUT, "sym-lib-table"), "w") as f:
    f.write('(sym_lib_table\n  (lib (name "rng_eggs")(type "KiCad")(uri "${KIPRJMOD}/rng_eggs.kicad_sym")(options "")(descr "Symboles du projet rng-eggs"))\n)\n')

# ---------------------------------------------------------------- bibliothèques
_libs = {}
def libsym(libid):
    lib, name = libid.split(":")
    path = os.path.join(OUT, "rng_eggs.kicad_sym") if lib == "rng_eggs" else f"{KLIB}/{lib}.kicad_sym"
    if lib not in _libs:
        _libs[lib] = SymbolLib.from_file(path)
    syms = {s.entryName: s for s in _libs[lib].symbols}
    s = syms[name]
    if s.extends:  # aplatir un symbole dérivé (NE5532 -> LM2904, LM393 -> LM2903)
        parent = copy.deepcopy(syms[s.extends])
        parent.entryName = name
        parent.properties = copy.deepcopy(s.properties)
        for u in parent.units:
            u.entryName = name
        s = parent
    else:
        s = copy.deepcopy(s)
    s.extends = None
    s.libraryNickname = lib
    for u in s.units:
        u.libraryNickname = None
    return s

def pins_of(sym, unit):
    out = {}
    for u in sym.units:
        if u.unitId in (0, unit):
            for p in u.pins:
                out[p.number] = p
    return out

# ---------------------------------------------------------------- composants
POWER = {"+12V": "power:+12V", "GND": "power:GND", "GNDD": "power:GNDD",
         "+3V3": "power:+3V3", "+5V": "power:+5V"}
# Rotation du symbole d'alimentation selon la direction du fil (corps du symbole vers l'extérieur)
ROT_UP = {"up": 0, "left": 90, "down": 180, "right": 270}      # +12V, +3V3, +5V
ROT_GND = {"down": 0, "right": 90, "up": 180, "left": 270}     # GND, GNDD

parts = []
def P(ref, lib, x, y, value, nets, unit=1, dnp=False, rot=0, txt=(3.81, -6.35)):
    parts.append(dict(ref=ref, lib=lib, x=x, y=y, value=value, nets=nets, unit=unit, dnp=dnp, rot=rot, txt=txt))

blocks = []   # (titre, x0, y0, x1, y1)
notes = []    # (texte, x, y)

# --- Bloc 1 : alimentation analogique et VREF -----------------------------------
blocks.append(("1. Alimentation analogique (+12 V propre à l'œuf) et VREF", 15, 25, 125, 95))
P("C10", "Device:C_Polarized", 27.94, 60.96, "47µ", {"1": "+12V", "2": "GND"})
P("C11", "Device:C", 40.64, 60.96, "100n", {"1": "+12V", "2": "GND"})
P("#FLG01", "power:PWR_FLAG", 53.34, 50.8, "PWR_FLAG", {"1": "+12V"})
P("#FLG02", "power:PWR_FLAG", 53.34, 76.2, "PWR_FLAG", {"1": "GND"})
P("R20", "Device:R", 73.66, 50.8, "10k", {"1": "+12V", "2": "VREF"})
P("R21", "Device:R", 73.66, 73.66, "10k", {"1": "VREF", "2": "GND"})
P("C20", "Device:C_Polarized", 93.98, 60.96, "47µ", {"1": "VREF", "2": "GND"})
P("C21", "Device:C", 109.22, 60.96, "100n", {"1": "VREF", "2": "GND"})
notes.append(("12 V : SPD3303X-E, CH1 (œuf A) ou CH2 (œuf B).\nAucun rail commun entre les deux œufs.", 20, 88))

# --- Bloc 2 : source -------------------------------------------------------------
blocks.append(("2. Source d'entropie", 135, 25, 215, 95))
P("R10", "Device:R", 147.32, 48.26, "100k (R_bias)", {"1": "+12V", "2": "SRC"})
P("Q1", "Transistor_BJT:2N3904", 160.02, 68.58, "2N3904 (B-E inverse)", {"1": "SRC", "2": "GND", "3": "NC"})
P("DZ1", "Device:D_Zener", 190.5, 50.8, "Zener (choisie au banc)", {"1": "SRC", "2": "GND"}, txt=(-8.89, -7.62))
P("JP1", "Jumper:Jumper_3_Open", 190.5, 73.66, "Source / témoin", {"1": "SRC", "2": "SRC_SEL", "3": "GND"}, txt=(-8.89, -6.35))
notes.append(("Œuf A : Q1 seul.  Œuf B : DZ1 seul.\nJP1 : 1-2 = source, 2-3 = témoin (entrée à la masse).", 140, 88))

# --- Bloc 3 : étage 1 ------------------------------------------------------------
blocks.append(("3. Étage 1 (inverseur, gain 47, 1 à 33 kHz)", 225, 25, 330, 95))
P("C1", "Device:C", 238.76, 60.96, "33n", {"1": "SRC_SEL", "2": "N1"})
P("R1", "Device:R", 256.54, 60.96, "4,7k", {"1": "N1", "2": "INV1"})
P("R2", "Device:R", 274.32, 48.26, "220k", {"1": "INV1", "2": "TP1"})
P("C2", "Device:C", 274.32, 76.2, "22p", {"1": "INV1", "2": "TP1"})
P("U1", "Amplifier_Operational:NE5532", 304.8, 60.96, "NE5532", {"1": "TP1", "2": "INV1", "3": "VREF"}, unit=1)

# --- Bloc 4 : étage 2 ------------------------------------------------------------
blocks.append(("4. Étage 2 (inverseur, gain 2,1 à 49)", 15, 110, 125, 180))
P("C3", "Device:C", 27.94, 144.78, "33n", {"1": "TP1", "2": "N2"})
P("R3", "Device:R", 43.18, 144.78, "4,7k", {"1": "N2", "2": "INV2"})
P("R4", "Device:R", 60.96, 132.08, "10k", {"1": "INV2", "2": "N3"})
P("RV1", "Device:R_Potentiometer", 60.96, 157.48, "220k (3296Y)", {"1": "N3", "2": "N3", "3": "TP2"})
P("C4", "Device:C", 78.74, 144.78, "22p", {"1": "INV2", "2": "TP2"})
P("U1", "Amplifier_Operational:NE5532", 106.68, 144.78, "NE5532", {"5": "VREF", "6": "INV2", "7": "TP2"}, unit=2)

# --- Bloc 5 : comparateur ---------------------------------------------------------
blocks.append(("5. Comparateur", 135, 110, 215, 180))
P("R5", "Device:R", 147.32, 139.7, "1k", {"1": "TP2", "2": "CMP_IN"})
P("U2", "Comparator:LM393", 177.8, 139.7, "LM393", {"1": "CMP_OUT", "2": "VREF", "3": "CMP_IN"}, unit=1)
P("U2", "Comparator:LM393", 177.8, 165.1, "LM393", {"5": "GND", "6": "VREF", "7": "NC"}, unit=2)
P("R7", "Device:R", 205.74, 132.08, "1k", {"1": "+12V", "2": "LED_A"})
notes.append(("Signal < VREF : DEL allumée, BIT = 1.", 140, 176))

# --- Bloc 6 : isolation et mise en forme -----------------------------------------
blocks.append(("6. Isolation (GND | GND_D) et mise en forme 3,3 V", 225, 110, 405, 180))
P("U3", "Isolator:4N25", 248.92, 142.24, "4N25", {"1": "LED_A", "2": "CMP_OUT", "3": "NC", "4": "GNDD", "5": "OPTO_C", "6": "OPTO_B"}, txt=(-5.08, -10.16))
P("R8", "Device:R", 274.32, 129.54, "3,3k", {"1": "+3V3", "2": "OPTO_C"})
P("R9", "Device:R", 274.32, 157.48, "470k", {"1": "OPTO_B", "2": "GNDD"})
P("U5", "74xx:74HC14", 302.26, 142.24, "74HC14", {"1": "OPTO_C", "2": "BIT"}, unit=1)
for i, (u, inp, outp) in enumerate([(2, "3", "4"), (3, "5", "6"), (4, "9", "8"), (5, "11", "10"), (6, "13", "12")]):
    P("U5", "74xx:74HC14", 337.82 + 25.4 * (i % 3), 132.08 + 25.4 * (i // 3), "74HC14",
      {inp: "GNDD", outp: "NC"}, unit=u)
notes.append(("R8 1 à 3,3 k et R9 100 k à 1 M : à ajuster pour des fronts nets.", 230, 176))

# --- Bloc 7 : alimentation des circuits intégrés --------------------------------
blocks.append(("7. Alimentation des CI et découplage", 15, 195, 125, 270))
P("U1", "Amplifier_Operational:NE5532", 27.94, 228.6, "NE5532", {"4": "GND", "8": "+12V"}, unit=3)
P("C12", "Device:C", 40.64, 228.6, "100n", {"1": "+12V", "2": "GND"})
P("U2", "Comparator:LM393", 60.96, 228.6, "LM393", {"4": "GND", "8": "+12V"}, unit=3)
P("C13", "Device:C", 73.66, 228.6, "100n", {"1": "+12V", "2": "GND"})
P("U5", "74xx:74HC14", 96.52, 228.6, "74HC14", {"7": "GNDD", "14": "+3V3"}, unit=7)
P("C14", "Device:C", 111.76, 228.6, "100n", {"1": "+3V3", "2": "GNDD"})

# --- Bloc 8 : numérisation et stockage -----------------------------------------
blocks.append(("8. Numérisation, horodatage et stockage (côté GND_D)", 135, 195, 300, 270))
P("U4", "rng_eggs:W5500-EVB-Pico2", 175.26, 231.14, "W5500-EVB-Pico2", txt=(-15.24, -19.05), nets=
  {"40": "+5V", "36": "+3V3", "3": "GNDD", "38": "GNDD", "4": "BIT",
   "14": "SD_SCK", "15": "SD_MOSI", "16": "SD_MISO", "17": "SD_CS", "31": "TEMP_ADC"})
P("#FLG03", "power:PWR_FLAG", 142.24, 213.36, "PWR_FLAG", {"1": "GNDD"})
P("J2", "Connector_Generic:Conn_01x06", 233.68, 231.14, "Module microSD 3,3 V",
  {"1": "+3V3", "2": "GNDD", "3": "SD_SCK", "4": "SD_MOSI", "5": "SD_MISO", "6": "SD_CS"})
notes.append(("Pico alimenté par son USB (adaptateur propre à l'œuf).\nGP16-GP21 : W5500 interne (SPI0). Échantillonnage du BIT à 200 Hz par PIO.\nJ2 : 1 3V3, 2 GND, 3 SCK, 4 MOSI (DI), 5 MISO (DO), 6 CS.", 140, 258))

# --- Bloc 9 : température -------------------------------------------------------
blocks.append(("9. Température de la source (covariable)", 310, 195, 405, 245))
P("U6", "Sensor_Temperature:LM35-LP", 327.66, 220.98, "LM35DZ", {"1": "+5V", "2": "TEMP_OUT", "3": "GNDD"})
P("R11", "Device:R", 358.14, 215.9, "75", {"1": "TEMP_OUT", "2": "TEMP_ADC"})
P("C15", "Device:C", 375.92, 220.98, "1µ", {"1": "TEMP_ADC", "2": "GNDD"})
P("C16", "Device:C", 393.7, 220.98, "100n", {"1": "+5V", "2": "GNDD"})
notes.append(("LM35 collé près de Q1 / DZ1, mais branché\ndu côté GND_D (il ne traverse pas l'isolation).", 315, 238))

# ---------------------------------------------------------------- construction
sch = Schematic.create_new()
sch.version = "20230121"
sch.generator = "eeschema"
sch.uuid = U()
sch.paper = PageSettings(paperSize="A3")
sch.titleBlock = TitleBlock(title="RNG egg v1 — un œuf (breadboard)", date="2026-12-05", revision="0.1",
                            company="siliconblackbox / rng-eggs",
                            comments={1: "Œuf A : source 2N3904 (Q1) ; œuf B : source Zener (DZ1)",
                                      2: "Liaisons par étiquettes de net : connexions exactes, fils à dessiner",
                                      3: "Généré à partir de RNG-01_breadboard_schema.pdf (sans CD4053)"})
root_path = "/" + sch.uuid
lib_needed = {}
pwr_count = [0]

def eff(size=1.27, hide=False, justify=None):
    e = Effects(font=Font(height=size, width=size), hide=hide)
    if justify:
        e.justify = Justify(horizontally=justify)
    return e

def place_symbol(ref, libid, x, y, value, unit=1, rot=0, dnp=False, in_bom=True, power=False, txt=(3.81, -6.35)):
    sym = lib_needed.setdefault(libid, libsym(libid))
    s = SchematicSymbol()
    s.libId = libid
    s.position = Position(X=x, Y=y, angle=rot)
    s.unit = unit
    s.inBom = in_bom
    s.onBoard = in_bom
    s.dnp = dnp
    s.uuid = U()
    s.properties = [
        Property(key="Reference", value=ref, id=0, position=Position(X=round(x + txt[0], 2), Y=round(y + txt[1] if not power else y + 5.08, 2), angle=0),
                 effects=eff(hide=power, justify="left")),
        Property(key="Value", value=value, id=1, position=Position(X=round(x + txt[0], 2), Y=round(y + txt[1] + 2.29 if not power else y - 5.08, 2), angle=0),
                 effects=eff(justify="left" if not power else None)),
        Property(key="Footprint", value="", id=2, position=Position(X=x, Y=y, angle=0), effects=eff(hide=True)),
        Property(key="Datasheet", value="", id=3, position=Position(X=x, Y=y, angle=0), effects=eff(hide=True)),
    ]
    s.pins = {num: U() for num in pins_of(sym, unit)}
    s.instances = [SymbolProjectInstance(name=PROJECT, paths=[SymbolProjectPath(
        sheetInstancePath=root_path, reference=ref, unit=unit)])]
    sch.schematicSymbols.append(s)
    return sym

DIRS = {0: (-1, 0, "left"), 180: (1, 0, "right"), 90: (0, 1, "down"), 270: (0, -1, "up")}
LABEL_ANGLE = {"left": 180, "right": 0, "up": 90, "down": 270}

for p in parts:
    sym = place_symbol(p["ref"], p["lib"], p["x"], p["y"], p["value"], p["unit"], p["rot"], p["dnp"],
                       in_bom=not p["ref"].startswith("#"), power=p["ref"].startswith("#"), txt=p["txt"])
    pins = pins_of(sym, p["unit"])
    for num, net in p["nets"].items():
        pin = pins[num]
        px, py = p["x"] + pin.position.X, p["y"] - pin.position.Y
        px, py = round(px, 2), round(py, 2)
        if net == "NC":
            sch.noConnects.append(NoConnect(position=Position(X=px, Y=py), uuid=U()))
            continue
        dx, dy, d = DIRS[int(pin.position.angle) % 360]
        ex, ey = round(px + dx * STUB, 2), round(py + dy * STUB, 2)
        sch.graphicalItems.append(Connection(type="wire", points=[Position(X=px, Y=py), Position(X=ex, Y=ey)],
                                             stroke=Stroke(width=0, type="default"), uuid=U()))
        if net in POWER:
            pwr_count[0] += 1
            rot = (ROT_GND if net.startswith("GND") else ROT_UP)[d]
            place_symbol(f"#PWR{pwr_count[0]:03d}", POWER[net], ex, ey, net, rot=rot, in_bom=False, power=True)
        else:
            sch.labels.append(LocalLabel(text=net, position=Position(X=ex, Y=ey, angle=LABEL_ANGLE[d]),
                                         effects=eff(justify="right" if d in ("left", "down") else "left"),
                                         uuid=U()))

for title, x0, y0, x1, y1 in blocks:
    sch.shapes.append(Rectangle(start=Position(X=x0, Y=y0), end=Position(X=x1, Y=y1),
                                stroke=Stroke(width=0, type="dash"), fill=Fill(type="none"), uuid=U()))
    sch.texts.append(Text(text=title, position=Position(X=x0 + 2, Y=y0 + 4, angle=0),
                          effects=eff(size=2.0, justify="left"), uuid=U()))
for txt, x, y in notes:
    sch.texts.append(Text(text=txt.replace("\n", "\\n"), position=Position(X=x, Y=y, angle=0), effects=eff(justify="left"), uuid=U()))

sch.libSymbols = list(lib_needed.values())
sch.to_file(os.path.join(OUT, f"{PROJECT}.kicad_sch"), encoding="utf-8")
with open(os.path.join(OUT, f"{PROJECT}.kicad_pro"), "w") as f:
    f.write('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n' % PROJECT)
print("ok", len(parts), "symboles placés")
