# SubSync

**SubSync was coded 100% by AI. I did not write any of the code myself.**

SubSync puts a subtitle file back in step with its movie. Downloaded subtitles are often a little early or late,
drift further out as the movie goes on (they were made for a version of the movie that plays at another speed), or
belong to another cut of the movie altogether: an extended edition or a director's cut, where whole scenes come and
go. SubSync works out where each line belongs and fixes the `.srt` file.

Everything runs on your own PC. Nothing about your movies or subtitles is sent anywhere. SubSync goes online to
download the Whisper speech model and the libraries it runs on, and to an ntfy server for notifications if you choose
to set one up (see [What it connects to](#what-it-connects-to)).

![SubSync's window: the movie library with each movie's subtitle file and what SubSync made of it, the Sync buttons and the queue on the right](docs/subsync-main.png)

*The titles in this picture are made up.*

## The three programs together

ProfMute, FamilyCut and SubSync are made to work together, and each one also works on its own.

| Program | What it does | What it gives you |
|---|---|---|
| **SubSync** | Puts a movie's subtitles in step with it | The same subtitle file, fixed |
| **[ProfMute](https://github.com/SevynTech/ProfMute)** | Mutes the swearing, or says a clean word in its place in the actor's own voice | A ProfMute Edition, with clean subtitles |
| **[FamilyCut](https://github.com/SevynTech/FamilyCut)** | Points out the scenes and lines a parent may want to know about, and cuts the ones you choose | A FamilyCut Edition, with the language cleaned by ProfMute |

**How they hand work to each other**

- FamilyCut has SubSync put the subtitles in step before a scan reads them, so the dialogue flags land on the right
  lines.
- FamilyCut's **Clean the language** sends ProfMute one movie or a whole batch. Your answers in ProfMute come back to
  FamilyCut, so each FamilyCut Edition has both your scene choices and the clean language. When you cut nothing,
  it is still a FamilyCut Edition: ProfMute writes it with the picture copied as it is, so it takes minutes.
- ProfMute has SubSync fix the subtitles right after Whisper has listened to the movie, using the words Whisper heard,
  so the movie is not listened to twice.
- Either program's SubSync step can be turned off in its Settings.

A movie through all three: **Scan** in FamilyCut (SubSync first), **Review** the flagged scenes, **Clean the
language** (ProfMute), then **Make** the FamilyCut Edition.

**What they share**

- They look and work the same: the same list of movies and TV shows, the same **Show** filter, and Ctrl+A to pick
  every movie showing.
- The same queue under the list: **Remove** takes out jobs that have not started, and **Stop the running job**
  stops the one running. It asks whether to stop just that job (the queue goes on with the next) or the whole queue.
  Double-click a job to see its own messages and, if it failed, why.
- The same **Shut down the PC when the queue is done** box under the queue. Windows gives two minutes' notice
  (`shutdown -a` stops it). ProfMute shuts down once everything it can do without you is done: if questions or
  transcripts are waiting for you, it saves where it is, and the next time you start ProfMute (or FamilyCut, for
  its movies) it reminds you and offers to carry on. Nothing is lost if you skip the reminder. Rest the mouse on the
  box for the whole story.
- Their lists show each other's work. FamilyCut's and ProfMute's lists both have a column for each program's
  editions, and a **SubSync** column with what SubSync last made of each movie's subtitles, whichever program ran it.
- Settings are typed in once. Until you set its own, FamilyCut uses ProfMute's Plex libraries, Plex server and ntfy
  notifications, and SubSync uses FamilyCut's or ProfMute's libraries and ntfy.
- They take turns on the graphics card: FamilyCut's queue waits while ProfMute is open, and SubSync's Thorough is
  best run when the other two are not busy.

**What installs what**

- FamilyCut's installer also installs ProfMute and SubSync, or updates them if yours are too old.
- ProfMute's installer also installs SubSync.
- SubSync's installer installs only SubSync.
- Each uninstaller offers to remove the programs its installer put on your PC. Those boxes start unticked, so the
  other programs keep working. Your editions and subtitle files are never removed.

ProfMute never needs FamilyCut, and SubSync needs neither of them.

## Its sister programs: ProfMute and FamilyCut

ProfMute and FamilyCut both read the subtitles, so both do better when the subtitles are in step. Here is
how each one uses SubSync.

- **ProfMute** has SubSync fix the subtitle file right after Whisper has listened to the movie, using the words
  Whisper heard, so nothing is listened to twice. Its check of the swearing against the subtitles then lines up line
  by line, and its clean subtitles come out in step too. (ProfMute's Settings: **Put the subtitles in step first
  (SubSync)**.)
- **FamilyCut** has SubSync fix the subtitle file before a scan reads it, so the dialogue flags land on the right
  moments. (FamilyCut's Settings: **Put the subtitles in step with the movie first (SubSync)**.) FamilyCut keeps its
  own copy of the subtitles each scan read, so fixing a movie's subtitles later never moves the flags of a scan
  already done.

Both are on to start with, and whether the original is kept is the choice you make here (**Keep the original as a
backup**). Their lists have a **SubSync** column too: what SubSync last made of each movie's subtitles, whichever of
the three programs ran it.

## Two ways to sync

**Quick** listens for when people speak, using a small voice detector on the processor (about a minute for a
two-hour movie, no graphics card needed). It fits the lines onto the voice and fixes subtitles that are:

- early or late by the same amount all the way through,
- made for another speed of the movie (25 or 24 frames a second instead of 23.976), so they drift further out as the
  movie goes on.

When the subtitles are from another cut of the movie, Quick says so rather than guess.

**Thorough** has Whisper, the speech recognition ProfMute uses, write down what is said, with the time of every
word. Three words in a row found in both the subtitles and what Whisper heard tie a line to its place in the movie.
Lines from another cut come in blocks, each block late or early by its own amount, so Thorough finds the blocks and
moves each one as a whole, keeping the subtitle maker's own timing inside it. That fixes subtitles from another cut:

- Lines for scenes your movie does not have are taken out.
- A line Whisper did not catch (a whisper, a song, a line under loud music) stays, moved with its block. Only lines
  where the subtitles have a scene the movie does not are taken out.
- Scenes your movie has but the subtitles do not have stay without lines, unless you tick **Thorough: add lines
  where the subtitles have none**: then those scenes get lines made from what Whisper heard. Whisper is good but not
  perfect, so read those lines as a close transcript, not as the official subtitles.

Thorough takes a few minutes on an NVIDIA graphics card. It also runs on the processor, but much more slowly.

**Quick, then Thorough if unsure** (the default) does Quick first and only runs Thorough when Quick finds the
subtitles are from another cut, or cannot tell.

## How well it works

SubSync was tested on movies whose subtitles were known to be right, and on copies of them made wrong on purpose:

- **Already right:** SubSync leaves them alone. Subtitles usually show a moment before the voice starts, so anything
  within a quarter of a second counts as in step.
- **Early, late or another speed:** Quick puts them back to within about a tenth of a second.
- **Another cut:** subtitles with three extra scenes, one scene missing and everything 3 s late. Thorough took out
  all the extra lines, lost 1 real line out of about 1,400 and put the rest back within 0.02 s. With the word times
  made to wobble by up to 1.5 s (with a real transcript, the place worked out for a single line wobbles about
  that much), the rest were still within half a second.
- **ProfMute's own transcript:** on a movie whose subtitles were 2.3 s late, Thorough with the words ProfMute had
  already heard moved every line by that amount and took none out. With a made-up 2-minute scene of 40 lines added,
  it took out those 40 and 2 real lines next to them.

Quick can be fooled where voices are buried under loud music or a battle, which is why it leaves other cuts to
Thorough. Thorough needs English speech and English subtitles.

## What you need

- Windows 10 or 11, 64-bit
- For Thorough at full speed: an NVIDIA graphics card (Quick does not need one)
- About 2 GB of free space for SubSync and its libraries, and about 3 GB more for the Whisper model (downloaded the
  first time Thorough runs, unless ProfMute already downloaded it)
- ffmpeg (the installer installs it if it is missing)

## Install

Download `SubSync-Setup-<version>.exe` from the [releases](https://github.com/SevynTech/SubSync/releases) and run
it. It installs for your Windows user only (no administrator rights needed) and downloads Python and the libraries
it uses (about 1.5 GB). ProfMute's and FamilyCut's installers install SubSync too.

Windows may show "Windows protected your PC" because the file is not signed. Choose **More info**, then
**Run anyway**.

## Using it

1. **Settings** (optional): your Plex movie and TV library folders. Until you set them, the ones set in FamilyCut or
   ProfMute are used. A movie outside your libraries can be added with **Add files...** or **Add folder...**.
2. **Pick** one movie or many (Ctrl or Shift, Ctrl+A for all). A TV show or a season counts as all its episodes. The
   **Subtitles** column shows which file SubSync will use: `Movie.en.srt` first, then `Movie.eng.srt`, then
   `Movie.srt`, then any other `.srt` named after the movie. To use another one, pick the movie and press **Choose
   subtitles...**.
3. **Sync** fixes the subtitles; **Check only** just says how far off they are, without changing anything. The movies
   are done one after another in the queue, and the messages below the list show what is happening. The **Status**
   column shows the result: "In sync", "Fixed (was 2 min 27 s late)", "From another cut", and so on. **Show** "Out of
   sync" lists the ones still to fix.

The fixed file replaces the subtitle file. Tick **Keep the original as a backup** to keep the old one next to it as
`Movie.en.srt.original` (Plex does not show files with that ending). SubSync keeps the voice and the words it has
heard for each movie in its work folder, so checking or syncing the same movie again is quick.

Thorough uses the graphics card, so run it when FamilyCut and ProfMute are not busy.

### From the command line

```
SubSync\.venv\Scripts\python.exe subsync.py "Movie (2014).mkv"
SubSync\.venv\Scripts\python.exe subsync.py "Movie (2014).mkv" --srt "Movie (2014).en.srt" --method thorough --keep --fill
SubSync\.venv\Scripts\python.exe subsync.py "Movie (2014).mkv" --check
```

`--method` is `auto` (the default), `quick` or `thorough`. `--heard words.json` gives Thorough words already heard
(`[[start, end, word], ...]`, as ProfMute does) instead of listening. `--keep-as-set` keeps the original only if
**Keep the original as a backup** is ticked in the window (what ProfMute and FamilyCut use).

## Notifications

SubSync can tell your phone when each movie is done and when the queue is done, through
[ntfy](https://ntfy.sh): **Settings > Notifications**. If you set up ntfy in ProfMute or FamilyCut, the same server
and topic are used to start with.

## What it connects to

SubSync has no account, no telemetry and no update check. It connects to these places, and no others:

- **GitHub and PyPI**, for Python and its libraries, the first time it is started after installing (by `uv`,
  which comes with it). When ffmpeg is missing, Windows' own `winget` installs it.
- **Hugging Face**, for the Whisper speech model, the first time Thorough runs.
- **An ntfy server**, only if you set one. Your ntfy login is only ever sent to the server you typed in.

**Downloads are checked.** Every AI file is fixed to one exact version and has its SHA-256 checksum in
[downloads.py](downloads.py); every Python package has its checksum in [uv.lock](uv.lock). A file that does not match
is deleted and not used. Files already on your PC are checked the same way before they are used.

**Logins are encrypted.** Your ntfy topic, user name and password are saved in `subsync_settings.json`, in SubSync's
folder, encrypted by Windows for your Windows account on this PC (Windows' Data Protection API). On another PC or in
another account the file is of no use: there you type them in again. The three programs can read each other's, so you
only type them in once.

## Building from source

You need [uv](https://docs.astral.sh/uv/) and Windows. To run from a clone of this repository:

```
uv sync
uv run python subsync_gui.py
```

The installer is built by `build_dist.py`, which also needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)
(`winget install --id JRSoftware.InnoSetup -e`):

```
uv run python build_dist.py
```

It compiles the small launcher (`launcher\SubSync.cs`), copies an explicit list of files into `dist\SubSync`, checks
that nothing personal went in, and builds `dist\SubSync-Setup-<version>.exe` from it (`installer\SubSync.iss`).

## Uninstalling

Uninstall SubSync from Windows' **Installed apps**. It asks whether to also remove its settings and what it has heard;
your subtitle files are never removed. When ProfMute's or FamilyCut's installer put SubSync on your PC, their
uninstallers offer to remove it too (unticked, so ProfMute and FamilyCut can keep using it).

## License

MIT, see [LICENSE](LICENSE). SubSync uses other open source software, listed in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
