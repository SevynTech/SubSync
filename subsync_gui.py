"""subsync_gui - SubSync's window: your Plex movies and TV shows with their subtitle files, and a queue that checks
and fixes them one after another (subsync.py does the work, in its own process, so the window stays free).

    uv run pythonw subsync_gui.py
"""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import fitscreen as fs  # windows that fit the screen at any Windows scaling (shared with FamilyCut and ProfMute)
import libraryview as lv
import notify
import subsync as ss

DARK = dict(bg="#1e1e1e", panel="#252526", field="#2b2b2b", fg="#e6e6e6", muted="#9a9a9a", border="#3c3c3c",
            button="#333333", hover="#404040", accent="#3b82f6", flag="#f59e0b")
METHODS = {"Quick, then Thorough if unsure": "auto", "Quick only (no graphics card)": "quick",
           "Thorough only (Whisper)": "thorough"}
SHOW_ONLY = {
    "All movies": None,
    "Not checked": lambda v: v.get("kind") == "",
    "Out of sync": lambda v: v.get("kind") in ("off", "unsure"),
    "In sync or fixed": lambda v: v.get("kind") in ("ok", "fixed"),
    "No subtitles": lambda v: v.get("subs") == "none",
}
NOTIFY_EVENTS = [("each", "When each movie is done or fails", False), ("done", "When the queue is done", True)]
LOG_LINES = 5000
PY = Path(sys.executable)
CONSOLE_PY = PY.with_name("python.exe") if PY.name.lower() == "pythonw.exe" else PY


def dark_title_bar(window):
    """Ask Windows for a dark title bar, as ProfMute does; harmless where that is not supported."""
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            return
        value = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)  # redraw the frame, nothing else
    except Exception:
        pass


