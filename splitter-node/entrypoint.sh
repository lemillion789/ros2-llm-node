#!/usr/bin/env bash
set -e
source /opt/ros/humble/setup.bash
exec python3 /app/splitter_node.py --ros-args
