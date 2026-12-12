# Changelog

## 1.0.0 - 2026-12-12

The first release.

- **Quick**: listens for when people speak (a small voice detector, on the processor) and fixes subtitles that are
  early, late, or made for another speed of the movie (25 or 24 frames a second). When the subtitles are from another
  cut of the movie, it says so.
- **Thorough**: Whisper writes down what is said, and every line is placed by its own words. It also fixes subtitles
  from another cut: lines for scenes the movie does not have are taken out, and (if you choose) scenes the subtitles
  lack get lines from what Whisper heard.
- **Quick, then Thorough if unsure**, the default.
- **The suite's window**: your Plex movie and TV libraries, as in ProfMute and FamilyCut, with each movie's subtitle
  file and its status; a queue; messages; Check only; Choose subtitles....
- **Dark title bars** on every SubSync window, as in ProfMute.
- **Stop the running job** asks whether to stop just that job or the whole queue (the same in ProfMute and
  FamilyCut).
- **Settings in tabs** (Plex, Notifications), as in FamilyCut and ProfMute.
- **NVIDIA's libraries are stored once** when ProfMute and SubSync are both installed: the files that are the same in both (about 2 GB) become one file with two names (hard links), so either program can still be uninstalled on its own.
- **Shut down the PC when the queue is done**, under the queue, as in FamilyCut and ProfMute.
- **Keep the original as a backup**, off to start with: `Movie.en.srt.original`, which Plex does not show.
- **Notifications on your phone** through ntfy, when each movie or the queue is done.
- **Comes with ProfMute and FamilyCut.** ProfMute hands SubSync the words Whisper heard, so its subtitles are fixed
  without a second listen; FamilyCut has SubSync fix the subtitles before each scan. Both follow **Keep the original
  as a backup** (`--keep-as-set`). Before SubSync changes the subtitles of a movie FamilyCut has already scanned,
  FamilyCut gets its own copy of them, so that scan's flags stay where they were.
