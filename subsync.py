"""SubSync - puts a subtitle file back in step with its movie. Everything runs on this PC.

    uv run python subsync.py "Movie (2014).mkv"                      (the subtitles next to it, Quick, then
                                                                      Thorough if Quick is not sure)
    uv run python subsync.py movie.mkv --srt movie.en.srt --method thorough --keep --fill
    uv run python subsync.py movie.mkv --check                       (only say how far off they are)

Two ways to find where each line belongs:

  Quick     listens for when people speak (a small voice detector, on the CPU: about a minute for a movie) and
            fits the lines onto it. It fixes subtitles that are early or late, or made for another speed of the
            movie (25 or 24 frames a second instead of 23.976). When the subtitles are from another cut of the
            movie (an extended edition, a director's cut), it says so rather than guess.
  Thorough  has Whisper (the speech recogniser ProfMute uses) write down what is said, with the time of every word
            (on the graphics card: a few minutes; on the CPU it takes much longer). Lines are placed by their own
            words, so it also fixes subtitles from another cut: lines for scenes the movie does not have are taken
            out, and (with --fill) scenes that have no lines get Whisper's words.

The fixed file replaces the subtitle file (--keep keeps the original next to it as "<name>.srt.original", which
Plex does not show). The voice and the words heard are kept in the work folder, so a second run is quick.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import downloads

VERSION = "1.0.1"
HERE = Path(__file__).resolve().parent
# Programs (ffmpeg and the like) are only run from where they are installed: without this, Windows looks in the current
# folder first. The programs started from here inherit it.
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
WORK = HERE / "work"
SETTINGS = HERE / "subsync_settings.json"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
SR = 16000                       # Whisper's and the voice detector's sample rate
RATE = 10                        # the voice, measured this many times a second
SPEEDS = [("the same speed", 1.0), ("25 frames a second", 25 / 23.976), ("24 frames a second", 24 / 23.976),
          ("23.976 frames a second (on a 25 fps movie)", 23.976 / 25),
          ("23.976 frames a second (on a 24 fps movie)", 23.976 / 24)]       # subtitle time / movie time
REACH = 1800.0                   # lines are looked for up to this far early or late (s)
JUMP = 15.0                      # Quick: what a jump (a change of offset between two lines) costs
DROP_LINE = 1.0                  # Quick: what each line left out costs (a run of them also costs a JUMP)
SILENCE = 0.6                    # Quick: a line where no voice is heard costs this much per second (a voice: +1)
NOISE = 1.0                      # offsets this close together (s) count as the same
IN_SYNC = 0.25                   # subtitles this close (s) are in sync (lines often show a moment early)
DEFAULT_MODEL = "large-v3"
EXTS = (".en.srt", ".eng.srt", ".english.srt", ".srt")

# the NVIDIA libraries installed with Python's packages, visible to Whisper (as ProfMute does)
for _sub in ("cublas", "cudnn", "cuda_nvrtc"):
    _d = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia" / _sub / "bin"
    if _d.is_dir():
        os.add_dll_directory(str(_d))
        os.environ["PATH"] = str(_d) + os.pathsep + os.environ["PATH"]


def say_nothing(*_, **__):
    pass


def tool(name):
    """ffmpeg or ffprobe: from PATH, else next to ffmpeg, else where winget just put it (not on PATH yet)."""
    import shutil
    found = shutil.which(name)
    if found:
        return found
    ff = shutil.which("ffmpeg")
    if ff and (Path(ff).parent / f"{name}.exe").exists():
        return str(Path(ff).parent / f"{name}.exe")
    links = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / f"{name}.exe"
    if links.exists():
        return str(links)
    raise RuntimeError(f"{name} was not found; install ffmpeg (winget install Gyan.FFmpeg).")


def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(**changes):
    s = load_settings()
    s.update(changes)
    SETTINGS.write_text(json.dumps(s, indent=2), encoding="utf-8")


def sister_settings():
    """FamilyCut's and ProfMute's saved settings (the first found of each), for what is only typed in once."""
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"
    out = []
    for name, file in (("FamilyCut", "familycut_settings.json"), ("ProfMute", "profmute_gui.json")):
        for d in (local / name, HERE.parent / name):
            try:
                out.append(json.loads((d / file).read_text(encoding="utf-8")))
                break
            except (OSError, ValueError):
                continue
    return out


def keep_familycut_copy(movie, srt):
    """Before a subtitle file is rewritten: a FamilyCut scan of this movie that read it gets its own copy first
    (FamilyCut's flags point at the lines of the file as it was scanned; FamilyCut keeps that copy as
    work\\<movie>-<hash>\\subtitles.en.srt and reads it instead). Its newer scans keep their copy themselves."""
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"
    movie = Path(movie)
    key = hashlib.sha1(os.path.normcase(os.path.abspath(movie)).encode()).hexdigest()[:8]
    for d in (local / "FamilyCut", HERE.parent / "FamilyCut"):
        folder = d / "work" / f"{movie.stem[:40]}-{key}"
        own = folder / "subtitles.en.srt"
        try:
            scanned = json.loads((folder / (movie.stem + ".familycut.json")).read_text(encoding="utf-8")).get("srt")
        except (OSError, ValueError, AttributeError):
            continue
        if scanned and os.path.normcase(os.path.abspath(scanned)) == os.path.normcase(os.path.abspath(srt)) \
                and not own.exists():
            own.write_bytes(Path(srt).read_bytes())


LIBRARIES = ("movies", "tv")


def load_libraries():
    """The Plex library folders {"movies", "tv"}: SubSync's own, or (none set yet) FamilyCut's or ProfMute's."""
    def pick(data):
        libs = data.get("libraries") if isinstance(data, dict) else None
        libs = libs if isinstance(libs, dict) else {}
        return {k: str(libs[k]).strip() for k in LIBRARIES if isinstance(libs.get(k), str) and libs[k].strip()}
    s = load_settings()
    if "libraries" in s:
        return pick(s)
    return next((pick(x) for x in sister_settings() if pick(x)), {})


