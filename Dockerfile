# HyperSLAM (Hug, Baenninger, Alzugaray, Chli, "Continuous-Time Stereo-Inertial Odometry", RA-L 2022)
# on ROS 1 Noetic / Ubuntu 20.04, CPU only, headless.
#
# Build:   docker build --build-arg JOBS=3 -t hyperslam:demo .
#
# Data:    EuRoC MAV rosbags with the official topics (/cam0/image_raw, /cam1/image_raw, /imu0), named
#          <sequence>.bag (e.g. V1_02_medium.bag) in one or more folders mounted below /data. The dataset
#          is in the ETH Research Collection (DOI 10.3929/ethz-b-000690084); to make a bag from a sequence in
#          ASL format, unpacked as <data>/EuRoC/V1_02_medium/mav0:
#            docker run --rm -u "$(id -u)" -v <data>:/data hyperslam:demo bash -c \
#              ". /opt/ros/noetic/setup.sh; python3 docker/asl_to_bag.py /data/EuRoC/V1_02_medium /data/V1_02_medium.bag"
#
# Demo:    runs the unit tests, then the upstream evaluation/run.sh (roscore + HyperSLAM + rosbag play in real
#          time) with the upstream stereo settings, and compares the ATE RMSE (evo_ape -a, as in
#          evaluation/run.py) with Table I of the paper. Ends with "[demo] RESULT: PASS|FAIL".
#          docker run --rm -v <data>:/data:ro hyperslam:demo
#          env: SEQS (default "V1_02_medium"; space separated), SETUP (stereo | stereo_inertial),
#               HYPER_OUT (results folder, default a fresh temporary folder)
#
# Expect:  RESULT: FAIL. The inertial gradient unit test always fails and HyperSLAM (stereo) misses the
#          1.5 x paper limit on some sequences; V1_02_medium alone passes it. SETUP=stereo_inertial aborts
#          at the first IMU message: CeresOptimizer::updateSensor(IMU&) is CHECK(false) in this version.
#          The original 2022 code runs that mode: see docker/Dockerfile.original.
#
# Note:    upstream compiles with -march=native, so run the image on the kind of CPU that built it.

FROM ros:noetic-perception-focal

ARG JOBS=3
ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# The image's ROS apt source (snapshots.ros.org) answers 403: use packages.ros.org with the current key.
RUN rm -f /etc/apt/sources.list.d/ros1-snapshots.list \
    && apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
       -o /usr/share/keyrings/ros-archive-keyring.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros/ubuntu focal main" \
       > /etc/apt/sources.list.d/ros1-latest.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git gcc-10 g++-10 procps python3-pip \
        libgtest-dev libgflags-dev libeigen3-dev libsuitesparse-dev libatlas-base-dev \
        libopencv-dev libyaml-cpp-dev libboost-all-dev \
    && rm -rf /var/lib/apt/lists/*
ENV CC=gcc-10 CXX=g++-10

# glog from source, as the README asks (Ubuntu's package has no glog::glog CMake target).
RUN git clone -q --depth 1 -b v0.6.0 https://github.com/google/glog.git /tmp/glog \
    && cmake -S /tmp/glog -B /tmp/glog/build -DCMAKE_BUILD_TYPE=Release -DWITH_GTEST=OFF -DBUILD_TESTING=OFF \
    && cmake --build /tmp/glog/build -j"${JOBS}" --target install && ldconfig && rm -rf /tmp/glog

# The README asks for Ceres >= 2.0, but the code uses ceres::Manifold, which appeared in 2.1.
# -march=native as in HyperSLAM itself: Eigen objects cross the library border (ceres::GradientChecker in the
# unit tests), so both sides must agree on Eigen's alignment or the tests segfault.
RUN git clone -q --depth 1 -b 2.1.0 https://github.com/ceres-solver/ceres-solver.git /tmp/ceres \
    && cmake -S /tmp/ceres -B /tmp/ceres/build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
        -DBUILD_EXAMPLES=OFF -DBUILD_BENCHMARKS=OFF -DUSE_CUDA=OFF -DCMAKE_CXX_FLAGS=-march=native \
    && cmake --build /tmp/ceres/build -j"${JOBS}" --target install && ldconfig && rm -rf /tmp/ceres

# evo and its companions at the versions of evaluation/requirements.txt.
RUN pip3 install --no-cache-dir evo==1.19.0 numpy==1.23.3 scipy==1.9.1 pandas==1.4.4 matplotlib==3.5.3 \
        seaborn==0.12.0 PyYAML==6.0 rosbags==0.9.12 ruamel.yaml==0.17.21

# CMakeLists.txt asks for CMake 3.16 (Ubuntu 20.04) but calls target_sources(... PUBLIC ...) on INTERFACE
# libraries, which needs CMake >= 3.19.
RUN pip3 install --no-cache-dir cmake==3.24.3

COPY . /hyperslam
RUN . /opt/ros/noetic/setup.sh \
    && /usr/local/bin/cmake -S /hyperslam -B /hyperslam/build \
    && /usr/local/bin/cmake --build /hyperslam/build -j"${JOBS}"

RUN useradd -m -u 1000 hyper
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg
USER hyper
WORKDIR /hyperslam
CMD ["bash", "-c", ". /opt/ros/noetic/setup.sh && exec python3 docker/run_demo.py"]
