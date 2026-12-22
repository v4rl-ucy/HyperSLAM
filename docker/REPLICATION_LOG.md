---
venue: RAL
year: 2022
repo: VIS4ROB-lab__HyperSLAM
url: https://github.com/VIS4ROB-lab/HyperSLAM
commit: 5944de9
paper: Continuous-Time Stereo-Inertial Odometry
languages: C++, Python
ros: ROS 1 Noetic
upstream_docker: none
replication_files: Dockerfile, docker/run_demo.py, docker/asl_to_bag.py, docker/Dockerfile.original, docker/run_original.py
base_image: ros:noetic-perception-focal
gpu_required: "no"
data: "EuRoC MAV rosbags MH_01-05, V1_01, V1_02, V2_01; ground truth bundled in the repo"
demo: unit tests, then upstream evaluation/run.sh in stereo mode on EuRoC (default V1_02_medium) with evo ATE RMSE against Table I of the paper
run_command: "docker build --build-arg JOBS=3 -t osrr/vis4rob-lab__hyperslam:demo . && docker run --rm -v <data>:/data:ro osrr/vis4rob-lab__hyperslam:demo"
result: partial
result_detail: "Original 2022 code (issue #11), 8 EuRoC sequences at 1x: stereo mean ATE RMSE 0.182 m (paper 0.159), stereo-inertial 0.159 m (paper 0.125); pre-set check (each sequence <= 1.5 x paper) FAILS in both modes, 6 of 8 pass in each (stereo misses V2_01, MH_02; stereo-inertial misses MH_02, MH_04); an earlier 1x stereo run of V1_02 diverged (2.97 m) when images were dropped. Refactored public version: stereo 0.185 and 0.188 m in two runs, 6 of 8 pass, stereo-inertial aborts (updateSensor is CHECK(false))"
fixes: "CMake 3.24.3 instead of 3.16 (sources on INTERFACE libraries); Ceres 2.1.0 for ceres::Manifold, built with -march=native like the project (unit tests segfaulted otherwise); glog 0.6.0 from source; rosbags pinned to 0.9.12 for evo 1.19.0; packages.ros.org instead of snapshots.ros.org; show_tracks off for headless runs; original code: no source patch, but GCC 9 and Ceres 2.0.0, Sophus pinned before its fmt dependency (submodule folders are empty), numpy 1.21.2 from the authors' list, stereo config derived from the authors' stereo-inertial one because the shipped stereo config has an older layout"
image_size: 4.85 GB
build_minutes: 6
work_minutes: 420
date: "2026-12-22"
---

## Summary

HyperSLAM (Hug, Bänninger, Alzugaray, Chli, RA-L 7(3), 2022, DOI 10.1109/LRA.2022.3173705) estimates a continuous-time B-spline trajectory from stereo images, with or without an IMU. Two versions of the code were tested on the same eight EuRoC sequences:

