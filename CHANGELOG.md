# Changelog

## 1.0.0 - 2026-12-10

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
- **Keep the original as a backup**, off to start with: `Movie.en.srt.original`, which Plex does not show.
- **Notifications on your phone** through ntfy, when each movie or the queue is done.
