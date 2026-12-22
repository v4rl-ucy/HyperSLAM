#!/usr/bin/env python3
"""Headless HyperSLAM demo: unit tests, then EuRoC runs compared with Table I of the RA-L 2022 paper."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))
from conversions import convert_hyper_to_tum_format  # noqa: E402

# ATE RMSE [m] of "HyperSLAM (Ours)" in Table I. V1_03 and V2_03 have no value for stereo (failures).
PAPER = {
    "stereo": {
        "MH_01_easy": 0.071, "MH_02_easy": 0.072, "MH_03_medium": 0.207, "MH_04_difficult": 0.269,
        "MH_05_difficult": 0.223, "V1_01_easy": 0.210, "V1_02_medium": 0.099, "V2_01_easy": 0.118,
        "V2_02_medium": 0.116},
    "stereo_inertial": {
        "MH_01_easy": 0.115, "MH_02_easy": 0.071, "MH_03_medium": 0.183, "MH_04_difficult": 0.192,
        "MH_05_difficult": 0.149, "V1_01_easy": 0.079, "V1_02_medium": 0.159, "V1_03_difficult": 0.178,
        "V2_01_easy": 0.051, "V2_02_medium": 0.111},
}
MAX_RATIO = 1.5      # pass: RMSE <= 1.5 x paper
MIN_COVERAGE = 0.95  # pass: the estimate spans at least 95 % of the bag


def run_tests():
    """Runs the upstream unit tests."""
    done = subprocess.run([str(ROOT / "bin" / "HyperSystemTests")], capture_output=True, text=True, check=False)
    print(done.stdout[-1500:], done.stderr[-1500:], sep="\n")
    print(f"[demo] unit tests: {'PASS' if done.returncode == 0 else 'FAIL'} (exit code {done.returncode})")
    return done.returncode == 0


def run_sequence(name, setup, out):
    """Runs one sequence with the upstream script and returns True if it meets the criterion."""
    bags = sorted(Path("/data").rglob(name + ".bag"))
    if not bags:
        print(f"[demo] {name}: FAIL, no {name}.bag below /data")
        return False
    out.mkdir(parents=True, exist_ok=True)

    # Upstream settings; only the OpenCV window is switched off.
    text = (ROOT / "resources/datasets/euroc/setups" / setup / "settings.yaml").read_text()
    settings = out / "settings.yaml"
    settings.write_text(re.sub(r"show_tracks: true", "show_tracks: false", text))

    with open(out / "run.log", "w", encoding="utf-8") as log:
        subprocess.run(["bash", str(ROOT / "evaluation/run.sh"), str(ROOT / "bin/HyperSLAM"), str(settings),
                        str(bags[0]), str(out)], stdout=log, stderr=subprocess.STDOUT, check=False)

    estimate = out / "estimation.hyper"
    if not estimate.is_file() or estimate.stat().st_size == 0:
        print("\n".join((out / "run.log").read_text(errors="replace").splitlines()[-25:]))
        print(f"[demo] {name} ({setup}): FAIL, HyperSLAM wrote no estimate")
        return False

    tum = out / "estimation.tum"
    convert_hyper_to_tum_format(str(estimate), str(tum))
    info = subprocess.run(["rosbag", "info", "-y", "-k", "duration", str(bags[0])],
                          capture_output=True, text=True, check=True)
    stamps = np.loadtxt(tum)[:, 0]
    coverage = (stamps[-1] - stamps[0]) / float(info.stdout.strip())

    reference = ROOT / "resources/datasets/euroc/sequences" / (name + ".txt")
    ape = subprocess.run(["evo_ape", "tum", str(reference), str(tum), "-a", "-r", "trans_part"],
                         capture_output=True, text=True, check=False)
    (out / "ape.txt").write_text(ape.stdout + ape.stderr)
    match = re.search(r"rmse\s+([0-9.eE+-]+)", ape.stdout)
    if not match:
        print(ape.stdout, ape.stderr)
        print(f"[demo] {name} ({setup}): FAIL, evo_ape gave no result")
        return False
    rmse = float(match.group(1))
    paper = PAPER[setup].get(name)
    if paper is None:
        print(f"[demo] {name} ({setup}): ATE RMSE {rmse:.3f} m, coverage {coverage:.1%}, no paper value")
        return True
    good = rmse <= MAX_RATIO * paper and coverage >= MIN_COVERAGE
    print(f"[demo] {name} ({setup}): ATE RMSE {rmse:.3f} m, paper {paper:.3f} m (ratio {rmse / paper:.2f}), "
          f"coverage {coverage:.1%}: {'PASS' if good else 'FAIL'}")
    return good


def main():
    """Entry point."""
    setup = os.environ.get("SETUP", "stereo")
    out = Path(os.environ.get("HYPER_OUT") or tempfile.mkdtemp(prefix="hyperslam_"))
    results = [run_tests()]
    for name in os.environ.get("SEQS", "V1_02_medium").split():
        results.append(run_sequence(name, setup, out / setup / name))
    print(f"[demo] RESULT: {'PASS' if all(results) else 'FAIL'}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
