FROM ros:humble-ros-base

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ros-humble-rclpy \
    ros-humble-std-msgs \
    ros-humble-rmw-cyclonedds-cpp \
    ros-humble-ros2cli \
    ros-humble-ros2topic \
    ros-humble-ros2node \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY splitter_node.py .
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
