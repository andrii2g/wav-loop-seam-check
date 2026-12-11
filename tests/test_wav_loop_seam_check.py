import struct
import subprocess
import sys
import tempfile
import unittest
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

from wav_loop_seam_check import rank_endpoints


ROOT = Path(__file__).resolve().parents[1]


class LoopSeamCheckTests(unittest.TestCase):
    def test_demo_exports_three_exact_copies_and_reduces_the_jump(self):
        fixture = ROOT / "examples" / "bad-cut.wav"
        with wave.open(str(fixture), "rb") as source:
            self.assertEqual((source.getnchannels(), source.getsampwidth()), (1, 2))
            sample_rate = source.getframerate()
            self.assertEqual(sample_rate, 48_000)
            source_pcm = source.readframes(source.getnframes())

        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "preview"
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "wav_loop_seam_check.py"),
                    str(fixture),
                    "--start-frame",
                    "0",
                    "--end-frame",
                    "24120",
                    "--out-dir",
                    str(destination),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            jumps = []
            for name, end in (("requested", 24_120), ("proposed", 24_001)):
                with self.subTest(preview=name):
                    with wave.open(str(destination / f"{name}.wav"), "rb") as preview:
                        self.assertEqual(preview.getnchannels(), 1)
                        self.assertEqual(preview.getsampwidth(), 2)
                        self.assertEqual(preview.getframerate(), sample_rate)
                        self.assertEqual(preview.getnframes(), 3 * end)
                        preview_pcm = preview.readframes(preview.getnframes())
                    span_bytes = 2 * end
                    self.assertEqual(len(preview_pcm), 3 * span_bytes)
                    for repeat in range(3):
                        offset = repeat * span_bytes
                        self.assertEqual(
                            preview_pcm[offset : offset + span_bytes],
                            source_pcm[:span_bytes],
                        )
                    last_sample, first_sample = struct.unpack_from(
                        "=hh", preview_pcm, span_bytes - 2
                    )
                    jumps.append(abs(first_sample - last_sample))

            self.assertEqual(jumps, [19_998, 0])
            svg = ET.parse(destination / "seam.svg").getroot()
            self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")

    def test_export_rejects_a_destination_that_is_the_source(self):
        original = (ROOT / "examples" / "bad-cut.wav").read_bytes()
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            source = directory / "requested.wav"
            source.write_bytes(original)

            result = subprocess.run(
                [
                    sys.executable, "-B", str(ROOT / "wav_loop_seam_check.py"), str(source),
                    "--start-frame", "0", "--end-frame", "24120", "--out-dir", str(directory),
                ],
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("overwrite the input WAV", result.stderr)
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(list(directory.iterdir()), [source])

    def test_slope_breaks_equal_jump_ties_before_distance(self):
        samples = [99, 0, 2, 6, 2, 0, -2, 0, 5]
        ranked = rank_endpoints(samples, 200, 1, 6)

        self.assertEqual(
            [(score.end, score.jump, score.slope_mismatch) for score in ranked[:2]],
            [(8, 0, 0), (6, 0, 4)],
        )

    def test_search_stays_within_ten_ms_and_inside_the_file(self):
        samples = [0] * 8
        self.assertEqual(
            [score.end for score in rank_endpoints(samples, 199, 3, 5)], [5, 6]
        )
        self.assertEqual(
            [score.end for score in rank_endpoints(samples, 199, 3, 8)], [8, 7]
        )
        self.assertEqual(
            [score.end for score in rank_endpoints(samples, 199, 3, 6)], [6, 5, 7]
        )


if __name__ == "__main__":
    unittest.main()
