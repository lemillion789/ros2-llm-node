#!/usr/bin/env bash

source /opt/ros/humble/setup.bash || { echo "ERROR: failed to source ROS setup"; exit 1; }

echo "=== env: ROS_DOMAIN_ID=$ROS_DOMAIN_ID ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY RMW_IMPLEMENTATION=$RMW_IMPLEMENTATION ==="

exec python3 /app/stt_node.py --ros-args
