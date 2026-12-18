"""
ClaudeChanger - local prompt library + Claude account profiles (browser).

Prompts are saved on your PC in ~/.morphy_prompts/prompts.json and are shared
by every profile, so any Claude account sees the same prompts.

Each profile opens claude.ai in its own Brave/Chrome/Edge window with its own saved
login. Sign in ONCE per profile and it stays signed in. Only use accounts you own.

Run:  double-click claude_changer.pyw   (Python 3.8+, no installs, no console window)

Use:
  - Pick a profile (bottom-left), press Open Web, sign in once
  - Open Web also copies your open prompt - paste it with Ctrl+V
  - Double-click a profile (or press Rename) to change its name
  - Double-click a prompt to copy it; drag prompts to reorder
  - Ctrl+N new prompt, Ctrl+S save, Ctrl+F search
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
import uuid
from pathlib import Path
from tkinter import messagebox, simpledialog

DATA_DIR = Path.home() / ".morphy_prompts"
DATA_FILE = DATA_DIR / "prompts.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
PROFILES_DIR = DATA_DIR / "profiles"
CLAUDE_URL = "https://claude.ai/new"

# Claude-style dark palette
BG = "#262624"
SIDEBAR = "#1F1E1D"
BORDER = "#3D3C39"
SELECT = "#363532"
INPUT = "#30302E"
TEXT = "#ECEAE3"
MUTED = "#9A988F"
ACCENT = "#D97757"
ACCENT_HOVER = "#C4643F"
HOVER = "#33322F"
SANS = "Segoe UI"
SERIF = "Georgia"


# ---------- storage (no Tk needed, easy to test) ----------
def _write_json(obj, path):
    """Atomic save: write temp file, then replace. Raises OSError on failure."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def load_prompts(path=DATA_FILE):
    """Return list of prompts. Raises RuntimeError with a clear message on a bad file."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        prompts = data["prompts"]
        for p in prompts:
            p["id"], p["title"], p["text"]  # validate keys
        return prompts
    except Exception as e:
        bad = path.with_name(path.stem + ".broken.json")
        try:
            os.replace(path, bad)
        except OSError:
            bad = path
        raise RuntimeError(
            f"Could not read your prompts file ({e}).\n"
            f"The old file was kept at:\n{bad}\nStarting with an empty list."
        )


def save_prompts(prompts, path=DATA_FILE):
    _write_json({"version": 1, "prompts": prompts}, path)


def load_settings(path=SETTINGS_FILE):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except Exception:
        return {}  # settings are not precious; fall back to defaults


def save_settings(settings, path=SETTINGS_FILE):
    _write_json(settings, path)


def make_title(title, text):
    title = title.strip()
    if title:
        return title
    first = text.strip().splitlines()[0] if text.strip() else ""
    return first[:40] or "Untitled"


def browser_dir(profile):
    """Browser data folder for a profile. None = your normal browser."""
    if profile["id"] == "default":
        return None
    return str(PROFILES_DIR / profile["id"] / "browser")


def find_browser_exe():
    """Find Brave (preferred), Chrome or Edge. Returns a path or None."""
    cands = []
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            cands += [Path(base) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
                      Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe",
                      Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"]
    cands += [Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
              Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
              Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")]
    for c in cands:
        if c.is_file():
            return str(c)
    for name in ("brave", "brave-browser", "chrome", "msedge", "google-chrome",
                 "chromium", "microsoft-edge"):
        w = shutil.which(name)
        if w:
            return w
    return None


def launch_browser(exe, data_dir, url=CLAUDE_URL):
    """Open claude.ai in the profile's own browser window. Raises RuntimeError."""
    if not data_dir:
        import webbrowser
        if not webbrowser.open(url):
            raise RuntimeError("Could not open your default browser.")
        return
    if not exe:
        raise RuntimeError("Brave, Chrome or Edge was not found.\nInstall one of them, then try again.")
    try:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        subprocess.Popen([exe, f"--user-data-dir={data_dir}", "--no-first-run",
                          "--no-default-browser-check", url])
    except OSError as e:
        raise RuntimeError(f"Could not start the browser:\n{e}")