def load_ntfy():
    """Notifications (notify.py): SubSync's own, or (none set yet) the server and topic set in FamilyCut or ProfMute."""
    own = load_settings().get("ntfy")
    if isinstance(own, dict):
        return own
    for x in sister_settings():
        theirs = x.get("ntfy")
        if isinstance(theirs, dict) and theirs.get("topic"):
            return {k: v for k, v in theirs.items() if k != "events"}
    return {}


def fits_screen(widget, geometry):
    """A remembered window size and place ("WxH+X+Y") is still on the screens there are now."""
    m = re.fullmatch(r"(\d+)x(\d+)([+-]+\d+)([+-]+\d+)", geometry or "")
    if not m:
        return False
    w, h, x, y = (int(v.replace("+", "")) for v in m.groups())
    try:
        import ctypes
        metric = ctypes.windll.user32.GetSystemMetrics
        left, top, width, height = metric(76), metric(77), metric(78), metric(79)
    except Exception:
        left, top, width, height = 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()
    return (w <= width and h <= height and left - 20 <= x and x + 100 <= left + width
            and top - 20 <= y and y + 50 <= top + height)


def restore_window(win, key):
    saved = load_settings().get(key)
    saved = saved if isinstance(saved, dict) else {}
    if fits_screen(win, saved.get("geometry")):
        win.geometry(saved["geometry"])
    if saved.get("zoomed"):
        win.state("zoomed")


def remember_window(win, key):
    try:
        state = win.state()
    except Exception:
        return
    if state == "iconic":
        return
    saved = load_settings().get(key)
    saved = dict(saved) if isinstance(saved, dict) else {}
    saved["zoomed"] = state == "zoomed"
    if state == "normal":
        saved["geometry"] = win.geometry()
    try:
        save_settings(**{key: saved})
    except OSError:
        pass


_running_mark = None


def mark_running():
    """A named mark while SubSync is open (the installer asks for it to be closed first), and SubSync's own
    taskbar button."""
    global _running_mark
    if os.name == "nt" and _running_mark is None:
        import ctypes
        _running_mark = ctypes.windll.kernel32.CreateMutexW(None, False, "SevynTech.SubSync")
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SevynTech.SubSync")
        except Exception:
            pass


# ---------------------------------------------------------------- what was found, per subtitle file

STATUS = WORK / "status.json"


def file_sig(path):
    try:
        st = Path(path).stat()
        return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


def load_status():
    try:
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def status_of(srt, table=None):
    """The last result for a subtitle file, if the file has not changed since: {"words", "kind", "when"} or None."""
    table = load_status() if table is None else table
    got = table.get(os.path.normcase(str(srt)))
    return got if got and got.get("sig") == file_sig(srt) else None


def save_status(srt, words, kind):
    table = load_status()
    table[os.path.normcase(str(srt))] = {"words": words, "kind": kind, "sig": file_sig(srt),
                                         "when": time.strftime("%Y-%m-%d %H:%M")}
    WORK.mkdir(parents=True, exist_ok=True)
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(table, indent=1), encoding="utf-8")
    os.replace(tmp, STATUS)


def stamp(t, tenths=False):
    t = max(0.0, t)
    s = f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}"
    return s + f".{int(t * 10) % 10}" if tenths else s


def amount(seconds):
    """+147.2 -> "2 min 27 s late" style words for how far off lines are (subtitle time - movie time)."""
    s = abs(seconds)
    words = f"{s:.1f} s" if s < 60 else f"{int(s // 60)} min {int(round(s % 60))} s"
    return words + (" late" if seconds > 0 else " early")


