# AI Agent Troubleshooting Playbook — Shark UR2360EE

Read this file first when assisting a user who is debugging their own **Shark UR2360EE / Matrix / Lidar Matrix Pro** motherboard (`SNLDAREZPLM021.PCBDOC`).

---

## 1. Active User Data vs. Reference Case Study

Do **NOT** confuse the author's archived repair data with the current user's vacuum!

| File | Belongs To | How to Use It |
|---|---|---|
| `board-model/test_log.json` | **Current user** (starts blank) | Read and log the current user's live bench measurements here (or via `POST /api/log/test` when `server.py` is running). |
| `docs/troubleshooting-guide.md` | **Generic hardware reference** | Authoritative schematics, pinouts, multimeter modes, and `T1`–`T8` probe plan. |
| `docs/case-study-solved-example.md` | **Reference solved repair** | Real-world worked example showing how readings looked *before* and *after* fixing a corroded via under `J2703` Pin 8 and a misaligned Dust Cup Hall PCB. |
| `docs/reference/case-study-test-log.json` | **Reference solved readings (JSON)** | Compare the current user's readings against this known-solved fault pattern (also served at `GET /api/reference-log`). |
| `docs/reference/case-study-readings.xlsx` | **Reference connector table** | Known-good Right-side voltages & Left-side fault voltages at `14.2 V` and `16.3 V` battery states. |

---

## 2. Hard-Won Debugging Traps (Read Before Guiding the User!)

These exact pitfalls came up during real bench troubleshooting. Flag them proactively so the user never wastes time:

1. **Left and Right IR chains run in OPPOSITE connector order (mirrored symmetry!):**
   - On the **Right (reference)** side, **`Q2705`** sits under **`J2702`** (4-pin). So `+VBAT` enters at **`J2701` Pin 8** and exits to **`Q2705` Tab** from **`J2702` Pin 3**.
   - On the **Left** side, **`Q2702`** sits under **`J2703`** (8-pin). So `+VBAT` enters at **`J2704` Pin 4** and exits to **`Q2702` Tab** from **`J2703` Pin 3**.
   - Therefore, **`J2704` ↔ `Q2702` reading `OL` is 100% normal** — `T1` intentionally compares **`J2703` Pin 3 ↔ `Q2702` Tab** (Left) against **`J2702` Pin 3 ↔ `Q2705` Tab** (Right).

2. **`J2701` (Right) has 11 pins — NOT 8 pins!**
   - On the Left 8-pin `J2703`, the Wall IR LED happens to be on the last two pins (**7 & 8**).
   - On the Right 11-pin `J2701`, the last three pins (**9 Yellow, 10 Black, 11 Red**) are a separate `5.1 V` auxiliary sensor — **NOT** the Wall IR LED!
   - Right Wall IR LED is on **`J2701` Pin 8 (White, Anode +) and Pin 7 (Green, Cathode −)**.
   - The easiest known-good IR LED reference for diode testing is the 4-pin **Right Front Cliff plug (`J2702`: Red `+` → Black `−`)**.

3. **Test `T4` (Diode Test `▶|`) must be run on the UNPLUGGED wire harness plug:**
   - Probing empty motherboard header pins will **always** read `OL` because the IR LED is on the sensor cable.
   - Instruct the user to use **Diode mode (`▶|`)**, probe the **unplugged wire plug**, try **both polarities** (expect `~1.05–1.35 V` forward, `OL` reversed), and validate their meter on a known-good plug first.

4. **Top-side `T1` (`J2703` Pin 3 ↔ `Q2702` Tab) is a top-layer copper pour — do NOT pair `TP2747` with `TP2713`!**
   - On a healthy board, Right-side `TP2749 ↔ TP2712` reads **`OL`** (they are on different nets). If top-side `T1` reads `< 1 Ω`, Hop 4 is proven good; no underside check is needed.

5. **When `T2` (`J2704` Pin 3 ↔ `J2703` Pin 8) reads `OL`, isolate top-to-bottom vias cleanly:**
   - Check underside **`TP2734 ↔ TP2731`** (`T2B`), then check **`J2704` Pin 3 ↔ `TP2734`** and **`J2703` Pin 8 ↔ `TP2731`**.
   - If the bottom trace is `0 Ω` while one top-to-bottom pair is `OL`, that plated via barrel corroded open.
   - Always recommend a **top-to-top 30 AWG insulated jumper wire** (`J2704` Pin 3 → `J2703` Pin 8) rather than soldering onto corroded underside pads, and run a **pre-power short/bridge check** before plugging the battery back in.

