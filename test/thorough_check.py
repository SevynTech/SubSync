"""Thorough's placing, without Whisper: the words "heard" are made from subtitles known to be in sync (a quarter of
them lost, times jittered), and the subtitles to fix are those with three extra scenes put in, one scene taken
out and everything shifted. Thorough should take out exactly the extra lines, put the rest back where they belong,
and (fill) write lines for the scene the subtitles lack.
    uv run python test/thorough_check.py <in-sync.srt> <unrelated.srt> [line wobble, s]
The line wobble moves all the words heard in a line by up to that much (Whisper's word times in ProfMute's
transcripts wobble by a second or so)."""
import random
import sys
sys.path.insert(0, r"C:\Projects\SubSync")
import subsync as ss

random.seed(7)
truth = ss.read_srt(sys.argv[1])["cues"]
other = ss.read_srt(sys.argv[2])["cues"]
WOBBLE = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
heard = []
for s, e, body in truth:
    wob = random.uniform(-WOBBLE, WOBBLE)
    ws = ss.plain(body).split()
    for k, w in enumerate(ws):
        if random.random() < 0.25:
            continue
        t = s + (e - s) * k / max(1, len(ws)) + random.uniform(-0.15, 0.15) + wob
        heard.append([round(t, 3), round(t + 0.3, 3), w])
heard.sort()

# the subtitles from "another cut": 40 extra lines (from another movie) at 300, 700 and 1100, 120 s each; lines
# 900-929 missing (a scene the subtitles' cut does not have); and all 3 s late
SHIFT, EXTRA, MISSING = 3.0, (300, 700, 1100), (900, 930)
gap = truth[MISSING[1]][0] - truth[MISSING[0] - 1][1] - 2.0
subs, label, add = [], [], SHIFT
for i, (s, e, body) in enumerate(truth):
    if i in EXTRA:                              # a scene only the subtitles' cut has: 40 lines over 120 s
        t0 = s + add
        for k in range(40):
            subs.append([t0 + k * 3.0, t0 + k * 3.0 + 2.5, other[200 + k + i][2]])
            label.append("extra")
        add += 125.0
    if MISSING[0] <= i < MISSING[1]:            # a scene the subtitles' cut does not have
        continue
    if i == MISSING[1]:
        add -= gap
    subs.append([s + add, e + add, body])
    label.append(i)
print(f"truth {len(truth)} lines; subtitles to fix {len(subs)} lines ({label.count('extra')} extra, "
      f"{MISSING[1] - MISSING[0]} missing)")

for fill in (False, True):
    plan = ss.thorough([list(c) for c in subs], heard, fill=fill)
    print("\nfill" if fill else "", ss.plan_text(plan))
    from collections import Counter
    once = Counter(ss.plain(b) for _, _, b in subs)
    by_text = {ss.plain(b): (s, e) for s, e, b in plan["cues"]}
    errors, kept_extra, lost = [], 0, 0
    for (s, e, body), lab in zip(subs, label):
        got = by_text.get(ss.plain(body))
        if once[ss.plain(body)] > 1:
            continue                              # the same words more than once: cannot tell which is which
        if lab == "extra":
            kept_extra += got is not None
            continue
        if got is None:
            lost += 1
            continue
        errors.append(abs(got[0] - truth[lab][0]))
    errors.sort()
    print(f"  extra lines kept: {kept_extra} (of the unique ones)   real lines lost: {lost}   "
          f"timing error: median {errors[len(errors) // 2]:.2f} s, 95% {errors[int(len(errors) * .95)]:.2f} s, "
          f"worst {errors[-1]:.2f} s")
    if fill:
        a, b = truth[MISSING[0]][0], truth[MISSING[1] - 1][1]
        inside = [c for c in plan["cues"] if a - 1 <= c[0] <= b + 1]
        print(f"  lines in the scene the subtitles lacked ({ss.stamp(a)} - {ss.stamp(b)}): {len(inside)} "
              f"(added {plan['added']} in all)")
