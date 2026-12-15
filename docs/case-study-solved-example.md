# Reference Case Study — Real Solved Shark UR2360EE Repair

> **Note:** This document preserves the author's original measurements, diagnostic reasoning, and verified repair as a **reference baseline** for future users and AI agents. Your own readings belong in `board-model/test_log.json` (which starts blank).
> Machine-readable data: [`../reference/case-study-test-log.json`](../reference/case-study-test-log.json) and [`../reference/case-study-readings.xlsx`](../reference/case-study-readings.xlsx).

---

## 1. Initial Symptoms
- Robot spun in circles and threw a **false cliff error**.
- **Phone camera IR check:**
  - Right side (`J2701` / `J2702` / `Q2705`): all 3 IR LEDs glowing normally.
  - Left side (`J2703` / `J2704` / `Q2702`): front cliff, side cliff, and wall IR LEDs **all completely dark**.
- Replacing the entire cliff-sensor harness ring did **not** fix the issue.
- Visual inspection of the underside directly beneath `J2703` / `J2704` / `Q2702` revealed a localized **liquid-corrosion puddle** centered around bright-silver `TP27` (GND, cathodically protected) with heavily blackened/orange-brown surrounding `+12–16 V` pads and vias (`TP2513`, `TP2731`, `TP2734`, `TP2713`, `TP2726`, `TP2727`, `TP2747`, `TP2750`).

---

## 2. Prior Baseline Measurements (Sessions 1 & 2)
Full connector spreadsheet: [`../reference/case-study-readings.xlsx`](../reference/case-study-readings.xlsx).

- **Ground & logic rails healthy:** GND continuity confirmed on `J2704-1`, `J2703-1 & 5`, `J2702-1`, `J2701-1, 5 & 10`, `J2301-3`; `3.3 V` pull-ups present on all phototransistor lines; `5.1 V` present on `J2301` and `J2701` Pins 9 & 11.
- **Driver transistors & sense resistors healthy on both sides:**
  - `R2746 || R2750` (Left) and `R2754 || R2755` (Right) both read **`3.5 Ω`**.
  - `Q2702` and `Q2705` diode-tested identically within `0.002 V` (`Base→Collector 0.648 V`, `Base→Emitter 0.649 V`, `Tab→Base/Emitter OL`).
- **Powered transistor tab contrast (key breakthrough):**
  - **Right (`Q2705`, working):** Tab–Base = **`12.2 V`**, Tab–Emitter = **`12.2 V`** (`16.3 V - 3 × ~1.35 V ≈ 12.25 V`).
  - **Left (`Q2702`, faulty):** Tab–Base = **`0.347 V`**, Tab–Emitter = **`0.5 V`** (later `0.067 V` to GND in `T7`).
- **Key Session 2 voltage clue (measured from `+VBAT = 16.3 V`):**
  - `J2704` Pin 4 = `0.299 V` from `+` (`16.00 V` rail — power arrived!).
  - `J2704` Pin 3 = steady `0.92 V` from `+` (`15.38 V`).
  - **`J2703` Pin 8 jumped erratically between `16.2 V` and `~0 V`** — pointing directly at Hop 2 (`J2704-3 ↔ J2703-8`).

---

## 3. Pinpoint Probe Results (`T1`–`T8`)

| Test | Probed Points | Author's Reading | Verdict & Lesson Learned |
|---|---|---|---|
| **T1** | `Q2702` Tab ↔ `J2703` Pin 3 | **`0 Ω`** | **PASS** — Hop 4 runs on a wide top-layer copper pour and was intact. *(Note: `J2704 ↔ Q2702` read `OL`, which is normal due to mirrored Left/Right chain order.)* |
| *(Legacy T1B)* | `TP2747 ↔ TP2713` *(and Right twin `TP2749 ↔ TP2712`)* | `OL` on **both** Left and Right | **Retired test** — proved those two bottom pads are on different nets on a healthy board. |
| **T2** | **`J2704` Pin 3 ↔ `J2703` Pin 8** | **`OL`** | **FAULT FOUND** — Hop 2 completely open! |
| **T2B (bottom track)** | **`TP2734` ↔ `TP2731`** | **`0 Ω`** | Bottom copper track between `TP2734` and `TP2731` survived intact. |
| **T2B (via isolation)** | **`J2704` Pin 3 ↔ `TP2734`** = **`0 Ω`**<br>**`J2703` Pin 8 ↔ `TP2731`** = **`OL`** | **`0 Ω` / `OL`** | **EXACT ROOT CAUSE:** Plated via barrel directly under **`J2703` Pin 8** (`TP2731`/`TP2513`) corroded open! |
| **T3** | `J2703` Pin 7 ↔ `J2703` Pin 4 | **`0 Ω`** | **PASS** — Hop 3 intact. |
| **T4** | Unplugged Left Wall IR plug (`PN 1371623`, Pin 8 Red → Pin 7 Black) vs. Right Wall IR (`J2701` Pin 8 White → Pin 7 Green) | **`> 1.0 V` forward** on both sides | **PASS** — Left Wall IR LED healthy. *(Initial `OL` happened when checking `J2701` Pins 10–11, which are a `5.1 V` auxiliary sensor, not the IR LED.)* |
| **T5** | `R2750` / `Q2702` Emitter → `J2703` Pin 1 (GND) | **`0 Ω`** (GND end) / **`3.5 Ω`** (Emitter leg) | **PASS** — Emitter shunt to GND healthy. |
| **T6** | `C2505 (+)` → `J2704` Pin 4 (battery out) | `OL` | **Normal off-state** — `Q2502` isolates the branch unpowered; `+16.0 V` already confirmed live at `J2704` Pin 4. |
| **T7** | `Q2702` Tab → GND (live, pre-fix) | **`0.067 V`** | Confirmed zero series-chain voltage reaching `Q2702` Tab before jumper. |
| **T8** | Dust Cup Hall PCB (`PN 1371624`, `J2301`, live) | **`VCC ≈ 5 V`**, **`VOUT ≈ 5 V`** | Electrically healthy; Hall PCB was unseated in its chassis pocket so the dust bin magnet did not trigger `U1B`. |

---

## 4. Applied Fixes & Verified Outcome

1. **Cliff / Wall IR Fix:**
   - Soldered **one short insulated 30 AWG jumper wire** on the top side directly from **`J2704` Pin 3** to **`J2703` Pin 8** (bypassing all three corroded underside pads/vias `TP2734`, `TP2513`, and `TP2731`).
   - Verified `< 1 Ω` across the jumper and `OL` to adjacent pins & GND before plugging the battery back in.
   - **Result:** All **6 IR cliff & wall emitters** immediately lit up brightly on a phone camera!

   ![Mock diagram of the 30 AWG top-side jumper wire connecting J2703 Pin 8 and J2704 Pin 3](../reference/photos/left-connectors-jumper-mock.jpg)
2. **Dust Bin Error Fix (caught before reassembly):**
   - While testing open on the bench, the robot reported a "Check Dust Bin" error.
   - Verified `VCC ≈ 5 V` and `VOUT ≈ 5 V` on the Dust Cup Hall PCB (`PN 1371624`, `J2301`), then discovered the Hall PCB was not fully seated in its chassis pocket next to the dust-bin magnet.
   - **Result:** Reseating the Hall PCB cleared the dust bin error immediately!
