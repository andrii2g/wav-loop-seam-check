"""Find a cleaner loop seam by adjusting the end of a mono PCM WAV span."""

import argparse
import struct
import wave
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from seam_waveform import write_waveform


@dataclass(frozen=True)
class Seam:
    end: int
    jump: int
    slope_mismatch: int


def read_pcm(path: Path) -> tuple[int, bytes]:
    with wave.open(str(path), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getcomptype()) != (1, 2, "NONE"):
            raise ValueError("Input must be a mono 16-bit PCM WAV.")

        frame_count = source.getnframes()
        pcm = source.readframes(frame_count)
        if len(pcm) != frame_count * 2:
            raise ValueError("Input WAV ends before its declared frame count.")

        return source.getframerate(), pcm


def rank_endpoints(
    samples: Sequence[int], sample_rate: int, start: int, end: int
) -> list[Seam]:
    """Score and rank exclusive end frames within 10 ms of the requested end."""
    if sample_rate <= 0:
        raise ValueError("Sample rate must be positive.")
    if not 0 <= start <= end - 2 or end > len(samples):
        raise ValueError(f"Loop must span at least two frames within the {len(samples)}-frame input.")

    radius = sample_rate // 100
    first_end = max(start + 2, end - radius)
    last_end = min(len(samples), end + radius)
    first_sample = samples[start]
    start_slope = samples[start + 1] - first_sample
    candidates = []

    for candidate_end in range(first_end, last_end + 1):
        last_sample = samples[candidate_end - 1]
        end_slope = last_sample - samples[candidate_end - 2]
        candidates.append(Seam(
            end=candidate_end,
            jump=abs(first_sample - last_sample),
            slope_mismatch=abs(start_slope - end_slope),
        ))

    return sorted(candidates, key=lambda seam: (
        seam.jump, seam.slope_mismatch, abs(seam.end - end), seam.end
    ))


def write_preview(path: Path, pcm: bytes, sample_rate: int, start: int, end: int) -> None:
    span = pcm[start * 2:end * 2]
    with wave.open(str(path), "wb") as preview:
        preview.setnchannels(1)
        preview.setsampwidth(2)
        preview.setframerate(sample_rate)
        preview.setnframes(3 * (end - start))
        for _ in range(3):
            preview.writeframesraw(span)


def export_files(
    input_path: Path,
    out_dir: Path,
    pcm: bytes,
    samples: Sequence[int],
    sample_rate: int,
    start: int,
    requested: Seam,
    proposed: Seam,
) -> None:
    names = ("requested.wav", "proposed.wav", "seam.svg")
    for name in names:
        destination = out_dir / name
        if destination.exists() and destination.samefile(input_path):
            raise ValueError(f"Output would overwrite the input WAV: {destination}")
        if destination.is_dir():
            raise ValueError(f"Output path is a directory: {destination}")

    out_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".wav-loop-seam-check-", dir=out_dir) as temp_dir:
        staging = Path(temp_dir)
        write_preview(staging / "requested.wav", pcm, sample_rate, start, requested.end)
        write_preview(staging / "proposed.wav", pcm, sample_rate, start, proposed.end)
        write_waveform(staging / "seam.svg", samples, sample_rate, start, requested, proposed)
        for name in names:
            (staging / name).replace(out_dir / name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="mono 16-bit PCM WAV file")
    parser.add_argument("--start-frame", type=int, required=True, help="first frame of the loop")
    parser.add_argument("--end-frame", type=int, required=True, help="exclusive end of the loop")
    parser.add_argument("--out-dir", type=Path, default=Path("out"), help="output directory (default: out)")
    args = parser.parse_args()

    try:
        sample_rate, pcm = read_pcm(args.input)
        # wave returns sample bytes in native order.
        samples = [sample for (sample,) in struct.iter_unpack("=h", pcm)]
        ranked = rank_endpoints(samples, sample_rate, args.start_frame, args.end_frame)
        requested = next(seam for seam in ranked if seam.end == args.end_frame)
        proposed = ranked[0]
        export_files(
            args.input, args.out_dir, pcm, samples, sample_rate, args.start_frame, requested, proposed
        )
    except (OSError, EOFError, ValueError, wave.Error) as exc:
        parser.exit(1, f"{parser.prog}: {str(exc) or 'Invalid WAV file.'}\n")

    print(f"Start frame {args.start_frame} at {sample_rate} Hz")
    for label, seam in (("Requested", requested), ("Proposed", proposed)):
        print(f"{label} end {seam.end} | jump {seam.jump} | slope mismatch {seam.slope_mismatch}")

    offset = proposed.end - requested.end
    print(f"End shift {offset:+d} frames ({offset * 1000 / sample_rate:+.3f} ms)")
    print(f"Files written to {args.out_dir}")


if __name__ == "__main__":
    main()
