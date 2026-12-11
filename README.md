# Shark UR2360EE — Motherboard Reverse-Engineering & Interactive Repair Workbench

An open-source hardware diagnostic kit, 874-component interactive 2D/3D PCB model, and AI-assisted troubleshooting guide for the **Shark Ninja UR2360EE / Matrix / Lidar Matrix Pro** robot vacuum motherboard (`SNLDAREZPLM021.PCBDOC Genbyte 2023-1-5(07)` / `Shark_2023_360Lidar Pro_EBOM_V2`).

Originally built to diagnose and permanently repair a **false cliff-sensor / dark left-side IR emitter fault** (caused by a single liquid-corroded via barrel breaking the 3-LED series string) and a **false dust-bin error** — then cleaned up and reset so anyone can debug their own Shark UR2360EE with or without an AI assistant.

---

## What You Need to View & Install

Choose **Option 1 (Standalone)** if you just want to debug your Shark UR2360EE with zero extra software or system permissions. Choose **Option 2 (Adom Hydrogen)** only if you want the live `/3d` browser probe overlay or want a full AI hardware workspace to reverse-engineer a *different* board.

| Feature | Option 1: Standalone *(Recommended)* | Option 2: Adom Hydrogen *(Optional)* |
|---|---|---|
| **Software required** | **Python 3.8+** & any web browser *(Git optional — ZIP download works)* | **[Adom Hydrogen](https://adom.inc)** desktop app + free/signed-in Adom account |
| **Packages / build tools** | **None** (Python standard library only; no `pip`, no Node.js, no Docker) | Managed automatically inside Hydrogen's local Linux VM (WSL2 / Lima) |
| **Computer permissions required** | **None** (runs locally on `localhost:8842`, 100% offline, no admin/privacy prompts) | **Yes — see disclosure below** (local VM runtime + optional macOS Screen Recording / Accessibility / Automation & desktop bridge permissions) |
| **2D Board Workbench & Probe Logger (`/`)** | Included (all 874 parts, Top/Bottom/Backlit/X-Ray/Loupe views, `T1`–`T8`) | Included |
| **3D Board Model (`shark_board_3d.glb`)** | Included — open in macOS Quick Look, Windows 3D Viewer, Blender, or any web glTF viewer | Included + live interactive `/3d` Babylon probe overlay |
| **AI Debugging Agent** | Works with any AI tool (Claude Code, Codex, Cursor, ChatGPT, etc.) via `AGENT_GUIDE.md` | Built-in AI agents + PCB/CAD bridges (KiCad, Fusion 360, etc.) |

---

## Option 1: Standalone Install (No Adom Hydrogen Required)

Works out of the box on **macOS, Windows, and Linux** — completely offline, with no special permissions.

### 1. Download the project
With Git:
```bash
git clone https://github.com/1ichthys/Shark-ur2360ee-Debug.git
cd Shark-ur2360ee-Debug
```
Or without Git: click **Code → Download ZIP** on GitHub, unzip it, and open a terminal inside the folder.

### 2. Run the local workbench server

**macOS / Linux:**
```bash
python3 board-model/server.py
```

**Windows (PowerShell / Command Prompt):**
```powershell
python board-model\server.py
```

You should see: `Shark UR2360EE 2D Board Model serving on http://0.0.0.0:8842/`
*(Optional: set `PORT=9000` if port `8842` is already in use. Press `Ctrl+C` to stop.)*

### 3. Open in your browser
- **2D PCB Workbench & Guided Probe Logger:** `http://localhost:8842/`
- **3D PCB Model:** double-click or open `board-model/assets/shark_board_3d.glb` in **macOS Quick Look**, **Windows 3D Viewer**, **Blender**, or any browser glTF viewer.
- *(Optional — only if you edit `board_data.json` and want to regenerate `shark_board_3d.glb` from scratch:)*
  ```bash
  pip install numpy pillow mapbox-earcut
  python3 board-model/build_3d_glb.py
  ```

---

## Option 2: Adom Hydrogen Install (Optional — For Live `/3d` Viewer or Debugging Other Boards)

This project was originally reverse-engineered and built inside **[Adom Hydrogen](https://adom.inc)** (docs & packages at [wiki.adom.inc](https://wiki.adom.inc)). If you want the live `/3d` interactive Babylon probe viewer or want to reverse-engineer and debug a **different** robot vacuum or PCB from photos with AI hardware tooling:

> **Heads-up on computer permissions (read before installing):**
> Unlike the standalone Python server above, **Adom Hydrogen** installs a full local Linux workspace and desktop bridge (**Adom Bridge**), which requires elevated OS setup and permissions that some users prefer not to grant on a personal machine:
> - **Local VM / Container Runtime:** Sets up **WSL2** on Windows or a local Linux VM (**Lima**) on macOS.
> - **OS Privacy & Desktop Permissions (granted to Adom Bridge during setup if you enable desktop features):** On **macOS**, *Screen Recording*, *Accessibility*, and *Automation* in *System Settings → Privacy & Security*; on **Windows/macOS**, desktop bridge capabilities for screenshots, file transfer, shell execution, and controlling local CAD apps (KiCad / Fusion 360).
> - **Account Sign-In:** Requires an Adom account (plus an AI provider sign-in if using built-in AI agents).
>
> If you only want to repair a Shark UR2360EE — or aren't comfortable granting those permissions — **skip Adom Hydrogen and use Option 1 above.**

### Steps if you choose Adom Hydrogen
1. Download and install **Adom Hydrogen** from the official website: **[https://adom.inc](https://adom.inc)**.
2. Complete first-run workspace setup and clone this repo into your workspace (`git clone https://github.com/1ichthys/Shark-ur2360ee-Debug.git`).
3. Start the server inside the Hydrogen workspace terminal:
   ```bash
   python3 board-model/server.py
   ```
4. Open `http://localhost:8842/` (2D Workbench) or `http://localhost:8842/3d` (interactive 3D Probe Guide — automatically detects Hydrogen's bundled Babylon 3D viewer).
5. Ask your workspace AI to read **`AGENT_GUIDE.md`** (or use it as a template to map and debug a different board).

---

## Debugging Your Vacuum with Any AI Agent

You do **not** need Adom Hydrogen to debug with AI — this repository works with **any** AI coding/debugging assistant (Claude Code, Codex, Cursor, Windsurf, ChatGPT, Antigravity, etc.):

1. Open the cloned folder in your AI tool and tell it: **"Read `AGENT_GUIDE.md` and help me troubleshoot my Shark UR2360EE."**
2. Log your own measurements into the fresh **`board-model/test_log.json`** (already reset to blank) via the 2D workbench UI or directly in chat.
3. The author's original **solved repair readings** are archived in **`docs/case-study-solved-example.md`**, **`reference/case-study-test-log.json`**, and **`reference/case-study-readings.xlsx`** strictly as a **reference baseline** so you and your agent can compare known-good vs. known-fault readings.

---

## Key Circuit Findings (At a Glance)

### 1. Cliff & Wall IR Emitters Are Wired in **Two Mirrored 3-LED Series Strings**
- **Phone camera test:** Point a smartphone camera at the cliff and wall IR LEDs while powered on. If **all 3 sensors on one side are completely dark** (front cliff, side cliff, and wall IR), a **single open break anywhere in that side's series chain** — a corroded via, broken trace, or one burned-out LED — shuts off all three simultaneously.
- **`Q2702` (Left) and `Q2705` (Right)** are **SOT-89 NPN low-side constant-current sinks (~173 mA)** paired with `Q2704`/`Q2706` (`2X` = MMBT4401) and parallel `7R50 || 7R50 = 3.75 Ω` sense resistors (`~3.5 Ω` measured).
- **Important symmetry trap:** The Left and Right chains run in **opposite connector order**:
  - **Right (Good reference):** `+VBAT → J2701-8 → [Right Wall IR] → J2701-7↔J2701-4 → [Right Side Cliff] → J2701-3↔J2702-4 → [Right Front Cliff] → J2702-3 → Q2705 Tab (~12.2 V powered)`
  - **Left (Common corrosion side):** `+VBAT → J2704-4 → [Left Front Cliff] → J2704-3↔J2703-8 → [Left Wall IR] → J2703-7↔J2703-4 → [Left Side Cliff] → J2703-3 → Q2702 Tab (~12.2 V when healthy)`

### 2. Dust Bin Error (`Dust Cup Hall PCB`, `PN: 1371624`, `J2301`)
- The dust bin is detected magnetically by a 3-wire Hall-effect sensor (`VCC`, `VOUT`, `GND` on `J2301`).
- With battery in and robot on (`DC Volts V⎓`), `VCC ≈ 5.1 V` and `VOUT ≈ 5.1 V`, snapping sharply to `~0 V` when a magnet touches `U1B`. If it toggles with a loose magnet, the electronics are healthy — check Hall PCB pocket seating/orientation and the magnet inside the dust bin before reassembling.

---

## Repository Layout

| Path | Purpose |
|---|---|
| [`AGENT_GUIDE.md`](AGENT_GUIDE.md) | Playbook & gotchas for AI agents assisting a user with their own Shark UR2360EE |
| [`docs/troubleshooting-guide.md`](docs/troubleshooting-guide.md) | Complete hardware manual: safety rules, schematics, component map, `T1`–`T8` probe plan, repair steps |
| [`docs/case-study-solved-example.md`](docs/case-study-solved-example.md) | Reference solved repair walkthrough (dead via under `J2703` Pin 8 + Hall sensor reseat) |
| [`reference/case-study-test-log.json`](reference/case-study-test-log.json) | Machine-readable solved test log (reference baseline for AI & human comparison) |
| [`reference/case-study-readings.xlsx`](reference/case-study-readings.xlsx) | Full Session 1 & 2 connector voltage/ohms spreadsheet (reference baseline) |
| [`reference/photos/`](reference/photos/) | Curated close-up photos of connectors, wall IR PCBs, MCU, and Dust Cup Hall PCB |
| [`board-model/`](board-model/) | Interactive 2D/3D workbench (`server.py`, `index.html`, `viewer_3d.html`, `board_data.json`, `assets/shark_board_3d.glb`, fresh `test_log.json`) |

---

## Safety Notice
- **Always unplug the battery** before measuring resistance (`Ω`), continuity (`•)))`), or diode drop (`▶|`).
- **Use DC Volts (`V⎓`) only** on a powered board.
- **Never bypass cliff sensors** — repair the hardware so fall/stair protection works safely.
- **Do not** connect a 3.3 V logic analyzer directly to the cliff IR emitter pins (they run near `14–16.3 V`).