# ---------------------------------------------------------------- subtitle files

TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)(.*)")


def read_srt(path):
    """-> {"cues": [[start, end, text lines (as written)]], "encoding", "bom"}"""
    raw = Path(path).read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.strip("\n").split("\n")
        for i, line in enumerate(lines[:3]):
            m = TIME.match(line.strip())
            if m:
                g = [int(x) for x in m.groups()[:8]]
                ms = lambda h, mi, s, f, n: h * 3600 + mi * 60 + s + f / (10 ** n)
                start = ms(*g[:4], len(m.group(4)))
                end = ms(*g[4:8], len(m.group(8)))
                body = [x for x in lines[i + 1:]]
                if any(x.strip() for x in body):
                    cues.append([start, max(end, start + 0.1), body])
                break
    cues.sort(key=lambda c: c[0])
    return {"cues": cues, "encoding": "utf-8" if enc == "utf-8-sig" else enc, "bom": bom}


def srt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(path, srt, cues):
    text = "\n".join(f"{i}\n{srt_time(s)} --> {srt_time(e)}\n" + "\n".join(body) + "\n"
                     for i, (s, e, body) in enumerate(cues, 1))
    data = text.replace("\n", "\r\n").encode(srt.get("encoding") or "utf-8", errors="replace")
    if srt.get("bom"):
        data = b"\xef\xbb\xbf" + data
    tmp = Path(str(path) + ".subsync-tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def plain(body):
    """A line's words without tags: "<i>Hello</i>" -> "Hello"."""
    return re.sub(r"\{[^}]*\}|<[^>]+>", "", " ".join(body)).strip()


def subtitles_for(movie):
    """The subtitle files next to a movie, the likeliest first (Movie.en.srt, Movie.eng.srt, Movie.srt, others)."""
    movie = Path(movie)
    try:
        names = [p for p in movie.parent.iterdir() if p.suffix.lower() == ".srt" and
                 p.name.lower().startswith(movie.stem.lower() + ".") or p.name.lower() == movie.stem.lower() + ".srt"]
    except OSError:
        return []
    rank = lambda p: next((i for i, x in enumerate(EXTS) if p.name.lower() == (movie.stem + x).lower()), len(EXTS))
    return sorted(names, key=lambda p: (rank(p), p.name.lower()))


# ---------------------------------------------------------------- the movie's sound

def movie_key(movie):
    """The movie's own folder in the work folder (the voice, the words heard), new when the file changes."""
    p = Path(movie)
    try:
        st = p.stat()
        sig = f"{os.path.normcase(os.path.abspath(p))}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        sig = os.path.normcase(os.path.abspath(p))
    return WORK / f"{p.stem[:40]}-{hashlib.sha1(sig.encode()).hexdigest()[:8]}"


def duration(movie):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(movie)], capture_output=True, text=True, creationflags=NO_WINDOW)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def load_audio(movie, say=say_nothing):
    """The first sound track, 16 kHz mono, on the movie's own clock (as ProfMute reads it)."""
    import numpy as np
    say("Reading the sound...")
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(movie), "-map", "0:a:0", "-ac", "1", "-ar", str(SR),
                          "-af", "aresample=async=1:first_pts=0", "-f", "f32le", "-"],
                         capture_output=True, creationflags=NO_WINDOW)
    if out.returncode or not out.stdout:
        raise RuntimeError("The sound could not be read: " + (out.stderr.decode(errors="replace").strip().splitlines()
                                                              or ["ffmpeg failed"])[-1])
    return np.frombuffer(out.stdout, dtype=np.float32)


def voice(movie, say=say_nothing, audio=None):
    """When someone speaks: RATE values a second, 1 = a voice (the Silero voice detector, on the CPU)."""
    import numpy as np
    cache = movie_key(movie) / "voice.npy"
    if cache.is_file():
        return np.load(cache)
    if audio is None:
        audio = load_audio(movie, say)
    say("Listening for voices...")
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    step = SR // RATE
    v = np.zeros(len(audio) // step + 1, dtype=np.float32)
    for t in get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=200, speech_pad_ms=50)):
        v[t["start"] // step:t["end"] // step + 1] = 1.0
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, v)
    return v


