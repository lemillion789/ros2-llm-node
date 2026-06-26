#!/usr/bin/env bash

echo "=== entrypoint started ==="

# ROS 2 setup scripts reference variables before initializing them.
source /opt/ros/humble/setup.bash || { echo "ERROR: failed to source ROS setup"; exit 1; }

echo "=== ROS sourced ==="

echo "=== env: ROS_DOMAIN_ID=$ROS_DOMAIN_ID ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY RMW_IMPLEMENTATION=$RMW_IMPLEMENTATION ==="

OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434/api/generate}"

echo "Waiting for Ollama at ${OLLAMA_URL%/api/generate} ..."
until curl -fsS "${OLLAMA_URL%/api/generate}/api/tags" >/dev/null 2>&1; do
  sleep 2
done
echo "Ollama ready."

exec python3 /app/llm_node.py \
  --ros-args \
  -p ollama_url:="${OLLAMA_URL}"
