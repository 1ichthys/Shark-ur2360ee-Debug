# Shark UR2360EE — Complete Hardware Troubleshooting Guide

**Applicable Models:** Shark Ninja **UR2360EE-US / UR2360E-E US** (Matrix / Lidar Matrix Pro)
**Motherboard Silkscreen:** `SNLDAREZPLM021.PCBDOC Genbyte 2023-1-5(07)` · Sticker: `Shark_2023_360Lidar Pro_EBOM_V2`

This guide documents the proven IR cliff/wall emitter circuit, Dust Cup Hall sensor, board component map, multimeter setup, and step-by-step pinpoint tests (`T1`–`T8`) to diagnose and permanently repair hardware faults without guesswork.

> **Looking for a real solved example?** See [`case-study-solved-example.md`](case-study-solved-example.md) and [`../reference/case-study-test-log.json`](../reference/case-study-test-log.json).

---

## 1. Safety Rules & Conventions

### Mandatory Safety Rules
1. **Battery UNPLUGGED** for all **Continuity (`•)))`), Resistance (`Ω`), and Diode (`▶|`)** tests. Never measure ohms/continuity/diode on a powered board.
2. **Powered tests (`DC Volts V⎓` ONLY):** Confirm the meter displays **`DC` (`⎓`)** — not `AC` (`~`) — and hold probe tips steady without slipping across adjacent pins.
3. **Never bypass cliff sensors** or jumper phototransistor signals to `3.3 V` / `GND`. Always repair the true hardware fault so stair/drop protection works.
4. **Never connect a `3.3 V` logic analyzer** to cliff/wall IR LED pins (they operate at `~12–16.3 V`).
5. **Do not** attempt MCU unlock, read-protection removal, mass erase, or reflashing on `U2001` (`GD32F303VET6`).

