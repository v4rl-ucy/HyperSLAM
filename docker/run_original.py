#!/usr/bin/env python3
"""Runs the original 2022 HyperSLAM code on EuRoC and compares the ATE RMSE with Table I of the paper."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

ROOT = Path("/hyperslam")
sys.path.insert(0, str(ROOT / "evaluation" / "scripts"))
from convert_to_tum import convert_to_tum_style  # noqa: E402

# ATE RMSE [m] of "HyperSLAM (Ours)" in Table I.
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


def write_config(setup, path):
    """Writes the authors' euroc_imu_config.yaml without the image window; for stereo also without the IMU.

    The authors' euroc_config.yaml (stereo) has an older layout ("devices") that this code does not read.
    """
    config = yaml.safe_load((ROOT / "evaluation/config/euroc_imu_config.yaml").read_text())
    system = config["System"]
    for frontend in system["frontends"]:
        if "show_tracks" in frontend:
            frontend["show_tracks"] = False
    if setup == "stereo":
        system["sensors"] = [item for item in system["sensors"] if item["type"] != "IMU"]
        system["frontends"] = [item for item in system["frontends"] if item["type"] != "INERTIAL"]
    path.write_text(yaml.safe_dump(config, sort_keys=False))


def count_gaps(log):
    """Counts the solver calls and the 0.1 s spline segments that no image fell into (dropped images)."""
    text = log.read_text(errors="replace")
    return text.count("Ceres Solver Report"), text.count("Extrapolating by multiple segments")


def run_sequence(name, setup, out):
    """Runs one sequence with the authors' script and returns True if it meets the criterion."""
    label = f"[demo] {name} ({setup})"
    bags = sorted(Path("/data").rglob(name + ".bag"))
    if not bags:
        print(f"{label}: FAIL, no {name}.bag below /data")
        return False
    out.mkdir(parents=True, exist_ok=True)
    config = out / "config.yaml"
    write_config(setup, config)

    # The authors' script plays the bag at 1x and expands this argument unquoted, so an option can follow it.
    rate = os.environ.get("RATE", "1")
    source = str(bags[0]) if rate == "1" else f"{bags[0]} --rate={float(rate)}"

    with open(out / "run.log", "w", encoding="utf-8") as log:
        subprocess.run(["bash", str(ROOT / "evaluation/scripts/run_experiment.sh"), str(ROOT / "bin/HyperSLAM"),
                        str(config), source], cwd=out, stdout=log, stderr=subprocess.STDOUT, check=False)

    estimate = out / "final_estimated_trajectory.csv"
    if not estimate.is_file() or len(estimate.read_text().splitlines()) < 3:
        print("\n".join((out / "run.log").read_text(errors="replace").splitlines()[-25:]))
        print(f"{label}: FAIL, HyperSLAM wrote no estimate")
        return False

    tum = out / "estimate_tum_style.txt"
    convert_to_tum_style(str(estimate), str(tum))
    info = subprocess.run(["rosbag", "info", "-y", "-k", "duration", str(bags[0])],
                          capture_output=True, text=True, check=True)
    stamps = np.loadtxt(tum)[:, 0]
    coverage = (stamps[-1] - stamps[0]) / float(info.stdout.strip())

    reference = ROOT / "evaluation/ground_truth/euroc" / (name + ".txt")
    ape = subprocess.run(["evo_ape", "tum", str(reference), str(tum), "--align"],
                         capture_output=True, text=True, check=False)
    (out / "ape.txt").write_text(ape.stdout + ape.stderr)
    match = re.search(r"rmse\s+([0-9.eE+-]+)", ape.stdout)
    if not match:
        print(ape.stdout, ape.stderr)
        print(f"{label}: FAIL, evo_ape gave no result")
        return False
    rmse = float(match.group(1))
    paper = PAPER[setup].get(name)
    if paper is None:
        print(f"{label}: ATE RMSE {rmse:.3f} m, coverage {coverage:.1%}, no paper value")
        return True
    solves, gaps = count_gaps(out / "run.log")
    good = rmse <= MAX_RATIO * paper and coverage >= MIN_COVERAGE
    print(f"{label}: ATE RMSE {rmse:.3f} m, paper {paper:.3f} m (ratio {rmse / paper:.2f}), "
          f"coverage {coverage:.1%}, {gaps} gaps in {solves} solves: {'PASS' if good else 'FAIL'}")
    return good


def main():
    """Entry point."""
    out = Path(os.environ.get("HYPER_OUT") or tempfile.mkdtemp(prefix="hyperslam_"))
    names = os.environ.get("SEQS", "V1_02_medium").split()
    results = []
    for setup in os.environ.get("SETUPS", "stereo stereo_inertial").split():
        passed = [run_sequence(name, setup, out / setup / name) for name in names]
        print(f"[demo] {setup}: {sum(passed)} of {len(passed)} sequences pass")
        results += passed
    print(f"[demo] RESULT: {'PASS' if all(results) else 'FAIL'}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
