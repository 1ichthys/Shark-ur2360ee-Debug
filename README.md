# Shark UR2360EE Repair Workbench

## Why I built this

My Shark kept reporting a cliff. All three infrared emitters on the left were dark, while the right side worked. The three LEDs share one circuit, so a single corroded connection under `J2703` had knocked out all three.

I built this workbench to make that kind of fault easier to trace. You can search **874 components** on actual board photos, compare the two sides, and log meter readings as you go. [See how I fixed mine](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/How-I-Fixed-Mine).

![2D board map with the probe plan and component readings alongside the board photo](docs/reference/photos/2D.jpg)

## Installation

**New to the workbench? Start with Adom Hydrogen.** It manages the workspace tools for you. For the 2D workbench alone, Python and a browser are enough. Choose one setup below, or see the **[Install Paths Wiki](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/Install-Paths)** for full details (permissions, custom ports, AI assistants, and rebuilding the 3D model).

> [!IMPORTANT]
> **Windows, macOS, and Linux all use port 8842.** Both options open at [http://localhost:8842/](http://localhost:8842/). Leave the terminal open while you work. Press **Ctrl+C** to stop.

### Option 1 — Adom Hydrogen (recommended for beginners)

![Interactive 3D guide showing both probe locations and the meter settings for a selected test](docs/reference/photos/3D.jpg)

1. Install [Adom Hydrogen](https://adom.inc), sign in, and complete [workspace setup](https://wiki.adom.inc). Hydrogen uses a local Linux workspace and may request administrator or desktop permissions.
2. Check that `adom/adom-3d-viewer` is installed in the workspace. It’s the only Adom plugin the live 3D guide needs.
3. Run these commands in the **Hydrogen workspace terminal**.

   ```bash
   git clone https://github.com/1ichthys/Shark-ur2360ee-Debug.git
   cd Shark-ur2360ee-Debug
   python3 board-model/server.py
   ```

4. Open **[the 3D probe guide](http://localhost:8842/3d)** or [the 2D workbench](http://localhost:8842/). Both work in a regular browser without `adom-cli`.

### Option 2 — Standalone

You need [Python 3.8+](https://www.python.org/downloads/) and a browser. The 2D workbench needs no Adom plugins or extra Python packages.

1. Select **Code → Download ZIP** on GitHub and extract the archive.
2. Open a terminal in the extracted folder containing `board-model`.
3. Run **one** command for your operating system.

**Windows**

```powershell
python board-model\server.py
```

**macOS or Linux**

```bash
python3 board-model/server.py
```

Open **[the 2D workbench](http://localhost:8842/)**. To explore the [3D model](board-model/assets/shark_board_3d.glb) separately, open the GLB file in Blender or another GLB viewer.

## Troubleshooting

If the page won’t open, check that the server is still running and that you opened [http://localhost:8842/](http://localhost:8842/). For Python errors, port conflicts, or a missing 3D view, see the **[Troubleshooting Wiki](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/Troubleshooting)**.

Before probing the board, read the [repair manual and safety precautions](docs/troubleshooting-guide.md).

## Wiki

- **[Wiki Home](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki)** — Overview and links to all documentation
- **[Install Paths](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/Install-Paths)** — Adom Hydrogen vs. Standalone setup, custom ports, GLB rebuilds, and AI assistant usage
- **[Troubleshooting](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/Troubleshooting)** — Python errors, port conflicts, missing 3D view, board safety rules, and `T1`–`T8` quick triage
- **[How I Fixed Mine](https://github.com/1ichthys/Shark-ur2360ee-Debug/wiki/How-I-Fixed-Mine)** — Illustrated walkthrough of the solved `J2703` Pin 8 corroded-via and Dust Cup Hall repair