- **Original 2022 code**, which a maintainer attached to [issue #11](https://github.com/VIS4ROB-lab/HyperSLAM/issues/11). It builds without source changes and runs **both modes**. The mean ATE RMSE is 0.182 m in stereo (paper 0.159 m) and 0.159 m in stereo-inertial mode (paper 0.125 m), so the IMU lowers the mean error, as in the paper.
- **Refactored public version** (this repository). It builds without source changes. The **stereo** mode tracks all eight sequences to the end, with a mean of 0.185 m and 0.188 m in two runs. The **stereo-inertial** mode is not usable in this version only: it aborts at the first IMU message because `CeresOptimizer::updateSensor(IMU&)` is only `CHECK(false)` (`internal/hyper/optimizers/ceres/optimizer.cpp:384-386`).

The pass criterion, set before the first run of each version (every sequence within 1.5 x the paper), **fails** in every case: each judged run meets it on six of the eight sequences. The result is therefore partial. The stereo configuration of the original code is our derivation, not a file of the authors. One earlier stereo run of it (V1_02) diverged, probably because images were lost on the loaded computer. The authors were not contacted.

The sections up to "Limitations / notes" describe the refactored version; the original code is in the follow-up at the end.

## Repository

- C++20 and ROS 1 Noetic. CMake fetches HyperSensors, HyperState and HyperVariables at pinned commits.
- `apps/hyperslam` is the program, `apps/tests` has four gradient checks, `apps/benchmarks/CMakeLists.txt` is empty.
- `evaluation/run.py` and `run.sh` play a bag and call evo. `evaluation/README.md` also describes `comparison.py`, which is not in the repository.
- `resources/datasets` has settings and ground truth for EuRoC (stereo, stereo_inertial) and KITTI (stereo).

What the release covers of the paper's Table I:

| Part of Table I | Refactored release (this repository) | Original 2022 code (issue #11) |
| --- | --- | --- |
| EuRoC stereo | runs; 8 of the 9 sequences with a paper value | runs; the same 8 sequences |
| EuRoC stereo-inertial | settings only; aborts (confirmed on V1_02) | runs; 8 of the 10 sequences with a paper value |
| EuRoC async. (mono/stereo mix) | no script for the modified image stream; not run | no script either, and a view without two cameras is a fatal error; not run |
| KITTI stereo | settings and ground truth; not run (images need registration) | configurations (in an older layout that the archived code does not read) and ground truth; not run |

## Steps

1. Read the paper. IEEE and the ETH repository refuse scripted downloads, so the text comes from the Internet Archive's copy of the open-access (CC BY) PDF. Table I is drawn as graphics, and its values were read from a rendered page.
2. **Criterion, written before the first build**: upstream `run.sh`, upstream stereo settings, real-time playback, evo `-a -r trans_part` as in `run.py`. A sequence passes if ATE RMSE <= 1.5 x Table I and the estimate covers >= 95 % of the bag. The demo passes if all sequences run and the unit tests pass. It was not changed afterwards.
3. First build failed: `target_sources may only set INTERFACE properties on INTERFACE targets`. The project declares CMake 3.16 but needs 3.19 or later. Fixed with CMake 3.24.3 from pip.
4. The first run segfaulted in the unit tests (exit code -11). Ceres had been built without `-march=native`, while the project uses it, so Eigen's alignment differed across the library border. Rebuilding Ceres with the same flag removed the segfault. This was a fault of our image, not of upstream.
5. In that run `evo_ape` also failed: `No module named 'rosbags.serde.serdes'`. Fixed with upstream's own pin, `rosbags==0.9.12`. The trajectory of that run was then scored: 0.130 m on V1_02.
6. Stereo-inertial on V1_02: `optimizer.cpp:385] Check failed: false`, called from `updateSensor()`; no estimate is written.
7. Unit tests, 200 repeats: the inertial gradient check fails 200 of 200; bearing 13, manifold 13 and pixel 5 of 200. The inertial mismatch is in the linear-acceleration rows with respect to the rotation of the state; the other entries seen in the printed blocks agree. Setting the accelerometer axis offsets to zero did not change the count, so the cause is not known.
8. Eight stereo sequences, twice (runs A and B).
9. Final image, default command, V1_02 bag converted from the ASL format with `docker/asl_to_bag.py`: 0.130 m.

## Result

ATE RMSE in metres after SE(3) alignment. The paper column is Table I, "EuRoC (Stereo)", HyperSLAM (Ours).

| Sequence | Paper | Run A | Run B | Ratio A | Ratio B |
| --- | --- | --- | --- | --- | --- |
| MH_01_easy | 0.071 | 0.117 | 0.094 | **1.65** | 1.32 |
| MH_02_easy | 0.072 | 0.111 | 0.117 | **1.55** | **1.63** |
| MH_03_medium | 0.207 | 0.287 | 0.307 | 1.39 | 1.48 |
| MH_04_difficult | 0.269 | 0.237 | 0.288 | 0.88 | 1.07 |
| MH_05_difficult | 0.223 | 0.212 | 0.179 | 0.95 | 0.80 |
| V1_01_easy | 0.210 | 0.280 | 0.162 | 1.33 | 0.77 |
| V1_02_medium | 0.099 | 0.112 | 0.117 | 1.13 | 1.18 |
| V2_01_easy | 0.118 | 0.124 | 0.236 | 1.05 | **2.00** |
| Mean of the 8 | 0.159 | 0.185 | 0.188 | 1.17 | 1.18 |

Bold: above the 1.5 limit. Two more V1_02 runs gave 0.130 m each (steps 5 and 9). Coverage was 97 % on V1_02 in runs A and B and 100 % elsewhere.

Default demo, final image:

```
[demo] unit tests: FAIL (exit code 1)
[demo] V1_02_medium (stereo): ATE RMSE 0.130 m, paper 0.099 m (ratio 1.31), coverage 100.0%: PASS
[demo] RESULT: FAIL
```

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/VIS4ROB-lab__HyperSLAM.git
cd VIS4ROB-lab__HyperSLAM
docker build --build-arg JOBS=3 -t osrr/vis4rob-lab__hyperslam:demo .
```

Get EuRoC from the ETH Research Collection (DOI 10.3929/ethz-b-000690084), unpack a sequence as `<data>/EuRoC/V1_02_medium/mav0`, make the bag and run:

```bash
docker run --rm -u "$(id -u)" -v <data>:/data osrr/vis4rob-lab__hyperslam:demo bash -c \
  ". /opt/ros/noetic/setup.sh; python3 docker/asl_to_bag.py /data/EuRoC/V1_02_medium /data/V1_02_medium.bag"
docker run --rm -v <data>:/data:ro osrr/vis4rob-lab__hyperslam:demo
```

Add `-e SEQS="MH_01_easy V1_01_easy ..."` for more sequences and `-e SETUP=stereo_inertial` to see the abort. The expected default result is `RESULT: FAIL`, because the inertial unit test fails.

## Limitations / notes

- **Not covered with this version:** stereo-inertial, asynchronous and KITTI results. V2_02 (paper 0.116 m) was not run because its right-camera images were not available to us. V1_03 and V2_03 have no stereo value in the paper.
- **Results vary between runs** (V2_01: 0.124 and 0.236 m) although the number of solver calls is the same. The cause was not confirmed. One question for the authors: does the reference camera of a stereo pair, which is the one whose image arrives first (`klt.cpp`, `VisualFrontend::callback`), affect the result?
- **Not real time here.** The backend needed 2.4 to 5.6 times the sequence duration. The host was shared with other jobs (load average 10 to 16 on 16 threads, 3 CPUs for this container), so timings are only indicative. Bags were played at 1x; the backend queue is unbounded and the program waits for it before writing the trajectory.
- **The problem grows.** On MH_01 the solver kept up to 660 state variables, while a 3 s window with 0.1 s spacing needs about 33, and the time per step rose from about 0.2 s to 0.7-0.9 s. `updateState()` removes a variable only once no residual uses it. Whether the paper's version behaves the same is not known.
- Built as the README says, without a CMake build type, so debug checks and logging are active (with `-O3`). `-march=native` ties the image to the kind of CPU that built it.
- CPU only; builds with 3 jobs, every container with `--cpus=3`. The only settings change is `show_tracks: false`.

## Reviewer note (2026-12-22)

- Checked against the raw logs and the criterion written beforehand: all errors, ratios and verdicts agree with the table; the means over the eight sequences are 0.185, 0.188 and 0.159 m (paper). `CeresOptimizer::updateSensor(IMU&)` contains only `CHECK(false)`.
- The counts of the unit tests over 200 repeats were confirmed in a second, saved run.
- For the refactored version: the stereo mode misses the pre-set limit on two of eight sequences in each run, and the stereo-inertial mode, the main subject of the paper, is not in this version (see the follow-up for the original code).

## Follow-up with the original code (2026-12-22)

**Criterion, written before the first build and run of this code.** Code: `HyperDevelop-IROS2022.zip` from issue #11 (sha256 `d1cdf8de...31d573`). A sequence passes if the ATE RMSE (`evo_ape tum ... --align`, as in the authors' `evaluation/main.py`) is <= 1.5 x its Table I value **and** the estimate covers >= 95 % of the bag. A mode passes if all eight sequences (MH_01-05, V1_01, V1_02, V2_01) pass. The two modes, EuRoC stereo and EuRoC stereo-inertial, are judged separately, and each run separately. Real-time playback with the authors' `run_experiment.sh`; Release build, as in the authors' CI file.

| Table I, HyperSLAM (Ours) | MH_01 | MH_02 | MH_03 | MH_04 | MH_05 | V1_01 | V1_02 | V2_01 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Stereo [m] | 0.071 | 0.072 | 0.207 | 0.269 | 0.223 | 0.210 | 0.099 | 0.118 |
| Stereo-inertial [m] | 0.115 | 0.071 | 0.183 | 0.192 | 0.149 | 0.079 | 0.159 | 0.051 |

**What the archive contains.** `evaluation/main.py` plays a bag with `run_experiment.sh` and calls `evo_ape ... --align`. Its dataset list names one EuRoC configuration, `euroc_config.yaml` (stereo). That file has an older layout (`devices`) which the archived `System` class does not read (it requires `sensors`). `euroc_imu_config.yaml` (stereo-inertial) has the current layout: 0.1 s spacing and a 3 s window, as in the paper. No file states which configuration produced which column of Table I.

- **Stereo-inertial:** the authors' `euroc_imu_config.yaml`; only `show_tracks` is switched off.
- **Stereo:** the same file without the IMU and its front end. The camera calibration and tracker values are the same in both of the authors' files. This is our derivation, not a file of the authors.
- **Asynchronous:** no script or option exists, so it was not run.

**Build** (`docker/Dockerfile.original`; the zip is downloaded and checked by sha256). The archive carries its own notice, "All Rights Reserved", so neither the archive nor its sources are in this branch. No source patch was needed. Three things had to be found:

1. The submodule folders are empty and carry no commit ids. Sophus from February 2022 needs `fmt`, which the project never mentions, so it is pinned to the last commit before that dependency (97e7161, 2021-05-06). magic_enum is the last commit before the archive's date.
2. Boost 1.71 does not compile with GCC 10 in C++20 mode (`std::allocator` has no `rebind`). The authors' CI file uses GCC 9, and so does the image.
3. The authors' converter needs numpy < 1.23, so the image has the versions of their `requirements.txt`.

**Unit tests of the original code:** 45 of 47 pass, including the inertial ones. `CostFunctionTests/0.PixelTest` and `CameraTests.FullDuality` fail. Three more fail when the current folder is not writable.

**Result.** ATE RMSE in metres. "1x" is the judged run (first pass). "0.5x" is a diagnostic at half playback speed (second pass), added after a first run had dropped images. The criterion was not changed.

| Sequence | Stereo, paper | 1x | 0.5x | Stereo-inertial, paper | 1x | 0.5x |
| --- | --- | --- | --- | --- | --- | --- |
| MH_01_easy | 0.071 | 0.073 | 0.073 | 0.115 | 0.112 | 0.094 |
| MH_02_easy | 0.072 | **0.110** | **0.110** | 0.071 | **0.146** | 0.053 |
| MH_03_medium | 0.207 | 0.256 | 0.256 | 0.183 | 0.173 | 0.163 |
| MH_04_difficult | 0.269 | 0.313 | 0.313 | 0.192 | **0.317** | **0.387** |
| MH_05_difficult | 0.223 | 0.202 | 0.202 | 0.149 | 0.186 | **0.225** |
| V1_01_easy | 0.210 | 0.177 | 0.177 | 0.079 | 0.087 | 0.077 |
| V1_02_medium | 0.099 | 0.088 | 0.088 | 0.159 | 0.191 | **0.243** |
| V2_01_easy | 0.118 | **0.240** | **0.240** | 0.051 | 0.057 | **0.080** |
| Mean of the 8 | 0.159 | 0.182 | 0.182 | 0.125 | 0.159 | 0.165 |
| Within 1.5 x paper | | 6 of 8 | 6 of 8 | | 6 of 8 | 4 of 8 |

Bold: above 1.5 x the paper. Coverage is 97 % on V1_02 and 100 % elsewhere. **The criterion fails in both modes.**

- **One more judged-speed run failed badly.** The very first run (V1_02, stereo, 1x) gave 2.97 m. The 0.1 s segments without any image (34 of them) lie at 21-26 s and 38-41 s, and the estimate jumps at 22-24 s. Later V1_02 stereo runs had no such gaps and gave 0.088 m. The subscriber queue holds 20 images, so a loaded host can lose some; this image loss is the likely cause of the divergence, not proven by a controlled test.
- **Stereo is repeatable:** without gaps the 1x and 0.5x errors agree to all six printed decimals. V2_01 at twice the paper's error is therefore a stable difference, not run-to-run noise. Its cause is not known; the derived stereo configuration, the library versions and the archive's state ("to the best of my knowledge") are all possible.
- **Stereo-inertial varies between runs even without gaps** (MH_04: 0.317 and 0.387 m). At 1x, gaps occurred on MH_02 (8), MH_03 (18) and V1_02 (24). Slower playback did not improve the mean. The IMU does lower the mean error compared with stereo (0.159 against 0.182 m at 1x), as in the paper (0.125 against 0.159 m).
- **Speed:** at 1x the backend finished in 1.5 to 2.3 times the sequence duration (3 CPUs, shared host, load 7 to 11; indicative only).

**How to reproduce this part**

```bash
docker build --build-arg JOBS=3 -f docker/Dockerfile.original -t osrr/vis4rob-lab__hyperslam:original .
docker run --rm -v <data>:/data:ro \
  -e SEQS="V1_02_medium MH_01_easy" osrr/vis4rob-lab__hyperslam:original
```

`SETUPS` selects the mode, `RATE` the playback speed. The bags need `/imu0`. The image is 4.83 GB.

### Reviewer note on the follow-up (2026-12-22)

- All values of the table were compared with the raw logs. The two stereo passes are separate runs (different logs and times) with byte-identical trajectories (checked on MH_04 and V2_01), so the stereo mode is deterministic when no image is lost.
- The result stays `partial`. With the original code both modes of the paper run on EuRoC, and the stereo-inertial mode is more accurate than stereo on average, as in the paper, but the pre-set limit fails in both modes (6 of 8 sequences each). The stereo configuration is our derivation. The asynchronous mode, KITTI, V1_03 and V2_02 were not run.
- The stereo-inertial mode is unusable only in the refactored public version.
