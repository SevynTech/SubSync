# SubSync

**SubSync was coded 100% by AI. I did not write any of the code myself.**

SubSync puts a subtitle file back in step with its movie. Downloaded subtitles are often a little early or late,
drift further out as the movie goes on (they were made for a version of the movie that plays at another speed), or
belong to another cut of the movie altogether: an extended edition or a director's cut, where whole scenes come and
go. SubSync works out where each line belongs and fixes the `.srt` file.

Everything runs on your own PC. Nothing about your movies or subtitles is sent anywhere. The only things SubSync ever
contacts are the place it downloads the Whisper speech model from the first time it is needed (Hugging Face) and an
ntfy server for notifications, if you choose to set one up.

## Its sister programs: ProfMute and FamilyCut

[ProfMute](https://github.com/SevynTech/ProfMute) mutes the swearing in a movie and
[FamilyCut](https://github.com/SevynTech/FamilyCut) helps parents cut the scenes they do not want their children to
see. Both read the subtitles, so both do better when the subtitles are in step. SubSync comes with each of them and
is also a program on its own. The three look and work the same and use the same Plex libraries.

## Two ways to sync

**Quick** listens for when people speak, using a small voice detector on the processor (about a minute for a
two-hour movie, no graphics card needed). It fits the lines onto the voice and fixes subtitles that are:

- early or late by the same amount all the way through,
- made for another speed of the movie (25 or 24 frames a second instead of 23.976), so they drift further out as the
  movie goes on.

When the subtitles are from another cut of the movie, Quick says so rather than guess.

**Thorough** has Whisper, the speech recognition ProfMute uses, write down what is said, with the time of every
word. Each line is then placed by its own words, so Thorough also fixes subtitles from another cut:

- Lines for scenes your movie does not have are taken out.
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
- **Another cut:** Thorough took out the lines for scenes the movie did not have and placed the rest within a few
  tenths of a second (half of them within 0.05 s).

Quick can be fooled where voices are buried under loud music or a battle, which is why it leaves other cuts to
Thorough. Thorough needs English speech and English subtitles.

## What you need

- Windows 10 or 11, 64-bit
- For Thorough at full speed: an NVIDIA graphics card (Quick does not need one)
- About 2 GB of free space for SubSync and its libraries, and about 3 GB more for the Whisper model (downloaded the
  first time Thorough runs, unless ProfMute already downloaded it)
- ffmpeg (the installer installs it if it is missing)

## Install

Download `SubSync-Setup-1.0.0.exe` from the Releases page and run it. It installs for your Windows user only (no
administrator rights) and downloads Python and the libraries it uses (about 1.5 GB). ProfMute's and FamilyCut's
installers install SubSync too.

Windows will warn that the file is unsigned: choose **More info**, then **Run anyway**.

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

`--method` is `auto` (the default), `quick` or `thorough`.

## Notifications

SubSync can tell your phone when each movie is done and when the queue is done, through
[ntfy](https://ntfy.sh): **Settings > Notifications**. If you set up ntfy in ProfMute or FamilyCut, the same server
and topic are used to start with.

## Uninstalling

Uninstall SubSync from Windows' **Installed apps**. It asks whether to also remove its settings and what it has heard;
your subtitle files are never removed.

## License

MIT, see [LICENSE](LICENSE). SubSync uses other open source software, listed in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