def words_heard(movie, model_name=DEFAULT_MODEL, device="auto", say=say_nothing, audio=None):
    """What Whisper hears, every word with its time: [[start, end, word]]. Kept in the work folder."""
    cache = movie_key(movie) / f"words-{model_name}.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    if audio is None:
        audio = load_audio(movie, say)
    model, where = load_whisper(model_name, device, say)
    say(f"Whisper is writing down what is said (on {where})...")
    segs, info = model.transcribe(audio, language="en", word_timestamps=True, condition_on_previous_text=False,
                                  vad_filter=True)
    words, last = [], 0.0
    for seg in segs:
        for w in seg.words or []:
            words.append([round(w.start, 3), round(w.end, 3), w.word.strip()])
        if seg.end - last >= 30:
            last = seg.end
            say(f"  {min(100, seg.end / max(1.0, info.duration) * 100):3.0f}%", progress=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(words), encoding="utf-8")
    return words


def load_whisper(name, device, say):
    import numpy as np
    import ctranslate2
    from faster_whisper import WhisperModel
    try:
        gpu = device != "cpu" and ctranslate2.get_cuda_device_count() > 0
    except Exception:
        gpu = False
    if device == "cuda" and not gpu:
        raise RuntimeError("No NVIDIA graphics card was found.")
    say(f"Loading Whisper ({name}; the first time it is downloaded)...")
    files = downloads.whisper(name, say)
    if gpu:
        try:
            kind = "float16" if "float16" in ctranslate2.get_supported_compute_types("cuda") else "default"
            model = WhisperModel(files, device="cuda", compute_type=kind)
            list(model.transcribe(np.zeros(SR, dtype=np.float32), language="en")[0])
            return model, "the graphics card"
        except Exception as e:
            if device == "cuda":
                raise RuntimeError(f"The graphics card could not be used: {str(e).splitlines()[0]}")
            say(f"The graphics card could not be used ({str(e).splitlines()[0]}); using the CPU.")
    model = WhisperModel(files, device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4) // 2))
    return model, "the CPU, which is much slower"


# ---------------------------------------------------------------- Quick: lines onto the voice

def quick_fit(cues, v, speeds=SPEEDS):
    """Fit the lines onto the voice: each line gets an offset, in order and never overlapping; keeping the offset
    of the line before is free, changing it costs JUMP, leaving out a run of lines (a scene the movie does not have)
    costs JUMP and DROP_LINE a line. Every speed in `speeds` is tried.
    -> {"speed": (name, ratio), "offsets": [subtitle time - movie time, or None for a line left out], "score"}"""
    import numpy as np
    n = len(v)
    C = np.concatenate([[0.0], np.cumsum(v - SILENCE * (1 - v))])
    best = None
    for name, ratio in speeds:
        score, path = _fit(cues, ratio, n, C)
        if best is None or score > best["score"]:
            best = {"speed": (name, ratio), "offsets": path, "score": score}
    return best


def _fit(cues, ratio, n, C):
    import numpy as np
    NEG = -1e18
    reach = int(REACH * RATE)
    offs = np.arange(-reach, reach + 1)
    K, ar = len(offs), np.arange(len(offs))
    a_ = [int(round(s / ratio * RATE)) for s, _, _ in cues]
    b_ = [int(round(e / ratio * RATE)) for _, e, _ in cues]
    L = len(cues)
    pk = np.zeros((L, K), dtype=np.int8)       # placed after: 0 the same offset, 1 a jump, 2 a left-out run, 3 both
    dk = np.zeros((L, K), dtype=np.int8)       # left out after: 0 a placed line, 1 another left out
    links = [None] * L

    def prefix(dp):
        pm = np.maximum.accumulate(dp)
        pa = np.maximum.accumulate(np.where(dp >= pm, ar, 0))
        ch = np.concatenate([[0], np.flatnonzero(np.diff(pa)) + 1])
        return pm, (ch, pa[ch])

    def moved(arr, d):
        out = np.full(K, NEG)
        if d < K:
            out[:K - d] = arr[d:]
        return out

    place = drop = None
    for i in range(L):
        lo, hi = a_[i] + offs, b_[i] + offs
        inside = (lo >= 0) & (hi <= n)
        raw = np.where(inside, C[np.clip(hi, 0, n)] - C[np.clip(lo, 0, n)], NEG) / RATE
        if place is None:
            place, drop = raw, np.full(K, -JUMP - DROP_LINE)
            continue
        g = max(0, a_[i] - b_[i - 1])          # the gap before this line: room to jump back
        d = max(0, b_[i] - b_[i - 1])
        pm_p, cp = prefix(place)
        pm_d, cd = prefix(drop)
        idx = np.minimum(K - 1, ar + g)
        cands = np.stack([place, pm_p[idx] - JUMP, drop, pm_d[idx] - JUMP])
        k = cands.argmax(axis=0)
        new_place = raw + cands[k, ar]
        dc = np.stack([moved(place, d) - JUMP, moved(drop, d)])
        kd = dc.argmax(axis=0)
        drop = dc[kd, ar] - DROP_LINE
        place = new_place
        pk[i], dk[i], links[i] = k, kd, (g, d, cp, cd)

    def lookup(comp, j):
        ch, val = comp
        return int(val[np.searchsorted(ch, j, side="right") - 1])

    state = "p" if place.max() >= drop.max() else "d"
    k = int(place.argmax() if state == "p" else drop.argmax())
    score = float(max(place.max(), drop.max()))
    path = [None] * L
    for i in range(L - 1, 0, -1):
        g, d, cp, cd = links[i]
        if state == "p":
            path[i] = round(offs[k] / RATE, 1)
            t = pk[i, k]
            if t == 1:
                k = lookup(cp, min(K - 1, k + g))
            elif t == 2:
                state = "d"
            elif t == 3:
                k, state = lookup(cd, min(K - 1, k + g)), "d"
        else:
            path[i] = None
            state = "p" if dk[i, k] == 0 else "d"
            k = k + d
    path[0] = round(offs[k] / RATE, 1) if state == "p" else None
    return score, [None if p is None else -p for p in path]      # subtitle time - movie time