def dark_style(root):
    # a dark title bar on this window and on every window opened from it, as each one first shows
    root.bind("<Map>", lambda e: dark_title_bar(root) if e.widget is root else None, add="+")
    root.bind_class("Toplevel", "<Map>", lambda e: dark_title_bar(e.widget), add="+")
    icon = Path(__file__).with_name("subsync.ico")
    if icon.exists():
        try:
            root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=DARK["bg"], foreground=DARK["fg"], fieldbackground=DARK["field"],
                bordercolor=DARK["border"], lightcolor=DARK["border"], darkcolor=DARK["border"])
    s.configure("Treeview", background=DARK["field"], fieldbackground=DARK["field"], foreground=DARK["fg"], borderwidth=0)
    s.configure("Treeview.Heading", background=DARK["button"], foreground=DARK["fg"], relief="flat")
    s.map("Treeview", background=[("selected", DARK["accent"])], foreground=[("selected", "white")])
    s.map("Treeview.Heading", background=[("active", DARK["hover"])])
    s.configure("TButton", background=DARK["button"], foreground=DARK["fg"], padding=(10, 3))
    s.map("TButton", background=[("disabled", DARK["bg"]), ("pressed", DARK["border"]), ("active", DARK["hover"])],
          foreground=[("disabled", DARK["muted"])])
    s.configure("Big.TButton", font=("Segoe UI", 10, "bold"))
    s.configure("TScrollbar", background=DARK["button"], bordercolor=DARK["bg"], troughcolor=DARK["bg"],
                arrowcolor=DARK["fg"])
    s.map("TScrollbar", background=[("disabled", DARK["bg"]), ("active", DARK["hover"])])
    for cls in ("TRadiobutton", "TCheckbutton"):
        s.configure(cls, background=DARK["bg"], foreground=DARK["fg"], font="TkDefaultFont",
                    indicatorbackground=DARK["field"], indicatorforeground="#ffffff")
        s.map(cls, foreground=[("disabled", DARK["muted"])], background=[("active", DARK["bg"])],
              indicatorbackground=[("selected", DARK["accent"]), ("disabled", DARK["bg"]), ("active", DARK["hover"])])
    s.configure("TEntry", fieldbackground=DARK["field"], foreground=DARK["fg"], insertcolor=DARK["fg"])
    s.map("TEntry", bordercolor=[("focus", DARK["accent"])], lightcolor=[("focus", DARK["accent"])])
    s.configure("TCombobox", fieldbackground=DARK["field"], background=DARK["button"], foreground=DARK["fg"],
                arrowcolor=DARK["fg"])
    s.map("TCombobox", fieldbackground=[("readonly", DARK["field"])], foreground=[("readonly", DARK["fg"])],
          selectbackground=[("readonly", DARK["field"])], selectforeground=[("readonly", DARK["fg"])])
    root.option_add("*TCombobox*Listbox.background", DARK["field"])
    root.option_add("*TCombobox*Listbox.foreground", DARK["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", DARK["accent"])
    s.configure("Muted.TLabel", foreground=DARK["muted"])
    s.configure("Head.TLabel", font=("Segoe UI", 14, "bold"))
    s.configure("TProgressbar", background=DARK["accent"], troughcolor=DARK["field"])
    # Settings tabs, as in FamilyCut
    s.configure("TNotebook", background=DARK["bg"], borderwidth=0, tabmargins=(2, 4, 2, 0))
    s.configure("TNotebook.Tab", background=DARK["button"], foreground=DARK["fg"], padding=(14, 4))
    s.map("TNotebook.Tab", background=[("selected", DARK["bg"]), ("active", DARK["hover"])],
          lightcolor=[("selected", DARK["bg"])])
    size = round(13 * root.winfo_fpixels("1i") / 96)
    s.configure("Treeview", rowheight=max(size + 8, tkfont.nametofont("TkDefaultFont").metrics("linespace") + 6))


class Home(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"SubSync {ss.VERSION}")
        fs.fit(self, 1300, 780, 900, 520)
        ss.restore_window(self, "home_window")
        self.configure(bg=DARK["bg"])
        dark_style(self)
        self.table = ss.load_status()           # the last result for each subtitle file
        self.table_seen, self.table_checked = self.status_time(), 0.0
        self.found = {}                         # normcase(movie folder or file) -> (movie file, [subtitle files])
        self.looking = queue.Queue()            # movie folders to look into, in the background
        self.answers = queue.Queue()
        self.jobs, self.job, self.proc, self.next_id = [], None, None, 1
        self.lines = queue.Queue()
        self.done_count = {"ok": 0, "failed": 0}
        self.log_progress = False
        self.build()
        threading.Thread(target=self.looker, daemon=True).start()
        self.view.load()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(200, self.poll)

    # ------------------------------------------------------------------ the window
    def build(self):
        top = ttk.Frame(self, padding=(12, 10, 12, 4))
        top.pack(fill="x")
        self.split = ttk.PanedWindow(self, orient="vertical")
        self.split.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        panes = ttk.Frame(self.split)
        wide = int(420 * fs.scale(self))                 # (as wide as at 100 %, for the bigger text)
        side = fs.ScrollArea(panes, width=wide + 18)     # scrolled when the window is too short for all of it
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        side.grid_propagate(False)
        right = ttk.Frame(side.inner, padding=(14, 0, 0, 0))
        right.pack(fill="both", expand=True)
        left = ttk.Frame(panes)
        left.pack(side="left", fill="both", expand=True)
        self.view = lv.LibraryView(
            top, left, app="SubSync", libraries=ss.load_libraries, settings=(ss.load_settings, ss.save_settings),
            columns=[("subs", "Subtitles", 330), ("status", "Status", 240)], status=self.row_status,
            filters=SHOW_ONLY, on_select=self.selection_changed, on_change=self.view_note)
        self.tree = self.view.tree
        ttk.Button(self.view.buttons, text="Settings...", command=self.edit_settings).pack(side="right")

        self.picked = ttk.Label(right, style="Muted.TLabel", wraplength=wide - 30, justify="left",
                                text="Pick a movie (Ctrl or Shift for several, Ctrl+A for all). A show or a season counts as "
                                     "all its episodes.")
        self.picked.pack(anchor="w")
        acts = fs.Flow(right, row_gap=6)                  # (rows that wrap when the panel is narrower than they are)
        acts.pack(anchor="w", fill="x", pady=(8, 0))
        self.sync_btn = acts.add(ttk.Button(acts, text="Sync", style="Big.TButton",
                                            command=lambda: self.queue_jobs(False)), 0)
        self.check_btn = acts.add(ttk.Button(acts, text="Check only", command=lambda: self.queue_jobs(True)))
        self.choose_btn = acts.add(ttk.Button(acts, text="Choose subtitles...", command=self.choose_subtitles))

        opts = ttk.Frame(right)
        opts.pack(anchor="w", fill="x", pady=(12, 0))
        settings = ss.load_settings()
        ttk.Label(opts, text="How").grid(row=0, column=0, sticky="w")
        names = list(METHODS)
        self.method = tk.StringVar(value=settings.get("method") if settings.get("method") in METHODS else names[0])
        box = ttk.Combobox(opts, textvariable=self.method, values=names, state="readonly", width=32)
        box.grid(row=0, column=1, sticky="w", padx=8)
        box.bind("<<ComboboxSelected>>", lambda e: ss.save_settings(method=self.method.get()))
        self.keep = tk.BooleanVar(value=bool(settings.get("keep_original", False)))
        ttk.Checkbutton(opts, text="Keep the original as a backup", variable=self.keep,
                        command=lambda: ss.save_settings(keep_original=self.keep.get())).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.fill = tk.BooleanVar(value=bool(settings.get("fill", False)))
        ttk.Checkbutton(opts, text="Thorough: add lines where the subtitles have none", variable=self.fill,
                        command=lambda: ss.save_settings(fill=self.fill.get())).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(right, style="Muted.TLabel", wraplength=wide - 30, justify="left", text=(
            "Quick listens for when people speak (about a minute a movie, on the processor) and fixes subtitles "
            "that are early, late or made for another speed. Thorough has Whisper write down what is said (a few "
            "minutes on the graphics card) and also fixes subtitles from another cut of the movie: lines for scenes "
            "the movie does not have are taken out. Thorough uses the graphics card, so run it when FamilyCut and "
            "ProfMute are not busy. The fixed file replaces the subtitle file; a backup is kept as "
            "\"<name>.srt.original\" (Plex does not show it) if you tick the box.")).pack(anchor="w", pady=(10, 0))

        self.bar = ttk.Progressbar(right, mode="determinate", value=0)
        self.bar.pack(fill="x", pady=(14, 4))
        self.job_note = ttk.Label(right, style="Muted.TLabel", wraplength=wide - 30, justify="left")
        self.job_note.pack(anchor="w")
        ttk.Label(right, text="Queue", style="Head.TLabel").pack(anchor="w", pady=(12, 4))
        self.shutdown = tk.BooleanVar(value=False)     # the same box, in the same place, as in FamilyCut and ProfMute
        box = ttk.Checkbutton(right, text="Shut down the PC when the queue is done", variable=self.shutdown)
        box.pack(side="bottom", anchor="w", pady=(8, 0))
        lv.Tooltip(box, "Ticked, SubSync shuts the PC down when the last job in the queue is done (a job you stop "
                        "yourself does not count). Windows gives two minutes' notice first (type shutdown -a in the "
                        "Start menu's Run box, or a command prompt, to stop it). SubSync never waits for you, so "
                        "there is nothing to carry on afterwards: every subtitle file is saved as soon as its job is "
                        "done. You can tick or untick this while the queue runs.")
        qb = ttk.Frame(right)
        qb.pack(side="bottom", anchor="w", pady=(6, 0))
        ttk.Button(qb, text="Remove", command=self.remove_jobs).pack(side="left")
        ttk.Button(qb, text="Stop the running job", command=self.stop_job).pack(side="left", padx=6)
        qframe = ttk.Frame(right)
        qframe.pack(fill="both", expand=True)
        self.qtree = ttk.Treeview(qframe, columns=("what", "state"), show="headings", height=2,   # (it fills the
                                  selectmode="extended")                                       #  room there is)
        for key, text, w in (("what", "Job", int(260 * fs.scale(self))), ("state", "State", int(100 * fs.scale(self)))):
            self.qtree.heading(key, text=text)
            self.qtree.column(key, width=w, anchor="w")
        qscroll = ttk.Scrollbar(qframe, command=self.qtree.yview)
        self.qtree.configure(yscrollcommand=qscroll.set)
        qscroll.pack(side="right", fill="y")
        self.qtree.pack(side="left", fill="both", expand=True)
        lv.Tooltip(self.qtree, "Double-click a job to see its own messages and, if it failed, why.")
        self.qtree.bind("<Double-1>", self.open_job)

        pane = ttk.Frame(self.split, padding=(0, 8, 0, 0))
        self.text = tk.Text(pane, height=6, wrap="word", state="disabled", font=("Consolas", 10),
                            background=DARK["field"], foreground=DARK["fg"], insertbackground=DARK["fg"],
                            selectbackground=DARK["accent"], selectforeground="white", relief="flat",
                            highlightthickness=1, highlightbackground=DARK["border"], highlightcolor=DARK["border"])
        scroll = ttk.Scrollbar(pane, command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.configure(yscrollcommand=scroll.set)
        self.job_win = lv.JobWindow(self, "SubSync", (ss.load_settings, ss.save_settings), self.text)
        self.split.add(panes, weight=3)
        self.split.add(pane, weight=1)
        self.after(150, self.restore_divider)
        self.selection_changed()

    def restore_divider(self, tries=20):
        at = ss.load_settings().get("home_divider")
        if not isinstance(at, int):
            return
        height = self.split.winfo_height()
        if height < 300 and tries:
            return self.after(100, lambda: self.restore_divider(tries - 1))
        self.split.sashpos(0, max(200, min(at, height - 80)))

    def log(self, line, progress=False, job=None):
        """A line in the messages; job: about this job, so in its own messages too (see open_job)."""
        if job:
            job["log"].add(line, progress)
        t, end = self.text, lv.follow(self.text)
        t.configure(state="normal")
        if progress and self.log_progress:
            t.delete("progress", "end-1c")
        if progress:
            t.mark_set("progress", "end-1c")
            t.mark_gravity("progress", "left")
        t.insert("end", line + "\n")
        self.log_progress = progress
        extra = int(t.index("end-1c").split(".")[0]) - LOG_LINES
        if extra > 0:
            t.delete("1.0", f"{extra + 1}.0")
        if end:                     # (scrolled up to read something: left there)
            t.see("end")
        t.configure(state="disabled")

    def view_note(self, kind, text):
        if kind == "note" and not self.job:
            self.job_note.configure(text=text)

    # ------------------------------------------------------------------ the list
    def looker(self):
        """In the background: which movie file and subtitle files each movie folder has (network drives are slow)."""
        while True:
            kind, path = self.looking.get()
            movie = lv.video_in(path) if kind == "movie" else Path(path)
            subs = ss.subtitles_for(movie) if movie else []
            self.answers.put((os.path.normcase(str(path)), movie, subs))

    def chosen_srt(self, movie):
        pick = (ss.load_settings().get("subtitles") or {}).get(os.path.normcase(str(movie)))
        return Path(pick) if pick and Path(pick).is_file() else None

    def row_status(self, kind, path):
        key = os.path.normcase(str(path))
        if key not in self.found:
            self.found[key] = None
            self.looking.put((kind, path))
        got = self.found[key]
        if got is None:
            return {"subs": "...", "status": "", "kind": ""}
        movie, subs = got
        if not movie:
            return {"subs": "no movie file", "status": "", "kind": ""}
        srt = self.chosen_srt(movie) or (subs[0] if subs else None)
        if not srt:
            return {"subs": "none", "status": "", "kind": ""}
        st = ss.status_of(srt, self.table)
        more = f"  (+{len(subs) - 1} more)" if len(subs) > 1 and not self.chosen_srt(movie) else ""
        return {"subs": srt.name + more, "status": st["words"] if st else "", "kind": st["kind"] if st else ""}

    def srt_for(self, movie):
        key = os.path.normcase(str(movie))
        got = self.found.get(key) or self.found.get(os.path.normcase(str(Path(movie).parent)))
        subs = got[1] if got else ss.subtitles_for(movie)
        return self.chosen_srt(movie) or (subs[0] if subs else None)

    def selection_changed(self):
        items = self.tree.selection()
        if not items:
            self.picked.configure(text="Pick a movie (Ctrl or Shift for several, Ctrl+A for all). A show or a season counts as "
                                     "all its episodes.")
        elif len(items) == 1:
            self.picked.configure(text=self.tree.item(items[0], "text"))
        else:
            self.picked.configure(text=f"{len(items)} picked")
        for b in (self.sync_btn, self.check_btn):
            b.state(["!disabled"] if items else ["disabled"])
        one = len(items) == 1 and self.view.rows.get(items[0], {}).get("kind") in ("movie", "episode", "file")
        self.choose_btn.state(["!disabled"] if one else ["disabled"])

    def refresh(self, movie):
        self.table, self.table_seen = ss.load_status(), self.status_time()
        self.view.refresh(movie, editions_too=False)

    def choose_subtitles(self):
        picked = self.view.selected()
        if len(picked) != 1:
            return
        movie = picked[0][1]
        f = filedialog.askopenfilename(parent=self, title=f"Subtitles for {movie.name}", initialdir=str(movie.parent),
                                       filetypes=[("Subtitles", "*.srt"), ("All files", "*.*")])
        if not f:
            return
        subs = dict(ss.load_settings().get("subtitles") or {})
        subs[os.path.normcase(str(movie))] = str(Path(f))
        ss.save_settings(subtitles=dict(list(subs.items())[-300:]))
        self.refresh(movie)

    # ------------------------------------------------------------------ the queue
    def queue_jobs(self, check):
        picked = self.view.selected()
        notes = []
        for _, movie in picked:
            srt = self.srt_for(movie)
            if not srt:
                notes.append(f"{movie.stem}: no subtitle file next to it")
                continue
            if any(j["movie"] == movie and j["state"] in ("waiting", "running") for j in self.jobs):
                continue
            job = {"id": str(self.next_id), "movie": movie, "srt": srt, "check": check, "state": "waiting",
                   "method": METHODS[self.method.get()], "keep": self.keep.get(), "fill": self.fill.get(),
                   "log": lv.JobLog(), "error": ""}
            self.next_id += 1
            self.jobs.append(job)
            self.qtree.insert("", "end", iid=job["id"], values=(("Check  " if check else "Sync  ") + movie.stem,
                                                                 "Waiting"))
        if notes:
            messagebox.showinfo("SubSync", "Not added:\n" + "\n".join(notes), parent=self)

    def open_job(self, event):
        """A job double-clicked in the queue: its own messages, and why it failed."""
        job = next((j for j in self.jobs if j["id"] == self.qtree.identify_row(event.y)), None)
        if job:
            self.job_win.show(lambda: dict(title=("Check  " if job["check"] else "Sync  ") + job["movie"].stem,
                                           state=job["state"].capitalize(), error=job["error"], log=job["log"]))

    def remove_jobs(self):
        for iid in self.qtree.selection():
            job = next((j for j in self.jobs if j["id"] == iid), None)
            if job and job["state"] != "running":
                self.jobs.remove(job)
                self.qtree.delete(iid)

    def stop_job(self):
        """Stop the running job: only it (the queue goes on with the next) or the whole queue (lv.ask_stop, the same
        in ProfMute and FamilyCut)."""
        if not (self.proc and self.proc.poll() is None):
            return
        waiting = [j for j in self.jobs if j["state"] == "waiting"]
        job = self.job
        what = lv.ask_stop(self, "SubSync", f"Stop {job['movie'].stem}? The subtitle file is only changed at the very "
                           "end, so it stays as it was.", len(waiting))
        if not what or job is not self.job or not (self.proc and self.proc.poll() is None):
            return
        if what == "all":
            for j in waiting:
                j["state"] = "not run"
                self.qtree.set(j["id"], "state", "Not run")
        job["stopping"] = True
        subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=ss.NO_WINDOW)

    def start_next(self):
        job = next((j for j in self.jobs if j["state"] == "waiting"), None)
        if not job:
            return False
        job["state"] = "running"
        self.job = job
        self.qtree.set(job["id"], "state", "Running")
        job["json"] = Path(tempfile.gettempdir()) / f"subsync-{os.getpid()}-{job['id']}.json"
        cmd = [str(CONSOLE_PY), "-u", str(ss.HERE / "subsync.py"), str(job["movie"]), "--srt", str(job["srt"]),
               "--method", job["method"], "--json", str(job["json"])]
        cmd += (["--check"] if job["check"] else []) + (["--keep"] if job["keep"] else []) + \
               (["--fill"] if job["fill"] else [])
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONFAULTHANDLER="1")   # (a crash then says where)
        self.proc = subprocess.Popen(cmd, cwd=str(ss.HERE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=env,
                                     creationflags=ss.NO_WINDOW)
        proc = self.proc
        log = ss.HERE / "log"
        log.mkdir(exist_ok=True)
        logfile = log / f"subsync-{time.strftime('%Y%m%d-%H%M%S')}.log"

        def read():
            with open(logfile, "w", encoding="utf-8") as f:
                for line in proc.stdout:
                    f.write(line)
                    f.flush()
                    self.lines.put(("line", line.rstrip("\n")))
            self.lines.put(("done", proc.wait()))
        threading.Thread(target=read, daemon=True).start()
        self.bar.configure(mode="indeterminate")
        self.bar.start(12)
        self.job_note.configure(text=("Checking " if job["check"] else "Syncing ") + job["movie"].stem + "...")
        if self.text.index("end-1c") != "1.0":
            self.log("")
        self.log(f"===== {'Check' if job['check'] else 'Sync'}: {job['movie'].stem} =====")
        return True

    def job_done(self, code):
        job, self.job, self.proc = self.job, None, None
        self.bar.stop()
        self.bar.configure(mode="determinate", value=0)
        result = {}
        try:
            result = json.loads(job["json"].read_text(encoding="utf-8"))
            job["json"].unlink()
        except (OSError, ValueError):
            pass
        if job.get("stopping"):
            state, words = "stopped", "Stopped."
        elif code or result.get("error"):
            state, words = "failed", result.get("error") or job["log"].why_ended(code)
            job["error"] = words
            self.log(f"FAILED: {words}", job=job)
        else:
            state, words = "done", result.get("text", "Done.")
        job["state"] = state
        self.qtree.set(job["id"], "state", state.capitalize())
        self.done_count["ok" if state == "done" else "failed"] += state in ("done", "failed")
        self.refresh(job["movie"])
        self.tell("each", f"{'Checked' if job['check'] else 'Synced'}: {job['movie'].stem}", words)
        if not any(j["state"] == "waiting" for j in self.jobs):
            ok, failed = self.done_count["ok"], self.done_count["failed"]
            self.job_note.configure(text=f"Queue done: {ok} movie(s)" + (f", {failed} failed." if failed else "."))
            self.tell("done", "SubSync: the queue is done", f"{ok} movie(s) done" + (f", {failed} failed" if failed
                                                                                       else "") + ".")
            self.done_count = {"ok": 0, "failed": 0}
            if self.shutdown.get() and state != "stopped":   # (FamilyCut's and ProfMute's queues do it the same way)
                lv.shut_down("SubSync")
                self.log("The PC shuts down in 2 minutes (shutdown -a stops that).")
                self.job_note.configure(text=self.job_note.cget("text") + " The PC shuts down in 2 minutes (run "
                                        "\"shutdown -a\" to stop that).")

    def tell(self, event, title, message):
        notify.send(ss.load_ntfy(), event, title, message, notify.NORMAL, (), "SubSync",
                    said=lambda text: self.lines.put(("note", text)))

    def poll(self):
        if self.job:
            self.job["log"].watch_memory()
        try:
            while True:
                key, movie, subs = self.answers.get_nowait()
                self.found[key] = (movie, subs)
                for item, row in self.view.rows.items():
                    if os.path.normcase(str(row["path"])) == key:
                        self.view.show(item)
                only = self.view.filters.get(self.view.only.get())
                if only and self.looking.empty():
                    self.view.fill()
        except queue.Empty:
            pass
        try:
            while True:
                kind, data = self.lines.get_nowait()
                if kind == "line":
                    progress = data.startswith("\r")
                    self.log(data.lstrip("\r"), progress, self.job)
                elif kind == "note":
                    self.log(data)
                else:
                    self.job_done(data)
        except queue.Empty:
            pass
        if time.time() - self.table_checked >= 2:
            self.status_changed()
        if not self.job:
            self.start_next()
        self.after(200, self.poll)

    @staticmethod
    def status_time():
        try:
            return ss.STATUS.stat().st_mtime_ns
        except OSError:
            return None

    def status_changed(self):
        """ProfMute or FamilyCut ran SubSync while this window is open (they use this SubSync, so its record): the
        Status column is shown again from the record, the rows changed in place (what is picked stays)."""
        self.table_checked = time.time()
        seen = self.status_time()
        if seen == self.table_seen:
            return
        self.table_seen, self.table = seen, ss.load_status()
        for item in list(self.view.rows):
            self.view.show(item)
        only = self.view.filters.get(self.view.only.get())
        if only:
            self.view.fill()

    # ------------------------------------------------------------------ settings
    def edit_settings(self):
        win = tk.Toplevel(self)
        win.title("SubSync - Settings")
        win.transient(self)
        win.configure(bg=DARK["bg"])
        area = fs.ScrollArea(win)          # scrolled when the screen is too small for it (Save and Cancel stay in view)
        area.pack(fill="both", expand=True)
        outer = ttk.Frame(area.inner, padding=(14, 14, 14, 0))   # tabs, as in FamilyCut's and ProfMute's Settings
        outer.pack(fill="both", expand=True)
        tabs = ttk.Notebook(outer)
        tabs.pack(fill="both", expand=True)
        box, alerts = (ttk.Frame(tabs, padding=18) for _ in range(2))
        tabs.add(box, text="  Plex  ")
        tabs.add(alerts, text="  Notifications  ")
        ttk.Label(box, text="Plex libraries", style="Head.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(box, style="Muted.TLabel", wraplength=640, justify="left", text=(
            "The folders of your Plex movie and TV libraries, so they are listed here. Until you set them, the ones "
            "set in FamilyCut or ProfMute are used.")).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 6))
        libs = ss.load_libraries()
        vars_ = {}
        for r, (key, label) in enumerate((("movies", "Movies"), ("tv", "TV shows")), 2):
            ttk.Label(box, text=label).grid(row=r, column=0, sticky="w", pady=3)
            var = vars_[key] = tk.StringVar(value=libs.get(key, ""))
            ttk.Entry(box, textvariable=var, width=60).grid(row=r, column=1, sticky="ew", padx=8, pady=3)
            ttk.Button(box, text="Browse...", command=lambda v=var: v.set(
                filedialog.askdirectory(parent=win, initialdir=v.get() or None) or v.get())).grid(row=r, column=2)
        alerts.columnconfigure(1, weight=1)
        get_ntfy = notify.rows(alerts, 0, ss.load_ntfy(), "SubSync", NOTIFY_EVENTS)

        def save():
            try:
                ntfy = get_ntfy()
            except notify.NotifyError as e:
                return messagebox.showerror("SubSync", str(e), parent=win)
            ss.save_settings(libraries={k: v.get().strip() for k, v in vars_.items() if v.get().strip()}, ntfy=ntfy)
            win.destroy()
            self.found.clear()
            self.view.load()

        bottom = ttk.Frame(win, padding=(14, 12, 14, 14))
        bottom.pack(side="bottom", anchor="e", before=area)
        ttk.Button(bottom, text="Save", command=save).pack(side="left")
        ttk.Button(bottom, text="Cancel", command=win.destroy).pack(side="left", padx=(8, 0))
        fs.fit_dialog(win, area)
        win.grab_set()

    def close(self):
        if self.proc and self.proc.poll() is None:
            if not messagebox.askyesno("SubSync", "A job is running. Stop it and close SubSync?", parent=self):
                return
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True,
                           creationflags=ss.NO_WINDOW)
        try:
            ss.save_settings(home_divider=self.split.sashpos(0))
        except (tk.TclError, OSError):
            pass
        ss.remember_window(self, "home_window")
        self.destroy()


def main():
    ss.mark_running()
    Home().mainloop()


if __name__ == "__main__":
    main()
