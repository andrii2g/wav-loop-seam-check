# wav-loop-seam-check

Find a cleaner wrap in a mono 16-bit PCM WAV. The start stays fixed and the
checker searches for an end within 10 ms of the requested frame. It writes
three-repeat previews of both cuts and an SVG close-up of the two joins.

## Run the demo

Use Python 3.9 or newer. The checker uses the Python standard library.

```powershell
python wav_loop_seam_check.py examples/bad-cut.wav --start-frame 0 --end-frame 24120 --out-dir out
```

Frame indices start at zero. The selected span includes the start frame and
ends just before the end frame. A span must include at least two frames.
Use `--out-dir` to choose where the previews go. It defaults to `out`.
Running again in the same directory replaces the three output files.

| File | Contents |
| --- | --- |
| `requested.wav` | Three exact copies of the requested span |
| `proposed.wav` | Three exact copies of the proposed span |
| `seam.svg` | Both joins on the same time and amplitude scales |

The bundled clip is a 1-second, 100 Hz sine wave at 48 kHz with a peak of
20,000 PCM counts. At the requested end, the last sample is near the peak
and playback jumps back to zero. That abrupt change can sound like a click.
Compare the two internal joins in each preview with the dashed wrap line
in the SVG.

| Cut | Exclusive end frame | Jump (PCM counts) | Slope mismatch (counts per frame) | Preview frames |
| --- | ---: | ---: | ---: | ---: |
| Requested | 24,120 | 19,998 | 257 | 72,360 |
| Proposed | 24,001 | 0 | 0 | 72,003 |

## How the search works

The jump is the absolute difference between the last and first samples of a
span. The slope mismatch is the absolute difference between the last two
samples' step before the wrap and the first two samples' step after it.
The checker ranks ends by jump, then slope mismatch, then distance to the
requested end. If those tie, it chooses the earlier frame. The requested end
is part of the search, so the proposed jump can improve or tie.

## Run the tests

```powershell
python -m unittest discover -s tests -v
```

The demo test reads both previews back, measures their actual wrap jumps,
and checks that every copy matches its source span byte for byte.