### Board-View Orientation & Pin Counting
- **Pin 1** on every connector is marked by the white silkscreen **arrow (`^` / `◁`)**.
- **Board-view Left vs. Right:** Looking at the **top** of the motherboard with the straight rear edge at top and curved front nose at bottom (matching `board-model/assets/top_board.jpg`):
  - **Left side:** `J2301`, `J2703` (8-pin), `J2704` (4-pin), `Q2702`
  - **Right side:** `J2701` (11-pin), `J2702` (4-pin), `Q2705`
  - *(Note: relative to the robot driving forward, Shark's silkscreen on the wall sensor PCBs is mirrored: the board-left wall PCB is labeled `"Right Along Wall PCB" PN 1371623`, and the board-right wall PCB is labeled `"Left Along Wall IR PCB" PN 1372178`. This guide consistently uses **board-view** Left/Right.)*

---

## 2. Multimeter Setup Cheat Sheet (Doyle DM500 / Standard DMM)

- **Lead Jacks (ALL tests `T1`–`T8`):**
  - **RED (`+`) lead** → **`V mA µA Ω`** jack *(never leave in `10A`!)*
  - **BLACK (`−`) lead** → **`COM`** jack
- **Modes:**
  - **Continuity Beep (`•)))`)** *(Battery UNPLUGGED)*: Dial `Ω ▶| •))) CAP` → press `MODE / REL` until **`•)))`** appears. *(Touch leads together first: should beep and read `< 0.5 Ω`.)*
  - **Diode Test (`▶|`)** *(Battery UNPLUGGED, Harness UNPLUGGED)*: Dial `Ω ▶| •))) CAP` → press `MODE / REL` until **`▶|`** appears.
  - **Resistance (`Ω`)** *(Battery UNPLUGGED)*: Dial `Ω ▶| •))) CAP` (default **`Ω`**).
  - **DC Volts (`V⎓`)** *(Battery PLUGGED IN)*: Dial `V⎓~` → confirm **`DC` (`⎓`)** on LCD.

---

## 3. Proven IR Emitter Series-Chain Architecture

### 3.1 Sensor PCB Internal Wiring
Every 4-pin cliff or wall IR module (`PN 1371623` etc., see [`../reference/photos/left-wall-ir-pcb-pn1371623.jpg`](../reference/photos/left-wall-ir-pcb-pn1371623.jpg)) contains only two discrete components — a phototransistor (`PT`) and an IR LED (`IR`):
- **Pin 1** (Green on cliff; White on left wall; Blue on right wall): **GND** (PT emitter)
- **Pin 2** (White on cliff; Yellow on left wall; Brown on right wall): **PT collector** (pulled up to `3.3 V` on motherboard → `U2701` SGM8544 quad op-amp → MCU ADC)
- **Pin 3** (Black on cliff & left wall; Green on right wall): **IR LED Cathode (−)** *(isolated from GND/3.3V on the sensor PCB)*
- **Pin 4** (Red on cliff & left wall; White on right wall): **IR LED Anode (+)** *(isolated from GND/3.3V on the sensor PCB)*

> **Watch out for `J2701` (Right 11-pin connector):** Pins 1–4 = Right Side Cliff; Pins 5–8 = Right Wall IR (**Pin 7 Green = Cathode, Pin 8 White = Anode**); **Pins 9–11 (Yellow/Black/Red) = separate `5.1 V` auxiliary sensor**, NOT the Wall IR LED!

### 3.2 Low-Side Constant-Current Sink (`Q2702`/`Q2704` Left, `Q2705`/`Q2706` Right)
- **`Q2702` / `Q2705` (SOT-89 NPN, marked `BL`):**
  - Pin 1 (Base): driven by MCU + throttled by `Q2704`/`Q2706` collector
  - Pin 2 + Wide Metal Tab (Collector): bottom of the 3-LED series string (`~12.2 V` to GND when healthy at `~16.3 V` battery)
  - Pin 3 (Emitter): tied to parallel current-sense resistors `7R50 || 7R50 = 3.75 Ω` (`~3.5 Ω` measured) → **GND**
- **`Q2704` / `Q2706` (SOT-23 NPN, marked `2X` = MMBT4401):** Current-limit feedback transistor (`V_BE ≈ 0.65 V / 3.75 Ω ≈ 173 mA` constant LED current).

### 3.3 Right Side Series Chain (`J2701` → `J2702` → `Q2705`)
```text
+VBAT (~14.2–16.3 V)
  └──► J2701 Pin 8 (White)
         └──► [Right Wall IR LED] ──► J2701 Pin 7 (Green)
                                          │  (PCB Jumper — < 1 Ω)
         ┌────────────────────────────────┘
         ▼
       J2701 Pin 4 (Red)
         └──► [Right Side Cliff IR LED] ──► J2701 Pin 3 (Black)
                                                │  (PCB Jumper — < 1 Ω)
         ┌──────────────────────────────────────┘
         ▼
       J2702 Pin 4 (Red)
         └──► [Right Front Cliff IR LED] ──► J2702 Pin 3 (Black)
                                                 │  (PCB Sink Link — < 1 Ω)
                                                 ▼
                                            Q2705 Tab / Collector (~12.2 V powered)
                                                 │
                                            Q2705 Emitter → R2754 || R2755 (3.75 Ω) → GND
```

### 3.4 Left Side Series Chain — **Mirrored Order** (`J2704` → `J2703` → `Q2702`)
```text
+VBAT (~14.2–16.3 V)   [Hop 1 — verify live DC V at J2704-4]
  └──► J2704 Pin 4 (Red)
         └──► [Left Front Cliff IR LED] ──► J2704 Pin 3 (Black)
                                                │  [Hop 2 — Test T2]
                                                │  Runs via underside TP2734 / TP2513 / TP2731
         ┌──────────────────────────────────────┘
         ▼
       J2703 Pin 8 (Red)
         └──► [Left Wall IR LED — PN 1371623] ──► J2703 Pin 7 (Black)   [Test T4]
                                                      │  [Hop 3 — Test T3]
                                                      │  Runs via underside TP2727 / TP2726
         ┌────────────────────────────────────────────┘
         ▼
       J2703 Pin 4 (Red)
         └──► [Left Side Cliff IR LED] ──► J2703 Pin 3 (Black)
                                               │  [Hop 4 — Test T1, top-layer pour]
                                               ▼
                                          Q2702 Tab / Collector (~12.2 V when healthy)
                                               │
                                          Q2702 Emitter → R2750 || R2746 (3.75 Ω) → GND  [Test T5]
```

**Why one broken link kills all 3 LEDs on a side:** Because all 3 IR LEDs are in series, **any single open via, broken trace, or open IR LED** stops current through all three emitters and drops `Q2702`/`Q2705` Tab voltage from `~12.2 V` down near `0 V`.

---

## 4. Pinpoint Diagnostic Plan (`T1`–`T8`)

Start with a **smartphone camera check** while powered on to see which of the 6 IR emitters are dark. If the entire Left side is dark (the most common failure due to underside liquid ingress beneath `J2703`/`J2704`), run **`T1`–`T5` in order with the battery unplugged**.

| ID | Battery / Harness | Mode | Red (`+`) | Black (`−`) | Expected Healthy | Working Right Reference Twin |
|---|---|---|---|---|---|---|
| **T1** | **UNPLUGGED** | Continuity `•)))` | `Q2702` Tab | `J2703` Pin 3 | **`< 1.0 Ω` (beep)** | `Q2705` Tab ↔ `J2702` Pin 3 |
| **T2** | **UNPLUGGED** | Continuity `•)))` | `J2704` Pin 3 | `J2703` Pin 8 | **`< 1.0 Ω` (beep)** | `J2701` Pin 3 ↔ `J2702` Pin 4 |
| **T2B** | **UNPLUGGED** *(only if T2 = OL)* | Continuity `•)))` | `TP2734` (bot) & top-to-bot via check | `TP2731` (bot) *(also check `J2704-3↔TP2734` and `J2703-8↔TP2731`)* | **`< 1.0 Ω`** | Isolates dead bottom trace vs. dead plated via barrel |
| **T3** | **UNPLUGGED** | Continuity `•)))` | `J2703` Pin 7 | `J2703` Pin 4 | **`< 1.0 Ω` (beep)** | `J2701` Pin 7 ↔ `J2701` Pin 4 |
| **T4** | **UNPLUGGED + HARNESS OUT** | Diode `▶\|` | **Unplugged** Wall PCB plug Red wire (Pin 8) | Black wire (Pin 7) *(test both polarities!)* | **`~1.05–1.35 V` fwd, `OL` rev** | **Unplugged** Right Wall (`J2701` Pin 8 White → Pin 7 Green — *not* pins 10–11!) or `J2702` Red → Black |
| **T5** | **UNPLUGGED** | Resistance `Ω` | `Q2702` Emitter leg (top of `R2750`/`R2746`) | `J2703` Pin 1 or `TP27` (GND) | **`~3.5–3.8 Ω`** *(GND end of `R2750` = `0 Ω`)* | `Q2705` Emitter (`R2754\|\|R2755`) → `J2701` Pin 1 |
| **T6** | **LIVE** *(off-state reads OL via `Q2502`)* | DC Volts `V⎓` | `J2704` Pin 4 | Battery `−` or `J2703` Pin 1 (GND) | **`~VBAT` (`14.2–16.3 V`)** | `J2701` Pin 8 → GND (`~VBAT`) |
| **T7** | **LIVE (Sensors IN)** | DC Volts `V⎓` | Walk down chain `J2704-4 → 3 → J2703-8 → 7 → 4 → 3 → Q2702 Tab` | `J2703` Pin 1 (GND) | Steps down `~1.3 V`/LED ending at **`~12.2 V`** on `Q2702` Tab | `Q2705` Tab → GND (`~12.2 V`) |
| **T8** | **LIVE (`J2301` IN)** | DC Volts `V⎓` | Dust Cup Hall PCB `VCC` then `VOUT` pad (or `J2301` Pin 1/2) | `GND` pad (or `J2301` Pin 3) | **`VCC ≈ 5.1 V`**; **`VOUT ≈ 5.1 V`**, snapping to **`~0 V`** with magnet on `U1B` | Try both magnet poles; check Hall PCB seating & bin magnet |

### Repair Strategy Once Pinpointed
- **Open PCB hop (`T1`, `T2`, or `T3` = `OL` or high `Ω`):**
  1. Clean any underside corrosion residue with 91%+ isopropyl alcohol and let dry completely.
  2. Solder **one short insulated 30 AWG jumper wire** directly on the **top side** between the two open connector/transistor pads (e.g., `J2704` Pin 3 ↔ `J2703` Pin 8 for a `T2` failure).
  3. **Before reconnecting the battery**, verify `< 1.0 Ω` across the jumper and `OL` to every adjacent pin and `GND`.
  4. Power on and confirm all **6 IR emitters** glow on a phone camera (and `Q2702` Tab reads `~12.2 V`).
- **Open IR LED (`T4` = `OL` in both directions on the unplugged plug while known-good plugs read `> 1 V`):** Replace the failed sensor PCB (`PN 1371623` for Left Wall IR, or the cliff harness).
- **Dust Bin Error (`T8`):** If `VOUT` toggles `5.1 V ↔ 0 V` with a loose magnet, reseat `PN 1371624` flush in its plastic pocket (check orientation) and confirm the magnet inside the dust bin is intact.

---

## 5. Motherboard Functional Block Map (874 Mapped Parts in `board-model/`)

| Functional Block | Key Components | Notes |
|---|---|---|
| **Main MCU** | `U2001` (**GD32F303VET6**, LQFP-100 Cortex-M4), `QZ2001` (`8.000 MHz`), `J2001` (14-hole header) | Pin 1 dimple/triangle at bottom-right in top view. |
| **Sensor Analog Front-End** | `U2701` (**SGM8544**, TSSOP-14 quad op-amp), `R2701`–`R2733`, `C2701`–`C2738` | Conditions cliff & wall phototransistor outputs into MCU ADC. |
| **Left IR Driver** | `J2704` (4p), `J2703` (8p), `Q2702` (`BL`), `Q2704` (`2X`), `R2750`/`R2746` (`7R50`) | Underside corrosion-prone test pads: `TP27` (GND), `TP2713`, `TP2726`, `TP2727`, `TP2731`, `TP2513`, `TP2734`, `TP2747`, `TP2750`. |
| **Right IR Driver** | `J2702` (4p), `J2701` (11p), `Q2705` (`BL`), `Q2706` (`2X`), `R2754`/`R2755` (`7R50`) | Underside mirror pads: `TP28` (GND), `TP2710` (thermal), `TP2712`, `TP2725`, `TP2728`, `TP2749`, `TP2752`. |
| **Dust Cup Hall Sensor** | `J2301` (3p, Yellow/Black/Red) → `PN 1371624` (`U1B`, `VCC`/`VOUT`/`GND`) | Sits immediately beside `J2703` on the left edge of the motherboard. |
| **Power & Charging** | `J_BATT`, `Q2502` (`NCE60P12K`), `L2501` (`101`), `D2501`–`D2504` (`SS34C`), `U2501` (`LM358`), `U2402` (`3.3 V` LDO), `C2505` (`100 µF 35 V`) | `3.3 V`, `5.1 V`, and `+VBAT` rails. |
| **Motors / RF / UI** | `U2202`–`U2204`, `U1000` (shielded SoC/Lidar), `U1601` (`Fn-Link 6223N-SRD`), `U2002` (IMU), `U2801` (LEDs), front IR `Q2606`/`Q2607` | Unrelated to cliff IR emitters. |
