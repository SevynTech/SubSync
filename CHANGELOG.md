# Changelog

## 1.0.4 - unreleased

- **Double-click a job in the queue to see its own messages**, and why it failed, in a window of its own. It follows
  a job that is still running, and remembers its size and place.
- **The messages stay where you scroll them.** Scrolled up to read something, they no longer jump back to the bottom
  with every new line; scroll back down and they follow again.
- **A crash says so.** With the PC short of memory, a job could end without a word about why. Now the queue and the messages say that it crashed,
  how little memory was free, and the last messages say where.

## 1.0.3 - 2026-12-26

- **The Show filter works for TV shows too.** It was greyed out there. Now it lists only the shows and seasons with an episode that fits, with only those episodes in them, and picking a show or a season picks only those (the first time, it takes a moment to read every episode).

## 1.0.2 - 2026-12-15

- **Bigger Windows text and small screens.** With Windows' Scale at 125 % or more, or on a laptop screen, the right
  side of the window could be cut off. Now it grows with the text, its buttons wrap, and it scrolls when the window is
  too short. The window opens no bigger than the screen it is on, and Settings keeps Save and Cancel in view.

## 1.0.1 - 2026-12-12

A security update. Thank you to MrLeavingCursed on Reddit, who looked through the code and pointed out that downloads
were not checked; all three programs were then gone through.

- **The Whisper model is checked before it is used.** The download is fixed to one exact version, and the SHA-256
  checksum of every file must match the one in the program (`downloads.py`). A model already on your PC is checked
  once and not downloaded again.
- **The ntfy login is saved encrypted**, by Windows itself, for your Windows account only. It was in plain text in the
  settings file before; what you had saved is encrypted when you update, and you don't have to type anything in again.
- **The ntfy login** never leaves the server you typed in: an answer that sends on to another address is refused, with
  a message that says which address.
- Programs such as ffmpeg are only started from where they are installed, never from the folder a movie is in, and the
  sister programs are only looked for where their installers put them or next to this program's folder.
- **Uninstalling, with Yes to also removing its settings and what it has heard,** removes only SubSync's own files.
  Before, it removed the whole folder SubSync was installed in, with anything else you had put there.
- PyAV, the library that reads the sound, is updated to 19.0.2 (19.0.1 was withdrawn by its makers for a memory
  error).
- The README now lists everything SubSync connects to.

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
