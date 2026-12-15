README
Shark UR2360EE Repair Workbench

Why I built this

My Shark kept reporting a cliff. All three infrared emitters on the left were dark, while the right side worked. The three LEDs share one circuit, so a single corroded connection under J2703 had knocked out all three.

I built this workbench to make that kind of fault easier to trace. You can search 874 components on actual board photos, compare the two sides, and log meter readings as you go. See how I fixed it.

Installation

New to the workbench? Start with Adom Hydrogen. It installs the tools you need in its workspace and includes the interactive 3D probe guide. Choose standalone if you prefer to use your own Python installation. You only need one option.

Important
Windows, macOS, and Linux all use port 8842. Both options open at http://localhost:8842/. Leave the terminal open while you work. Press Ctrl+C to stop.

Option 1 — Adom Hydrogen (recommended for beginners)

Install Adom Hydrogen, sign in, and complete workspace setup. Hydrogen uses a local Linux workspace and may request administrator or desktop permissions.
Run these commands in the Hydrogen workspace terminal on any supported host.
git clone https://github.com/1ichthys/Shark-ur2360ee-Debug.git
cd Shark-ur2360ee-Debug
python3 board-model/server.py
Open the 3D probe guide or the 2D workbench. Only the URL path changes.
Option 2 — Standalone

You need Python 3.8+ and a browser. No extra packages or account are required to run the workbench.

Select Code → Download ZIP on GitHub and extract the archive.
Open a terminal in the extracted folder containing board-model.
Run one command for your operating system.
Windows

python board-model\server.py
macOS or Linux

python3 board-model/server.py
Open the 2D workbench. To explore the 3D model separately, open the GLB file in Blender or another GLB viewer.

Troubleshooting

If the page won’t open, check that the server is still running and that you opened http://localhost:8842/. For Python errors, port conflicts, or a missing 3D view, see the Troubleshooting Wiki.

Before probing the board, read the repair manual and safety precautions.
