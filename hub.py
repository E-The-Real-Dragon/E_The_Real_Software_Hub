#!/usr/bin/env python3
"""E_The_Real Software Hub — install deps, download programs, test, and run."""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import webbrowser
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import tkinter as tk
from tkinter import messagebox, ttk

APP_DIR = Path(__file__).resolve().parent
CATALOG_PATH = APP_DIR / "catalog.json"
DESKTOP = Path.home() / "Desktop"
UA = "E_The_Real_Software_Hub/1.0"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Extra CREATE_NEW_CONSOLE so launched apps get their own window
CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)


def load_catalog() -> dict:
    with CATALOG_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def which(name: str) -> Optional[str]:
    return shutil.which(name)


def install_root(catalog: dict) -> Path:
    return DESKTOP / catalog.get("install_folder_name", "E_The_Real_Software")


def program_dir(catalog: dict, prog: dict) -> Path:
    return install_root(catalog) / prog["folder"]


def github_zip_urls(owner: str, repo: str) -> list[str]:
    return [
        f"https://github.com/{owner}/{repo}/archive/refs/heads/main.zip",
        f"https://github.com/{owner}/{repo}/archive/refs/heads/master.zip",
        f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/main",
    ]


class Hub(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.catalog = load_catalog()
        self.owner = self.catalog["owner"]
        self.root_dir = install_root(self.catalog)
        self.log_q: queue.Queue[str] = queue.Queue()
        self.busy = False
        self.selected_prog: Optional[dict] = None

        self.title("E_The_Real Software Hub")
        self.geometry("1100x740")
        self.minsize(900, 600)
        try:
            self.tk.call("tk", "scaling", 1.15)
        except tk.TclError:
            pass

        self._build()
        self.after(80, self._drain_log)
        self.after(200, self.refresh_status)

    # ----- UI -----

    def _build(self) -> None:
        pad = {"padx": 8, "pady": 4}

        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Label(
            top,
            text="E_The_Real Software Hub",
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left")
        ttk.Label(top, text="one-click install · download · test · run").pack(
            side="left", padx=12
        )

        path_row = ttk.Frame(self)
        path_row.pack(fill="x", **pad)
        ttk.Label(path_row, text="Programs folder:").pack(side="left")
        self.path_var = tk.StringVar(value=str(self.root_dir))
        ttk.Entry(path_row, textvariable=self.path_var, state="readonly").pack(
            side="left", fill="x", expand=True, padx=6
        )
        ttk.Button(path_row, text="Open folder", command=self.open_install_folder).pack(
            side="left"
        )

        actions = ttk.Frame(self)
        actions.pack(fill="x", **pad)
        ttk.Button(
            actions, text="1. Install ALL Python packages", command=self.install_all_packages
        ).pack(side="left", padx=3)
        ttk.Button(
            actions, text="2. Download / update ALL programs", command=self.download_all
        ).pack(side="left", padx=3)
        ttk.Button(actions, text="3. Run ALL tests", command=self.test_all).pack(
            side="left", padx=3
        )
        ttk.Button(actions, text="Check this PC", command=self.check_pc).pack(
            side="left", padx=3
        )

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=4)

        self.tab_programs = ttk.Frame(nb)
        self.tab_packages = ttk.Frame(nb)
        self.tab_ps = ttk.Frame(nb)
        nb.add(self.tab_programs, text="Programs")
        nb.add(self.tab_packages, text="Python packages")
        nb.add(self.tab_ps, text="PowerShell / system")

        self._build_programs(self.tab_programs)
        self._build_packages(self.tab_packages)
        self._build_ps(self.tab_ps)

        log_frame = ttk.LabelFrame(self, text="Log")
        log_frame.pack(fill="both", expand=False, padx=8, pady=(0, 8))
        log_btns = ttk.Frame(log_frame)
        log_btns.pack(fill="x")
        ttk.Button(log_btns, text="Clear log", command=self.clear_log).pack(
            side="right", padx=4, pady=2
        )
        self.log_text = tk.Text(log_frame, height=12, wrap="word", font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w").pack(
            fill="x", side="bottom"
        )

        self.log(
            "Hub started. Python "
            + sys.version.split()[0]
            + "  |  "
            + str(APP_DIR)
        )
        self.log("Click the numbered buttons at the top, or pick a program and use Get / Test / Run.")

    def _build_programs(self, parent: ttk.Frame) -> None:
        hint = ttk.Label(
            parent,
            text="Select a row, then use the buttons. Get = download from GitHub. Test = smoke check. Run = start the app.",
        )
        hint.pack(anchor="w", padx=6, pady=4)

        cols = ("name", "kind", "purpose", "deps", "status")
        self.prog_tree = ttk.Treeview(parent, columns=cols, show="headings", height=10)
        self.prog_tree.heading("name", text="Program")
        self.prog_tree.heading("kind", text="Type")
        self.prog_tree.heading("purpose", text="What it is for")
        self.prog_tree.heading("deps", text="Dependencies")
        self.prog_tree.heading("status", text="On this PC")
        self.prog_tree.column("name", width=180, stretch=False)
        self.prog_tree.column("kind", width=80, stretch=False)
        self.prog_tree.column("purpose", width=280)
        self.prog_tree.column("deps", width=320)
        self.prog_tree.column("status", width=160, stretch=False)
        yscroll = ttk.Scrollbar(parent, orient="vertical", command=self.prog_tree.yview)
        self.prog_tree.configure(yscrollcommand=yscroll.set)
        self.prog_tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=4)
        yscroll.pack(side="left", fill="y", pady=4)

        btns = ttk.Frame(parent)
        btns.pack(side="left", fill="y", padx=8, pady=4)
        for label, cmd in (
            ("Get / update", self.get_selected),
            ("Install this app's packages", self.install_selected_packages),
            ("Test", self.test_selected),
            ("Run", self.run_selected),
            ("Run PowerShell script", self.run_selected_ps),
            ("Open folder", self.open_selected_folder),
            ("Open GitHub", self.open_selected_github),
        ):
            ttk.Button(btns, text=label, command=cmd).pack(fill="x", pady=3)

        self.prog_tree.bind("<<TreeviewSelect>>", self._on_prog_select)
        self._fill_programs()

    def _fill_programs(self) -> None:
        tree = self.prog_tree
        tree.delete(*tree.get_children())
        for prog in self.catalog["programs"]:
            deps = "  ·  ".join(prog.get("deps") or [])
            tree.insert(
                "",
                "end",
                iid=prog["id"],
                values=(
                    prog["name"],
                    prog.get("kind", ""),
                    prog.get("purpose", ""),
                    deps,
                    "…",
                ),
            )

    def _build_packages(self, parent: ttk.Frame) -> None:
        hint = ttk.Label(
            parent,
            text="Every pip package the public E_The_Real apps need, and what each one is for.",
        )
        hint.pack(anchor="w", padx=6, pady=4)

        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True, padx=6, pady=4)
        cols = ("pip", "purpose", "status")
        self.pkg_tree = ttk.Treeview(wrap, columns=cols, show="headings", height=14)
        self.pkg_tree.heading("pip", text="Package")
        self.pkg_tree.heading("purpose", text="What it is for")
        self.pkg_tree.heading("status", text="Installed?")
        self.pkg_tree.column("pip", width=280, stretch=False)
        self.pkg_tree.column("purpose", width=520)
        self.pkg_tree.column("status", width=140, stretch=False)
        yscroll = ttk.Scrollbar(wrap, orient="vertical", command=self.pkg_tree.yview)
        self.pkg_tree.configure(yscrollcommand=yscroll.set)
        self.pkg_tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

        row = ttk.Frame(parent)
        row.pack(fill="x", padx=6, pady=4)
        ttk.Button(row, text="Refresh installed list", command=self.refresh_status).pack(
            side="left", padx=3
        )
        ttk.Button(row, text="Install ALL packages", command=self.install_all_packages).pack(
            side="left", padx=3
        )

        self._fill_packages()

    def _fill_packages(self) -> None:
        tree = self.pkg_tree
        tree.delete(*tree.get_children())
        for i, pkg in enumerate(self.catalog["packages"]):
            tree.insert(
                "",
                "end",
                iid=f"pkg-{i}",
                values=(pkg["pip"], pkg.get("for", ""), "…"),
            )

    def _build_ps(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            text="One-click Windows setup. These run as Current User (no admin unless winget asks).",
        ).pack(anchor="w", padx=8, pady=6)

        for item in self.catalog["system"]:
            box = ttk.LabelFrame(parent, text=item["name"])
            box.pack(fill="x", padx=8, pady=6)
            ttk.Label(box, text=item.get("purpose", ""), wraplength=900).pack(
                anchor="w", padx=8, pady=4
            )
            row = ttk.Frame(box)
            row.pack(fill="x", padx=8, pady=4)
            if item["kind"] == "winget":
                ttk.Button(
                    row,
                    text=f"Install {item['name']} (winget)",
                    command=lambda it=item: self.run_job(
                        f"install-{it['id']}", lambda: self._winget_install(it)
                    ),
                ).pack(side="left", padx=3)
                ttk.Button(
                    row,
                    text="Check",
                    command=lambda it=item: self.run_job(
                        f"check-{it['id']}", lambda: self._check_cmd(it.get("check", ""))
                    ),
                ).pack(side="left", padx=3)
            elif item["kind"] == "powershell":
                ttk.Button(
                    row,
                    text="Run this PowerShell",
                    command=lambda it=item: self.run_job(
                        f"ps-{it['id']}", lambda: self._run_powershell(it.get("script", ""))
                    ),
                ).pack(side="left", padx=3)

        box = ttk.LabelFrame(parent, text="Roblox Studio Transfer — Install-Rojo-Fix.ps1")
        box.pack(fill="x", padx=8, pady=6)
        ttk.Label(
            box,
            text="Downloads after you Get the Roblox Studio Transfer program. Installs / repairs Rojo for Studio.",
            wraplength=900,
        ).pack(anchor="w", padx=8, pady=4)
        ttk.Button(box, text="Run Install-Rojo-Fix.ps1", command=self.run_rojo_fix).pack(
            anchor="w", padx=8, pady=4
        )

        box = ttk.LabelFrame(parent, text="ConsoleCapture (Chrome extension)")
        box.pack(fill="x", padx=8, pady=6)
        ttk.Label(
            box,
            text="After Download, Chrome → chrome://extensions → Developer mode → Load unpacked → pick the ConsoleCapture folder.",
            wraplength=900,
        ).pack(anchor="w", padx=8, pady=4)
        ttk.Button(
            box, text="Open chrome://extensions", command=self.open_chrome_extensions
        ).pack(anchor="w", padx=8, pady=4)

    # ----- helpers -----

    def log(self, msg: str) -> None:
        self.log_q.put(msg)

    def _drain_log(self) -> None:
        try:
            while True:
                msg = self.log_q.get_nowait()
                self.log_text.insert("end", msg.rstrip() + "\n")
                self.log_text.see("end")
        except queue.Empty:
            pass
        self.after(80, self._drain_log)

    def clear_log(self) -> None:
        self.log_text.delete("1.0", "end")

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def run_job(self, name: str, fn: Callable[[], None]) -> None:
        if self.busy:
            messagebox.showinfo("Busy", "Wait for the current job to finish.")
            return
        self.busy = True
        self.set_status(f"Running: {name}…")

        def wrap() -> None:
            try:
                fn()
            except Exception as exc:
                self.log(f"ERROR ({name}): {exc}")
            finally:
                self.busy = False
                self.after(0, lambda: self.set_status("Ready."))
                self.after(0, self.refresh_status)

        threading.Thread(target=wrap, daemon=True).start()

    def _on_prog_select(self, _evt=None) -> None:
        sel = self.prog_tree.selection()
        if not sel:
            self.selected_prog = None
            return
        pid = sel[0]
        self.selected_prog = next(
            (p for p in self.catalog["programs"] if p["id"] == pid), None
        )

    def _selected(self) -> Optional[dict]:
        self._on_prog_select()
        if self.selected_prog is None:
            messagebox.showinfo("Pick a program", "Click a program in the list first.")
        return self.selected_prog

    # ----- jobs -----

    def check_pc(self) -> None:
        self.run_job("check-pc", self._check_pc)

    def _check_pc(self) -> None:
        self.log("=== Check this PC ===")
        py = sys.executable
        self.log(f"Python: {sys.version.split()[0]}  ({py})")
        self._run_captured([py, "-m", "pip", "--version"])
        git = which("git")
        self.log("Git: " + (git or "not found (optional — hub downloads zip files without Git)"))
        winget = which("winget")
        self.log("winget: " + (winget or "not found"))
        chrome = self._chrome_path()
        self.log("Chrome: " + (chrome or "not found"))
        self.log("Install folder: " + str(self.root_dir))
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self._refresh_packages_locked()
        self._refresh_programs_locked()
        self.log("=== Check done ===")

    def install_all_packages(self) -> None:
        self.run_job("install-all-packages", self._install_all_packages)

    def _install_all_packages(self) -> None:
        pkgs = [p["pip"] for p in self.catalog["packages"]]
        self.log("=== Installing ALL Python packages ===")
        self._pip_install(pkgs)
        self.log("=== Package install done ===")

    def install_selected_packages(self) -> None:
        prog = self._selected()
        if not prog:
            return
        pkgs = list(prog.get("pip") or [])
        if not pkgs:
            self.log(f"{prog['name']}: no extra pip packages.")
            return
        self.run_job(
            f"pip-{prog['id']}", lambda: self._pip_install(pkgs)
        )

    def _pip_install(self, pkgs: list[str]) -> None:
        py = sys.executable
        self.log("Upgrading pip…")
        self._run_captured([py, "-m", "pip", "install", "--upgrade", "pip"])
        cmd = [py, "-m", "pip", "install", "--upgrade", *pkgs]
        self.log("pip install " + " ".join(pkgs))
        code = self._run_captured(cmd)
        if code != 0:
            self.log("pip finished with errors. Scroll the log.")
        else:
            self.log("pip OK.")

    def download_all(self) -> None:
        self.run_job("download-all", self._download_all)

    def _download_all(self) -> None:
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.log(f"=== Download ALL → {self.root_dir} ===")
        for prog in self.catalog["programs"]:
            self._download_one(prog)
        self.log("=== Download ALL done ===")
        self.log("Next: Run ALL tests, or pick a program and click Run.")

    def get_selected(self) -> None:
        prog = self._selected()
        if not prog:
            return
        self.run_job(f"get-{prog['id']}", lambda: self._download_one(prog))

    def _download_one(self, prog: dict) -> None:
        repo = prog["repo"]
        dest = program_dir(self.catalog, prog)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.log(f"-- {prog['name']}  ({repo})")
        last_err: Optional[str] = None
        data = None
        for url in github_zip_urls(self.owner, repo):
            self.log(f"  GET {url}")
            try:
                req = Request(url, headers={"User-Agent": UA})
                with urlopen(req, timeout=90) as resp:
                    data = resp.read()
                self.log(f"  downloaded {len(data)} bytes")
                break
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                last_err = str(exc)
                self.log(f"  failed: {exc}")
        if data is None:
            self.log(f"  SKIP {repo}: {last_err}")
            return
        self._extract_github_zip(data, dest)
        self.log(f"  extracted → {dest}")

    def _extract_github_zip(self, data: bytes, dest: Path) -> None:
        tmp_parent = dest.parent
        tmp_parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(BytesIO(data)) as zf:
            names = zf.namelist()
            if not names:
                raise RuntimeError("empty zip")
            top = names[0].split("/")[0]
            # extract to sibling temp then swap
            staging = tmp_parent / (dest.name + ".__staging")
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            zf.extractall(staging)
            inner = staging / top
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            if inner.exists() and inner.is_dir():
                inner.rename(dest)
                shutil.rmtree(staging, ignore_errors=True)
            else:
                staging.rename(dest)

    def test_all(self) -> None:
        self.run_job("test-all", self._test_all)

    def _test_all(self) -> None:
        self.log("=== Run ALL tests ===")
        failed = []
        for prog in self.catalog["programs"]:
            ok, detail = self._test_one(prog)
            if not ok:
                failed.append(f"{prog['name']}: {detail}")
        if failed:
            self.log("SOME TESTS FAILED:")
            for line in failed:
                self.log("  - " + line)
        else:
            self.log("All tests that could run passed.")
        self.log("=== Tests done ===")

    def test_selected(self) -> None:
        prog = self._selected()
        if not prog:
            return
        self.run_job(f"test-{prog['id']}", lambda: self._test_one(prog))

    def _test_one(self, prog: dict) -> tuple[bool, str]:
        dest = program_dir(self.catalog, prog)
        name = prog["name"]
        kind = prog.get("kind")
        self.log(f"-- TEST {name}")
        if not dest.is_dir():
            msg = "not downloaded yet (click Get / update)"
            self.log("  " + msg)
            return False, msg
        if kind == "chrome":
            man = dest / "manifest.json"
            if man.is_file():
                self.log("  OK  manifest.json present — load unpacked in Chrome")
                return True, "manifest ok"
            self.log("  FAIL  no manifest.json")
            return False, "no manifest.json"
        if kind == "powershell":
            bat = dest / (prog.get("run_bat") or "")
            ps1 = dest / (prog.get("ps1") or "")
            ok = bat.is_file() or ps1.is_file()
            msg = "script files present" if ok else "missing .bat / .ps1"
            self.log("  " + ("OK  " if ok else "FAIL  ") + msg)
            return ok, msg
        test = prog.get("test")
        if not test:
            self.log("  skip (no automated test)")
            return True, "no test"
        cmd = self._resolve_cmd(list(test))
        code = self._run_captured(cmd, cwd=dest, timeout=180)
        if code == 0:
            self.log(f"  OK  {name}")
            return True, "ok"
        self.log(f"  FAIL  {name} (exit {code})")
        return False, f"exit {code}"

    def run_selected(self) -> None:
        prog = self._selected()
        if not prog:
            return
        dest = program_dir(self.catalog, prog)
        if not dest.is_dir():
            messagebox.showinfo(
                "Not downloaded",
                f"{prog['name']} is not on this PC yet.\nClick Get / update first.",
            )
            return
        kind = prog.get("kind")
        if kind == "chrome":
            self._open_path(dest)
            messagebox.showinfo(
                "ConsoleCapture",
                "Folder opened.\n\nChrome → chrome://extensions\n"
                "Turn on Developer mode\nLoad unpacked → pick this folder.",
            )
            return
        if kind == "powershell":
            bat = dest / (prog.get("run_bat") or "")
            if bat.is_file():
                self.log(f"Starting {bat}")
                subprocess.Popen(
                    ["cmd", "/c", str(bat)],
                    cwd=str(dest),
                    creationflags=CREATE_NEW_CONSOLE,
                )
                return
            messagebox.showinfo("Missing", f"No {prog.get('run_bat')} in {dest}")
            return
        run = prog.get("run")
        if not run:
            messagebox.showinfo("No run command", prog["name"])
            return
        cmd = self._resolve_cmd(list(run))
        self.log(f"RUN {' '.join(cmd)}  (cwd {dest})")
        subprocess.Popen(cmd, cwd=str(dest), creationflags=CREATE_NEW_CONSOLE)

    def run_selected_ps(self) -> None:
        prog = self._selected()
        if not prog:
            return
        ps1_name = prog.get("ps1")
        if not ps1_name:
            messagebox.showinfo(
                "No PowerShell",
                f"{prog['name']} has no .ps1 listed.\nUse the PowerShell / system tab for Python, Git, and script policy.",
            )
            return
        dest = program_dir(self.catalog, prog)
        ps1 = dest / ps1_name
        if not ps1.is_file():
            messagebox.showinfo("Missing", f"Download the program first.\nExpected:\n{ps1}")
            return
        self.run_job(f"ps1-{prog['id']}", lambda: self._run_ps1(ps1, dest))

    def run_rojo_fix(self) -> None:
        prog = next(
            (p for p in self.catalog["programs"] if p["id"] == "studio-transfer"), None
        )
        if not prog:
            return
        dest = program_dir(self.catalog, prog)
        ps1 = dest / (prog.get("ps1") or "Install-Rojo-Fix.ps1")
        if not ps1.is_file():
            messagebox.showinfo(
                "Not downloaded",
                "Get / update Roblox Studio Transfer first (Programs tab).",
            )
            return
        self.run_job("rojo-fix", lambda: self._run_ps1(ps1, dest))

    def open_selected_folder(self) -> None:
        prog = self._selected()
        if not prog:
            return
        dest = program_dir(self.catalog, prog)
        if dest.is_dir():
            self._open_path(dest)
        else:
            messagebox.showinfo("Missing", f"Not downloaded yet:\n{dest}")

    def open_selected_github(self) -> None:
        prog = self._selected()
        if not prog:
            return
        url = f"https://github.com/{self.owner}/{prog['repo']}"
        webbrowser.open(url)

    def open_install_folder(self) -> None:
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self._open_path(self.root_dir)

    def open_chrome_extensions(self) -> None:
        path = self._chrome_path()
        if path:
            subprocess.Popen([path, "chrome://extensions"])
        else:
            webbrowser.open("chrome://extensions")
            messagebox.showinfo(
                "Chrome",
                "Could not find chrome.exe. Open Chrome and go to chrome://extensions",
            )

    def refresh_status(self) -> None:
        threading.Thread(target=self._refresh_all_locked, daemon=True).start()

    def _refresh_all_locked(self) -> None:
        try:
            self._refresh_packages_locked()
            self._refresh_programs_locked()
        except Exception as exc:
            self.log(f"status refresh: {exc}")

    def _refresh_packages_locked(self) -> None:
        installed = self._pip_freeze()
        for i, pkg in enumerate(self.catalog["packages"]):
            name = pkg["pip"].split(">")[0].split("<")[0].split("=")[0].strip().lower()
            key = name.replace("-", "_")
            found = None
            for inst, ver in installed.items():
                if inst == name or inst.replace("-", "_") == key:
                    found = ver
                    break
            text = f"yes  {found}" if found else "no"
            self.after(0, lambda iid=f"pkg-{i}", t=text: self._set_tree(self.pkg_tree, iid, 2, t))

    def _refresh_programs_locked(self) -> None:
        for prog in self.catalog["programs"]:
            dest = program_dir(self.catalog, prog)
            if dest.is_dir() and any(dest.iterdir()):
                text = "downloaded"
            else:
                text = "not downloaded"
            self.after(
                0,
                lambda iid=prog["id"], t=text: self._set_tree(self.prog_tree, iid, 4, t),
            )

    def _set_tree(self, tree: ttk.Treeview, iid: str, col: int, text: str) -> None:
        try:
            vals = list(tree.item(iid, "values"))
            if len(vals) <= col:
                return
            vals[col] = text
            tree.item(iid, values=vals)
        except tk.TclError:
            pass

    def _pip_freeze(self) -> dict[str, str]:
        out: dict[str, str] = {}
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "list", "--format=json"],
                capture_output=True,
                text=True,
                timeout=60,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                for item in json.loads(proc.stdout):
                    out[item["name"].lower()] = item.get("version", "")
        except Exception as exc:
            self.log(f"pip list failed: {exc}")
        return out

    def _resolve_cmd(self, cmd: list[str]) -> list[str]:
        if cmd and cmd[0] == "python":
            return [sys.executable, *cmd[1:]]
        return cmd

    def _run_captured(
        self,
        cmd: list[str],
        cwd: Optional[Path] = None,
        timeout: int = 300,
    ) -> int:
        self.log("$ " + " ".join(cmd) + (f"   (cwd {cwd})" if cwd else ""))
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(cwd) if cwd else None,
                capture_output=True,
                text=True,
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired:
            self.log("  TIMEOUT")
            return 124
        except FileNotFoundError as exc:
            self.log(f"  not found: {exc}")
            return 127
        if proc.stdout:
            for line in proc.stdout.splitlines():
                self.log("  " + line)
        if proc.stderr:
            for line in proc.stderr.splitlines()[-40:]:
                self.log("  ! " + line)
        self.log(f"  exit {proc.returncode}")
        return int(proc.returncode)

    def _winget_install(self, item: dict) -> None:
        winget = which("winget")
        if not winget:
            self.log("winget not found. Install App Installer from the Microsoft Store, or install Python/Git by hand.")
            return
        cmd = [
            winget,
            "install",
            "-e",
            "--id",
            item["winget_id"],
            "--accept-package-agreements",
            "--accept-source-agreements",
            "--scope",
            "user",
        ]
        self.log(" ".join(cmd))
        # winget wants a console; use NEW_CONSOLE so the user can see prompts
        proc = subprocess.run(cmd, timeout=600)
        self.log(f"winget exit {proc.returncode}")
        if item.get("check"):
            self._check_cmd(item["check"])

    def _check_cmd(self, name: str) -> None:
        if not name:
            return
        path = which(name)
        self.log(f"{name}: {path or 'NOT on PATH'}")
        if path:
            self._run_captured([path, "--version"])

    def _run_powershell(self, script: str) -> None:
        if not script:
            return
        self._run_ps_text(script)

    def _run_ps1(self, ps1: Path, cwd: Path) -> None:
        self.log(f"PowerShell {ps1}")
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ps1),
        ]
        self._run_captured(cmd, cwd=cwd, timeout=600)

    def _run_ps_text(self, script: str) -> None:
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ]
        self._run_captured(cmd, timeout=120)

    def _chrome_path(self) -> Optional[str]:
        candidates = [
            which("chrome"),
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        ]
        for c in candidates:
            if c and Path(c).is_file():
                return c
        return None

    def _open_path(self, path: Path) -> None:
        os.startfile(str(path))  # type: ignore[attr-defined]


def main() -> int:
    if not CATALOG_PATH.is_file():
        print("Missing catalog.json next to hub.py", file=sys.stderr)
        return 1
    app = Hub()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
