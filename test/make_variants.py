"""Copies of a subtitle file that is in sync: shifted, and stretched as if made for 25 fps."""
import sys
sys.path.insert(0, r"C:\Projects\SubSync")
from pathlib import Path
import subsync as ss
src, out = Path(sys.argv[1]), Path(sys.argv[2])
srt = ss.read_srt(src)
cues = srt["cues"]
ss.write_srt(out / "orig.en.srt", srt, [list(c) for c in cues])
ss.write_srt(out / "late7.en.srt", srt, [[s + 7.3, e + 7.3, b] for s, e, b in cues])
ss.write_srt(out / "early4.en.srt", srt, [[s - 4.2, e - 4.2, b] for s, e, b in cues if s > 5])
r = 25 / 23.976
ss.write_srt(out / "pal.en.srt", srt, [[s * r + 2.0, e * r + 2.0, b] for s, e, b in cues])
r = 23.976 / 25
ss.write_srt(out / "fast.en.srt", srt, [[s * r, e * r, b] for s, e, b in cues])
print(len(cues), "lines")