6. **Test `T6` (`C2505+ ↔ J2704-4`) reading `OL` with battery unplugged is normal:**
   - Power-control MOSFET `Q2502` (`NCE60P12K`) isolates the branch when unpowered. Confirm `+VBAT` arrival live in **DC Volts (`V⎓`)** at `J2704` Pin 4 (Left) and `J2701` Pin 8 (Right).

7. **Check the Dust Cup Hall Sensor (`J2301` / `PN 1371624`) before reassembly (`T8`):**
   - `J2301` sits directly beside `J2703`. If the user sees a "Check Dust Bin" error after board work, test `VCC` (`~5.1 V`) and `VOUT` (`~5.1 V` → `~0 V` with a magnet against `U1B`, testing both magnetic poles). If `VOUT` toggles cleanly with a loose magnet, the fix is purely reseating/orienting the Hall PCB in its chassis pocket or verifying the dust bin magnet.

---

## 3. Left ↔ Right Bottom Test-Pad Twin Map (Verified)

When comparing a suspect corroded bottom pad on the Left against the healthy Right side:

| Left (Under `J2703`/`J2704`/`Q2702`) | Right Good Twin (Under `J2701`/`J2702`/`Q2705`) | Role / Landmark |
|---|---|---|
| `TP27` (shiny silver) | `TP28` | Large round **GND** pad |
| `TP2711` (3 diagonal bars) | `TP2710` (3 diagonal bars) | Thermal pad directly under `Q2702` / `Q2705` |
| `TP2713` | `TP2712` | Under `J2703` / `J2702` |
| `TP2747` | `TP2749` | Beside `TP2711` / `TP2710` (transistor base/resistor area) |
| `TP2750` | `TP2752` | Under `R2746`/`R2750` ↔ `R2754`/`R2755` (`7R50||7R50`) |
| `TP2726` / `TP2727` | `TP2725` / `TP2728` | Under `J2703` ↔ `J2701` |

---

## 4. Non-Negotiable Safety Rules

Always enforce these when guiding a user:
1. **Battery UNPLUGGED** for every Continuity (`•)))`), Resistance (`Ω`), and Diode (`▶|`) test.
2. **DC Volts (`V⎓`) ONLY** when the battery is connected (confirm `DC ⎓`, not `AC ~`).
3. **Never** suggest bypassing cliff detection or jumpering sensor phototransistor signals to `3.3 V`/`GND`.
4. **Never** attach a `3.3 V` USB logic analyzer to cliff IR emitter pins (`14–16.3 V`).
5. **Never** attempt MCU unlock, mass erase, or reflashing on `U2001` (`GD32F303VET6`).
6. Before powering on after any jumper-wire repair, require a **battery-off continuity check** confirming `< 1 Ω` across the jumper and `OL` to every adjacent pin and `GND`.

---

## 5. Diagnostic Triage Flow for a New User

1. **Ask for symptoms + phone camera IR check:** Which of the 6 IR emitters glow (3 Left, 3 Right)? Are there any other errors (e.g., dust bin, wheel, bumper)?
2. **If an entire side (all 3 emitters) is dark:** Run **`T1` → `T2` → `T3` → `T4` → `T5`** (all battery-off!) to pinpoint the exact open hop or dead LED. Always compare any ambiguous reading against the working opposite side!
3. **If only 1 emitter is dark while the other 2 on the same side glow:** That is **not** a series-chain open — check for a shorted LED, physical obstruction, or phototransistor (`Pin 2` / `Pin 6`, `3.3 V` pull-up) fault instead.
4. **If all 6 IR emitters glow but cliff error persists:** Check the `3.3 V` phototransistor pull-ups (`J2704-2`, `J2703-2`, `J2703-6`, `J2702-2`, `J2701-2`, `J2701-6`) and `U2701` (`SGM8544` quad op-amp).
5. **If dust bin error appears:** Run **`T8`** on `J2301` / `PN 1371624`.
