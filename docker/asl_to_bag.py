#!/usr/bin/env python3
"""Converts a EuRoC sequence in ASL format to a rosbag with the topics of the official EuRoC bags.

Usage (inside the image, with /opt/ros/noetic/setup.sh sourced):
    python3 docker/asl_to_bag.py <sequence folder with mav0/> <sequence>.bag
"""
import csv
import os
import sys

import cv2
import rosbag
import rospy
from sensor_msgs.msg import Image, Imu


def stamp(nanoseconds):
    """Converts integer nanoseconds to a ROS time."""
    return rospy.Time(int(nanoseconds) // 1000000000, int(nanoseconds) % 1000000000)


def rows(path):
    """Yields the data rows of an ASL csv file."""
    with open(path, encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if row and not row[0].startswith("#"):
                yield row


def imu_messages(mav):
    """Yields (topic, message) for the IMU."""
    for row in rows(os.path.join(mav, "imu0", "data.csv")):
        msg = Imu()
        msg.header.stamp = stamp(row[0])
        msg.header.frame_id = "imu0"
        msg.angular_velocity.x, msg.angular_velocity.y, msg.angular_velocity.z = map(float, row[1:4])
        msg.linear_acceleration.x, msg.linear_acceleration.y, msg.linear_acceleration.z = map(float, row[4:7])
        msg.orientation_covariance[0] = -1
        yield "/imu0", msg


def image_messages(mav, cam):
    """Yields (topic, message) for one camera."""
    for row in rows(os.path.join(mav, cam, "data.csv")):
        img = cv2.imread(os.path.join(mav, cam, "data", row[1].strip()), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        msg = Image()
        msg.header.stamp = stamp(row[0])
        msg.header.frame_id = cam
        msg.height, msg.width = img.shape
        msg.encoding = "mono8"
        msg.step = img.shape[1]
        msg.data = img.tobytes()
        yield f"/{cam}/image_raw", msg


def main(sequence, output):
    """Writes the bag."""
    mav = os.path.join(sequence, "mav0")
    count = 0
    with rosbag.Bag(output, "w") as bag:
        for source in (imu_messages(mav), image_messages(mav, "cam0"), image_messages(mav, "cam1")):
            for topic, msg in source:
                bag.write(topic, msg, msg.header.stamp)
                count += 1
    print(f"[asl_to_bag] {count} messages -> {output}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
