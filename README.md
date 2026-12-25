# E_The_Real Software Hub

One Windows program your family can download so they can **install Python packages**, **download the public E_The_Real apps**, **run PowerShell setup**, and **test / run** everything from a single window.

## For my son (easy path)

1. Open the [latest Release](https://github.com/E-The-Real-Dragon/E_The_Real_Software_Hub/releases/latest).
2. Download **`E_The_Real_Software_Hub-v1.0.1.zip`**.
3. Unzip it onto the **Desktop**. Do not run `START.bat` from inside the zip.
4. Double-click **`START.bat`** and leave the black window open.
   - If Python is missing, it installs **Python 3.12** from python.org.
   - Windows puts an empty `python.exe` on PCs that do not have Python.
     That shortcut is not usable. Running it shows error **9020**
     ("The system cannot execute the specified program").
     `START.bat` ignores it and installs a real Python.
5. In the window, press the three numbered buttons in order:
   1. **Install ALL Python packages**
   2. **Download / update ALL programs**
   3. **Run ALL tests**

Apps land in `Desktop\E_The_Real_Software\`.

Then pick a program and click **Run**.

### Roblox Anti-AFK+

Roblox must be open in **windowed** or **borderless** mode (not exclusive fullscreen).

### ConsoleCapture (Chrome)

After Download: Chrome → `chrome://extensions` → Developer mode → **Load unpacked** → pick the `ConsoleCapture` folder.

## What the GUI shows

| Tab | What you get |
| --- | --- |
| **Programs** | Each app, what it is for, its dependencies, Get / Test / Run, optional PowerShell |
| **Python packages** | Every pip package and **what it is for**, plus installed yes/no |
| **PowerShell / system** | Install Python, install Git, allow local `.ps1` scripts, run `Install-Rojo-Fix.ps1` |

## Requirements

- Windows 10/11
- Internet (GitHub + pip)
- `winget` helps install Python/Git automatically (comes with modern Windows)

The hub itself uses **only the Python standard library** (`tkinter`). No extra pip packages are required to open this window.

## Programs this hub can fetch

Public repos under [E-The-Real-Dragon](https://github.com/E-The-Real-Dragon):

- Roblox Anti-AFK+
- E_The_Real LAN Games
- Video to GIF
- Elizabeth Meal Planner
- Image Text Search
- WikiShelf
- Minecraft Ban Tool
- Roblox Studio Transfer
- ConsoleCapture

## License

[ERSAL-1.0](LICENSE.txt) — source-available, personal use. Official releases only from this GitHub account.