def stretches(cues, offsets, ratio=1.0):
    """Runs of lines with the same offset: [{"first", "last", "offset" (None: left out), "lines"}]."""
    runs = []
    for i, o in enumerate(offsets):
        if runs and (o is None) == (runs[-1]["offset"] is None) and (o is None or abs(o - runs[-1]["offset"]) < NOISE):
            runs[-1]["last"] = i
            runs[-1]["lines"] += 1
        else:
            runs.append({"first": i, "last": i, "offset": o, "lines": 1})
    return runs


def quick(cues, v):
    """-> a plan (see plan_text): one offset and speed for every line when that is what the subtitles need
    ("simple"), or "cut" when they are from another cut of the movie (not written by Quick)."""
    fit = quick_fit(cues, v)
    name, ratio = fit["speed"]
    offs = fit["offsets"]
    placed = [o for o in offs if o is not None]
    if not placed:
        return {"kind": "unsure", "why": "No voices were found where the lines could go.", "method": "quick"}
    main = Counter(round(o) for o in placed).most_common(1)[0][0]
    near = [o for o in placed if abs(o - main) <= 2]
    share = len(near) / len(cues)
    runs = [r for r in stretches(cues, offs) if r["lines"] >= 8]
    big_jumps = [r for r in runs if r["offset"] is None or abs(r["offset"] - main) > 3]
    if share >= 0.85 and not big_jumps:
        offset = sorted(near)[len(near) // 2]
        new = [[s / ratio - offset, e / ratio - offset, body] for s, e, body in cues]
        return {"kind": "simple", "method": "quick", "offset": offset, "speed": name, "ratio": ratio, "share": share,
                "cues": new}
    dropped = sum(r["last"] - r["first"] + 1 for r in stretches(cues, offs) if r["offset"] is None)
    return {"kind": "cut", "method": "quick", "speed": name, "ratio": ratio, "share": share,
            "runs": len(runs), "dropped": dropped, "end_offset": placed[-1], "start_offset": placed[0]}


# ---------------------------------------------------------------- Thorough: lines by their own words

def tokens(text):
    return [w for w in re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("’", "'")).replace("'", "").split() if w]