# ---------- UI ----------
def flat_button(parent, text, cmd, primary=False, bg=None, padx=14):
    base = ACCENT if primary else (bg or BG)
    fg = "#FFFFFF" if primary else TEXT
    hover = ACCENT_HOVER if primary else HOVER
    b = tk.Button(parent, text=text, command=cmd, bg=base, fg=fg,
                  activebackground=hover, activeforeground=fg, relief="flat", bd=0,
                  padx=padx, pady=6, font=(SANS, 10), cursor="hand2",
                  highlightthickness=0 if primary else 1, highlightbackground=BORDER)
    b.bind("<Enter>", lambda e: b.config(bg=hover))
    b.bind("<Leave>", lambda e: b.config(bg=base))
    return b


class App:
    def __init__(self, root):
        self.root = root
        root.title("ClaudeChanger")
        root.geometry("960x720")
        root.minsize(720, 600)
        root.configure(bg=BG)

        try:
            self.prompts = load_prompts()
        except RuntimeError as e:
            messagebox.showerror("Prompts file problem", str(e))
            self.prompts = []
        self.settings = load_settings()
        self.profiles = [{"id": "default", "name": self.settings.get("default_name", "Default")}]
        self.profiles += [p for p in self.settings.get("profiles", []) if p.get("id") != "default"]
        self.active = self.settings.get("active_profile", "default")
        if self.active not in [p["id"] for p in self.profiles]:
            self.active = "default"

        self.view = []          # prompt ids shown in the listbox
        self.cur_id = None      # id of prompt open in the editor
        self.drag_from = None

        self._build()
        self._refresh()
        self._refresh_profiles()
        if self.prompts:
            self._open(self.prompts[0]["id"])
        else:
            self.new_prompt()

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind("<Control-n>", lambda e: self.new_prompt())
        root.bind("<Control-s>", lambda e: self.save_current(show=True))
        root.bind("<Control-f>", lambda e: self.search_entry.focus_set())
        self._dark_titlebar()

    def _dark_titlebar(self):
        """Cosmetic only: dark title bar on Windows 10/11. Safe to fail."""
        if not sys.platform.startswith("win"):
            return
        try:
            import ctypes
            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int))
        except Exception:
            pass

    # -- layout
    def _build(self):
        side = tk.Frame(self.root, width=270, bg=SIDEBAR)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(self.root, width=1, bg=BORDER).pack(side="left", fill="y")

        tk.Label(side, text="ClaudeChanger", bg=SIDEBAR, fg=TEXT,
                 font=(SERIF, 17)).pack(anchor="w", padx=16, pady=(16, 10))
        # account profiles at the top
        acc = tk.Frame(side, bg=SIDEBAR)
        acc.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(acc, text="Account profiles", bg=SIDEBAR, fg=MUTED,
                 font=(SANS, 9, "bold")).pack(anchor="w")
        self.plb = tk.Listbox(acc, exportselection=False, activestyle="none", bg=SIDEBAR,
                              fg=TEXT, relief="flat", bd=0, highlightthickness=0,
                              selectbackground=SELECT, selectforeground=TEXT,
                              font=(SANS, 10))
        self.plb.pack(fill="x", pady=(4, 4))
        self.plb.bind("<<ListboxSelect>>", self._on_profile_select)
        self.plb.bind("<Double-Button-1>", lambda e: self.rename_profile())
        self.plb.bind("<Button-3>", self._profile_menu)
        self.plb.bind("<Button-2>", self._profile_menu)
        tk.Label(acc, text="Open Web, sign in once - it stays signed in.\nDouble-click a name to rename.",
                 bg=SIDEBAR, fg=MUTED, font=(SANS, 8), anchor="w",
                 justify="left").pack(fill="x", pady=(0, 6))
        row = tk.Frame(acc, bg=SIDEBAR)
        row.pack(fill="x")
        for text, cmd in (("+ Add", self.add_profile), ("Rename", self.rename_profile),
                          ("Remove", self.remove_profile)):
            flat_button(row, text, cmd, bg=SIDEBAR, padx=8).pack(
                side="left", expand=True, fill="x", padx=(0, 4))
        tk.Frame(acc, height=1, bg=BORDER).pack(fill="x", pady=(10, 0))
        flat_button(side, "+  New prompt", self.new_prompt, primary=True).pack(
            fill="x", padx=14, pady=(10, 0))

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._refresh())
        self.search_entry = tk.Entry(side, textvariable=self.search_var, bg=INPUT, fg=TEXT,
                                     relief="flat", font=(SANS, 10), insertbackground=TEXT,
                                     highlightthickness=1, highlightbackground=BORDER,
                                     highlightcolor=ACCENT)
        self.search_entry.pack(fill="x", padx=14, pady=(12, 2), ipady=5)
        tk.Label(side, text="Search  -  drag to reorder when empty", bg=SIDEBAR,
                 fg=MUTED, font=(SANS, 8)).pack(anchor="w", padx=16)

        tk.Label(side, text="Prompts", bg=SIDEBAR, fg=MUTED,
                 font=(SANS, 9, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        self.lb = tk.Listbox(side, exportselection=False, activestyle="none", bg=SIDEBAR,
                             fg=TEXT, relief="flat", bd=0, highlightthickness=0,
                             selectbackground=SELECT, selectforeground=TEXT,
                             font=(SANS, 10))
        self.lb.pack(fill="both", expand=True, padx=(10, 6), pady=(0, 8))
        self.lb.bind("<<ListboxSelect>>", self._on_select)
        self.lb.bind("<ButtonPress-1>", self._press)
        self.lb.bind("<B1-Motion>", self._drag)
        self.lb.bind("<Double-Button-1>", lambda e: self.copy_current())

        main = tk.Frame(self.root, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=28, pady=20)

        self.title_var = tk.StringVar()
        tk.Entry(main, textvariable=self.title_var, bg=BG, fg=TEXT, relief="flat",
                 font=(SERIF, 20), insertbackground=TEXT,
                 highlightthickness=0).pack(fill="x")

        # bottom bar first, so the editor can never push it off-screen
        bar = tk.Frame(main, bg=BG)
        bar.pack(side="bottom", fill="x")
        flat_button(bar, "Open Web", self.open_web, primary=True).pack(side="left")
        flat_button(bar, "Copy", self.copy_current).pack(side="left", padx=8)
        flat_button(bar, "Save", lambda: self.save_current(show=True)).pack(side="left")
        flat_button(bar, "Delete", self.delete_current).pack(side="left", padx=8)
        self.status = tk.Label(bar, text="", bg=BG, fg=MUTED, font=(SANS, 9), anchor="e")
        self.status.pack(side="right", fill="x", expand=True)

        box = tk.Frame(main, bg=INPUT, highlightthickness=1, highlightbackground=BORDER,
                       highlightcolor=ACCENT)
        box.pack(fill="both", expand=True, pady=(12, 12))
        self.text = tk.Text(box, wrap="word", undo=True, bg=INPUT, fg=TEXT, relief="flat",
                            bd=0, font=(SANS, 11), padx=14, pady=12, height=5,
                            insertbackground=TEXT, highlightthickness=0)
        self.text.pack(fill="both", expand=True)

    # -- helpers
    def _find(self, pid):
        for i, p in enumerate(self.prompts):
            if p["id"] == pid:
                return i
        return None

    def _say(self, msg):
        self.status.config(text=msg)

    def _persist(self):
        try:
            save_prompts(self.prompts)
            return True
        except OSError as e:
            messagebox.showerror("Could not save",
                                 f"Saving to {DATA_FILE} failed:\n{e}")
            return False

    def _save_settings(self):
        self.settings["profiles"] = [p for p in self.profiles if p["id"] != "default"]
        self.settings["default_name"] = self.profiles[0]["name"]
        self.settings["active_profile"] = self.active
        try:
            save_settings(self.settings)
            return True
        except OSError as e:
            messagebox.showerror("Could not save settings", str(e))
            return False

    def _refresh(self, select_id=None):
        q = self.search_var.get().strip().lower()
        self.view = [p["id"] for p in self.prompts
                     if not q or q in p["title"].lower() or q in p["text"].lower()]
        self.lb.delete(0, "end")
        for pid in self.view:
            self.lb.insert("end", "  " + self.prompts[self._find(pid)]["title"])
        sel = select_id or self.cur_id
        if sel in self.view:
            i = self.view.index(sel)
            self.lb.selection_set(i)
            self.lb.see(i)

    # -- profiles
    def _active_profile(self):
        return next(p for p in self.profiles if p["id"] == self.active)

    def _refresh_profiles(self):
        self.plb.delete(0, "end")
        for p in self.profiles:
            self.plb.insert("end", "  " + p["name"])
        self.plb.config(height=min(max(len(self.profiles), 7), 12))
        self.plb.selection_set([p["id"] for p in self.profiles].index(self.active))

    def _on_profile_select(self, _e):
        sel = self.plb.curselection()
        if not sel:
            return
        self.active = self.profiles[sel[0]]["id"]
        self._save_settings()
        self._say(f"Profile: {self._active_profile()['name']}")

    def _name_taken(self, name, ignore_id=None):
        return any(p["name"].lower() == name.lower() and p["id"] != ignore_id
                   for p in self.profiles)

    def _ask_name(self, title, initial=""):
        name = simpledialog.askstring(title, "Profile name (e.g. Work):",
                                      initialvalue=initial, parent=self.root)
        return name.strip() if name and name.strip() else None

    def add_profile(self):
        name = self._ask_name("New profile")
        if not name:
            return
        if self._name_taken(name):
            messagebox.showerror("Name in use", f"A profile called '{name}' already exists.")
            return
        p = {"id": uuid.uuid4().hex[:8], "name": name}
        self.profiles.append(p)
        self.active = p["id"]
        self._save_settings()
        self._refresh_profiles()
        self._say("Profile added - press Open Web and sign in once")

    def rename_profile(self, p=None):
        p = p or self._active_profile()
        name = self._ask_name("Rename profile", p["name"])
        if not name or name == p["name"]:
            return
        if self._name_taken(name, ignore_id=p["id"]):
            messagebox.showerror("Name in use", f"A profile called '{name}' already exists.")
            return
        p["name"] = name
        self._save_settings()
        self._refresh_profiles()
        self._say(f"Renamed to {name}")

    def remove_profile(self, p=None):
        p = p or self._active_profile()
        if p["id"] == "default":
            messagebox.showinfo("Remove profile",
                                "The first profile can be renamed but not removed.")
            return
        if not messagebox.askyesno(
                "Remove profile",
                f"Remove '{p['name']}' from the list?\n\n"
                f"Its saved login is NOT deleted:\n{PROFILES_DIR / p['id']}"):
            return
        self.profiles = [x for x in self.profiles if x["id"] != p["id"]]
        self.active = "default"
        self._save_settings()
        self._refresh_profiles()

    def _profile_menu(self, e):
        i = self.plb.nearest(e.y)
        if i < 0 or i >= len(self.profiles):
            return
        self.plb.selection_clear(0, "end")
        self.plb.selection_set(i)
        self._on_profile_select(None)
        p = self.profiles[i]
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Rename...", command=lambda: self.rename_profile(p))
        if p["id"] != "default":
            menu.add_command(label="Remove from list", command=lambda: self.remove_profile(p))
        menu.tk_popup(e.x_root, e.y_root)

    # -- editor <-> data
    def _commit(self):
        """Write editor contents into the current prompt (if changed) and save."""
        i = self._find(self.cur_id)
        if i is None:
            return True
        text = self.text.get("1.0", "end-1c")
        title = make_title(self.title_var.get(), text)
        p = self.prompts[i]
        if p["title"] == title and p["text"] == text:
            return True
        p["title"], p["text"] = title, text
        return self._persist()

    def _open(self, pid):
        i = self._find(pid)
        if i is None:
            return
        self.cur_id = pid
        p = self.prompts[i]
        self.title_var.set(p["title"])
        self.text.delete("1.0", "end")
        self.text.insert("1.0", p["text"])
        self.text.edit_reset()
        self._refresh(select_id=pid)
        self._say(f"{len(self.prompts)} prompts saved on this PC")

    # -- prompt actions
    def _on_select(self, _e):
        sel = self.lb.curselection()
        if not sel:
            return
        pid = self.view[sel[0]]
        if pid == self.cur_id:
            return
        self._commit()
        self._open(pid)

    def new_prompt(self):
        self._commit()
        p = {"id": uuid.uuid4().hex, "title": "New prompt", "text": ""}
        self.prompts.insert(0, p)
        self.search_var.set("")
        self._persist()
        self._open(p["id"])
        self.text.focus_set()

    def save_current(self, show=False):
        if self._commit():
            self._refresh()
            if show:
                self._say("Saved")

    def _copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.text.get("1.0", "end-1c"))
        self.root.update()

    def copy_current(self):
        if self._find(self.cur_id) is None:
            return
        self._commit()
        self._copy()
        self._say("Copied to clipboard")

    def open_web(self):
        prof = self._active_profile()
        data_dir = browser_dir(prof)
        exe = find_browser_exe() if data_dir else None
        try:
            launch_browser(exe, data_dir)
        except RuntimeError as e:
            messagebox.showerror("Could not open Claude", str(e))
            return
        msg = f"Claude opened as {prof['name']}"
        if self.text.get("1.0", "end-1c").strip():
            self._commit()
            self._copy()
            msg += " - Ctrl+V to paste your prompt"
        self._say(msg)

    def delete_current(self):
        i = self._find(self.cur_id)
        if i is None:
            return
        if not messagebox.askyesno("Delete", f"Delete '{self.prompts[i]['title']}'?"):
            return
        self.prompts.pop(i)
        self.cur_id = None
        self._persist()
        self._refresh()
        if self.prompts:
            self._open(self.prompts[min(i, len(self.prompts) - 1)]["id"])
        else:
            self.new_prompt()

    # -- drag to reorder
    def _press(self, e):
        self.drag_from = self.lb.nearest(e.y)

    def _drag(self, e):
        if self.search_var.get().strip() or self.drag_from is None or not self.view:
            return "break"
        to = max(0, min(self.lb.nearest(e.y), len(self.view) - 1))
        if to != self.drag_from:
            self._commit()
            p = self.prompts.pop(self.drag_from)
            self.prompts.insert(to, p)
            self.drag_from = to
            self._persist()
            self._refresh(select_id=p["id"])
        return "break"

    def on_close(self):
        if self._commit():
            self.root.destroy()


if __name__ == "__main__":
    # .pyw runs without a console, so show any crash in a message box (and a log file)
    try:
        root = tk.Tk()
        App(root)
        root.mainloop()
    except Exception:
        import traceback
        err = traceback.format_exc()
        log = DATA_DIR / "crash.log"
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            log.write_text(err, encoding="utf-8")
        except OSError:
            pass
        messagebox.showerror("ClaudeChanger crashed", f"{err}\n\nSaved to {log}")