def thorough(cues, heard, fill=False):
    """Place every line by its words, using what Whisper heard ([[start, end, word]]). Three words in a row found
    in both, in the same order through the movie, pin a line; a line with none takes the offset of the lines
    around it, or is left out when it falls where the movie has no room for it (a scene the movie does not have).
    fill: where the movie has speech but no line for 4 s or more, a line with Whisper's words.
    -> a plan with "cues" (the new lines), "dropped", "added", "runs"."""
    sub = []                                    # (line, word index in line, words in line, token)
    for li, (s, e, body) in enumerate(cues):
        ws = tokens(plain(body))
        sub += [(li, k, len(ws), w) for k, w in enumerate(ws)]
    hw = []                                     # (start, end, token)
    for s, e, w in heard:
        for t in tokens(w):
            hw.append((s, e, t))
    if not sub or not hw:
        return {"kind": "unsure", "method": "thorough", "why": "Whisper heard no words."}
    grams = {}
    for j in range(len(hw) - 2):
        grams.setdefault((hw[j][2], hw[j + 1][2], hw[j + 2][2]), []).append(j)
    pairs = []                                  # (sub index, heard index)
    for i in range(len(sub) - 2):
        g = (sub[i][3], sub[i + 1][3], sub[i + 2][3])
        if any(len(t) <= 1 for t in g):
            continue
        js = grams.get(g, [])
        if 0 < len(js) <= 4:
            pairs += [(i, j) for j in js]
    pairs.sort(key=lambda p: (p[0], -p[1]))
    chain = _increasing(pairs)                  # the longest run of pairs in order in both
    per_line = {}
    for i, j in chain:
        for d in range(3):
            li, k, nw, _ = sub[i + d]
            s, e, _ = cues[li]
            guess = s + (e - s) * k / max(1, nw)        # where the word would be in the subtitles
            per_line.setdefault(li, []).append(guess - hw[j + d][0])
    pinned = {li: sorted(v)[len(v) // 2] for li, v in per_line.items()}
    if len(pinned) < max(10, len(cues) // 20):
        return {"kind": "unsure", "method": "thorough", "why": f"Only {len(pinned)} of {len(cues)} lines could be "
                "matched to what was said: are these subtitles for this movie, and in English?"}
    blocks = _blocks(sorted(pinned.items()))
    offsets = [None] * len(cues)
    for blk in blocks:                          # a block's lines, pinned or not: its offset
        for li in range(blk["first"], blk["last"] + 1):
            offsets[li] = blk["offset"]
    for li in range(blocks[0]["first"]):        # before the first block and after the last: theirs
        offsets[li] = blocks[0]["offset"]
    for li in range(blocks[-1]["last"] + 1, len(cues)):
        offsets[li] = blocks[-1]["offset"]
    hstarts = [h[0] for h in hw]
    for A, B in zip(blocks, blocks[1:]):        # the lines between two blocks: where the cuts differ
        oa, ob = A["offset"], B["offset"]
        room_lo, room_hi = cues[A["last"]][1] - oa, cues[B["first"]][0] - ob   # the movie between the two blocks
        extra = ob - oa > NOISE                 # the subtitles have more here than the movie: a scene it lacks
        mid = (cues[A["last"]][1] + cues[B["first"]][0]) / 2
        for li in range(A["last"] + 1, B["first"]):
            s, e, body = cues[li]
            want = set(tokens(plain(body)))
            fits = []
            for o in (oa, ob):
                ns, ne = s - o, e - o
                if ns < room_lo - 0.2 or ne > room_hi + 0.2:
                    continue
                j0, j1 = bisect.bisect_left(hstarts, ns - 1), bisect.bisect_right(hstarts, ne + 1)
                got = {hw[j][2] for j in range(j0, j1)}
                fits.append((len(want & got) / max(1, len(want)), (o == oa) == (s < mid), o))
            best = max(fits) if fits else None
            # a line Whisper did not hear stays where there is room for it (ProfMute goes by the subtitles for the
            # words Whisper missed), except where the subtitles have a scene the movie does not
            if best and (best[0] >= 0.3 or not want or not extra):
                offsets[li] = best[2]
            else:
                offsets[li] = None
    new, dropped = [], 0
    for (s, e, body), o in zip(cues, offsets):
        if o is None or e - o <= 0:
            dropped += 1
            continue
        new.append([s - o, e - o, body])
    new = tidy(new)
    added = 0
    if fill:
        new, added = fill_gaps(new, heard)
    runs = stretches(cues, offsets)
    big = [blk for blk in blocks if blk["last"] - blk["first"] >= 7]
    return {"kind": "cut" if len(big) > 1 or any(r["offset"] is None and r["lines"] >= 3 for r in runs)
            else "simple", "method": "thorough", "cues": new, "dropped": dropped, "added": added,
            "pinned": len(pinned), "offset": max(blocks, key=lambda blk: blk["last"] - blk["first"])["offset"],
            "runs": runs}


def _blocks(pinned, window=9, step=1.0, least=3):
    """The pinned lines [(line, offset)] in blocks that each have one offset: the stretches between the places where
    the cuts differ. One line's offset wobbles by a second or so (where its words fall in it is a guess), so the
    offsets are smoothed first (a running median of `window` lines, which keeps a real jump sharp); a block starts
    where the smoothed offset moves `step` s or more, and one of under `least` pinned lines joins a neighbour.
    -> [{"first", "last" (line numbers), "offset" (the median of its lines)}]"""
    offs = [o for _, o in pinned]
    h = window // 2
    smooth = [sorted(offs[max(0, k - h):k + h + 1])[len(offs[max(0, k - h):k + h + 1]) // 2] for k in range(len(offs))]
    groups = [[0]]
    for k in range(1, len(offs)):
        here = sorted(smooth[g] for g in groups[-1])[len(groups[-1]) // 2]
        if abs(smooth[k] - here) >= step:
            groups.append([k])
        else:
            groups[-1].append(k)
    merged = []
    for g in groups:                            # too few lines for a block of its own: into the nearer neighbour
        if len(g) < least and merged:
            merged[-1] += g
        else:
            merged.append(g)
    if len(merged) > 1 and len(merged[0]) < least:
        merged[1] = merged[0] + merged[1]
        merged.pop(0)
    out = []
    for g in merged:
        vals = sorted(offs[k] for k in g)
        o = vals[len(vals) // 2]
        if out and abs(o - out[-1]["offset"]) < step:       # the same offset again after a merge: one block
            out[-1]["last"] = pinned[g[-1]][0]
            out[-1]["_v"] += vals
            out[-1]["offset"] = sorted(out[-1]["_v"])[len(out[-1]["_v"]) // 2]
            continue
        out.append({"first": pinned[g[0]][0], "last": pinned[g[-1]][0], "offset": o, "_v": vals})
    for blk in out:
        del blk["_v"]
    return out


def _increasing(pairs):
    """The longest chain of pairs rising in both (pairs sorted by the first, the second falling within one first)."""
    tails, tail_idx, prev = [], [], [None] * len(pairs)
    for n, (_, j) in enumerate(pairs):
        k = bisect.bisect_left(tails, j)
        if k == len(tails):
            tails.append(j)
            tail_idx.append(n)
        else:
            tails[k] = j
            tail_idx[k] = n
        prev[n] = tail_idx[k - 1] if k else None
    out, n = [], tail_idx[-1] if tail_idx else None
    while n is not None:
        out.append(pairs[n])
        n = prev[n]
    return out[::-1]


def fill_gaps(cues, heard, gap=4.0):
    """Lines made of Whisper's words where the movie has speech but no line for `gap` seconds or more."""
    out, added = list(cues), 0
    starts = [c[0] for c in cues]
    run = []

    def flush():
        nonlocal added
        if run and run[-1][1] - run[0][0] >= 1.0:
            text = " ".join(w[2] for w in run).strip()
            body = _wrap(text)
            out.append([run[0][0], run[-1][1] + 0.3, body])
            added += 1
        run.clear()

    for w in heard:
        k = bisect.bisect_right(starts, w[0]) - 1
        covered = k >= 0 and cues[k][1] + gap > w[0] or (k + 1 < len(cues) and cues[k + 1][0] - gap < w[1])
        if covered:
            flush()
            continue
        if run and (w[0] - run[-1][1] > 1.2 or w[1] - run[0][0] > 6 or len(" ".join(x[2] for x in run)) > 70):
            flush()
        run.append(w)
    flush()
    return tidy(sorted(out, key=lambda c: c[0])), added


def _wrap(text, width=42):
    if len(text) <= width:
        return [text]
    cut = text.rfind(" ", 0, len(text) // 2 + 10)
    return [text[:cut].strip(), text[cut:].strip()] if cut > 0 else [text]


def tidy(cues, length=None):
    """In order, nothing before 0 or after the movie, and a line ends before the next starts."""
    cues = sorted((c for c in cues if c[1] > 0 and (length is None or c[0] < length)), key=lambda c: c[0])
    for i, c in enumerate(cues):
        c[0] = max(0.0, c[0])
        if i + 1 < len(cues) and c[1] > cues[i + 1][0] - 0.04:
            c[1] = max(c[0] + 0.3, cues[i + 1][0] - 0.04)
    return cues


# ---------------------------------------------------------------- one movie

def plan_text(plan):
    """What a plan does, in words."""
    if plan["kind"] == "unsure":
        return plan["why"]
    if plan["method"] == "quick" and plan["kind"] == "simple":
        speed = "" if plan["ratio"] == 1.0 else f", made for {plan['speed']}"
        if abs(plan["offset"]) < IN_SYNC and plan["ratio"] == 1.0:
            return "Already in sync."
        return f"The lines were {amount(plan['offset'])}{speed}."
    if plan["method"] == "quick":
        return ("These subtitles look like they are from another cut of the movie (they jump: "
                f"{amount(plan['start_offset'])} at the start, {amount(plan['end_offset'])} at the end). "
                "Thorough can fix that.")
    words = []
    runs = [r for r in plan["runs"] if r["offset"] is not None and r["lines"] >= 8]
    if plan["kind"] == "simple":
        if abs(plan["offset"]) < IN_SYNC:
            words.append("Already in sync.")
        else:
            words.append(f"The lines were {amount(plan['offset'])}.")
    else:
        words.append(f"From another cut of the movie: {len(runs)} stretches, from {amount(runs[0]['offset'])} to "
                     f"{amount(runs[-1]['offset'])}." if runs else "From another cut of the movie.")
    if plan["dropped"]:
        words.append(f"{plan['dropped']} line(s) for scenes this movie does not have were taken out.")
    if plan.get("added"):
        words.append(f"{plan['added']} line(s) were added from what Whisper heard.")
    return " ".join(words)


def short_words(plan, written):
    """A few words for the list's Status column."""
    if plan["kind"] == "unsure":
        return "Not sure (see the messages)", "unsure"
    if plan["kind"] == "cut":
        if written:
            return "Fixed (from another cut)", "fixed"
        return ("Another cut: needs Thorough" if plan["method"] == "quick" else "From another cut"), "off"
    off = plan.get("offset", 0.0)
    speed = plan.get("ratio", 1.0) != 1.0
    if abs(off) < IN_SYNC and not speed and not plan.get("dropped") and not plan.get("added"):
        return "In sync", "ok"
    what = amount(off) + (", other speed" if speed else "")
    return (f"Fixed (was {what})", "fixed") if written else (what[0].upper() + what[1:], "off")


def sync(movie, srt=None, method="auto", keep=False, fill=False, check=False, model=DEFAULT_MODEL, device="auto",
         heard=None, say=say_nothing):
    """Put one movie's subtitles in step. method: quick, thorough or auto (Quick, then Thorough when Quick is not
    sure). heard: Whisper's words already written down (ProfMute's), so Thorough needs no listening.
    -> {"srt", "plan" (without the lines), "text", "written", "backup"}"""
    movie = Path(movie)
    srt = Path(srt) if srt else next(iter(subtitles_for(movie)), None)
    if not srt or not srt.is_file():
        raise RuntimeError(f"No subtitle file was found next to {movie.name}.")
    sub = read_srt(srt)
    cues = sub["cues"]
    if len(cues) < 20:
        raise RuntimeError(f"{srt.name} has only {len(cues)} lines; too few to work out the timing.")
    say(f"{srt.name}: {len(cues)} lines.")
    plan = None
    audio = None
    if method in ("quick", "auto") and heard is None:
        audio = None if movie_key(movie).joinpath("voice.npy").is_file() else load_audio(movie, say)
        plan = quick(cues, voice(movie, say, audio))
        say("Quick: " + plan_text(plan))
    if plan is None or (method == "auto" and plan["kind"] != "simple") or method == "thorough":
        if heard is None:
            heard = words_heard(movie, model, device, say, audio)
        plan = thorough(cues, heard, fill)
        say("Thorough: " + plan_text(plan))
    result = {"srt": str(srt), "text": plan_text(plan), "written": False, "backup": None,
              "plan": {k: v for k, v in plan.items() if k != "cues"}}
    in_sync = plan.get("kind") == "simple" and abs(plan.get("offset", 1)) < IN_SYNC and plan.get("ratio", 1.0) == 1.0 \
        and not plan.get("dropped") and not plan.get("added")
    if check or "cues" not in plan or in_sync:
        save_status(srt, *short_words(plan, False))
        return result
    new = tidy(plan["cues"], duration(movie))
    keep_familycut_copy(movie, srt)
    if keep:
        backup = Path(str(srt) + ".original")
        if not backup.exists():
            backup.write_bytes(srt.read_bytes())
        result["backup"] = str(backup)
    write_srt(srt, sub, new)
    result["written"] = True
    save_status(srt, *short_words(plan, True))
    say(f"Written: {srt.name}" + (f" (the original kept as {Path(result['backup']).name})" if keep else ""))
    return result


def main():
    ap = argparse.ArgumentParser(description="Put a subtitle file back in step with its movie.")
    ap.add_argument("movie")
    ap.add_argument("--srt", help="the subtitle file (default: the one next to the movie)")
    ap.add_argument("--method", choices=["auto", "quick", "thorough"], default="auto")
    ap.add_argument("--keep", action="store_true", help="keep the original as <name>.srt.original")
    ap.add_argument("--keep-as-set", action="store_true",
                    help="keep the original if that is set in SubSync's window (for ProfMute and FamilyCut)")
    ap.add_argument("--fill", action="store_true", help="Thorough: lines from Whisper's words where there are none")
    ap.add_argument("--check", action="store_true", help="only say how far off the subtitles are")
    ap.add_argument("--model", default=load_settings().get("model", DEFAULT_MODEL))
    ap.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    ap.add_argument("--heard", help="a JSON file of words already heard: [[start, end, word], ...]")
    ap.add_argument("--json", help="write the result here as JSON")
    a = ap.parse_args()

    def say(text, progress=False):
        print(("\r" if progress else "") + text, end="" if progress else "\n", flush=True)

    heard = json.loads(Path(a.heard).read_text(encoding="utf-8")) if a.heard else None
    t0 = time.time()
    try:
        keep = a.keep or (a.keep_as_set and bool(load_settings().get("keep_original", False)))
        r = sync(a.movie, a.srt, a.method, keep, a.fill, a.check, a.model, a.device, heard, say)
    except RuntimeError as e:
        print(e)
        if a.json:
            Path(a.json).write_text(json.dumps({"error": str(e)}), encoding="utf-8")
        sys.exit(1)
    print(f"{r['text']}  ({time.time() - t0:.0f} s)")
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
