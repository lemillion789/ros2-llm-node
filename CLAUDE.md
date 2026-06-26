# IronPaw — Voice + Vision Inspection Pipeline

ROS 2 Humble application running on a **Jetson Orin Nano** via [Wendy](https://wendy.sh).
An operator speaks to the robot dog; it classifies the command, replies in speech, and
publishes a structured action for the navigation/PlanSys2 layer.

---

## Hardware

| Device | Role |
|---|---|
| Jetson Orin Nano | host — runs all containers |
| Logitech C920 | USB camera (`/dev/video0`) + microphone (audio device 0) |

---

## Pipeline overview

```
Operator voice
      │
      ▼
 [stt-node]          Whisper base — records 5s chunks, VAD-filtered
      │ /stt_output  std_msgs/String  (raw transcript)
      ▼
 [llm-node]          Ollama llama3.2:1b — classifies intent, writes JSON
      │ /text_llm    std_msgs/String  (raw JSON from LLM)
      ▼
 [splitter-node]     Parses JSON, routes fields
      ├─ /input_tts  std_msgs/String  → TTS node (speech field)
      └─ /action     std_msgs/String  → PlanSys2 bridge (intent[:target])

 [camera-node]       GStreamer MJPEG @ 10 fps — independent of ROS 2
      └─ http://<jetson>:3003         browser live view

 [ollama]            Model server — llama3.2:1b on CPU
```

---

## ROS 2 topics

| Topic | Type | Publisher | Consumers |
|---|---|---|---|
| `/stt_output` | `std_msgs/String` | stt-node | llm-node |
| `/text_llm` | `std_msgs/String` | llm-node | splitter-node |
| `/input_tts` | `std_msgs/String` | splitter-node | TTS node (external) |
| `/action` | `std_msgs/String` | splitter-node | PlanSys2 bridge (external) |

**ROS 2 config:** `domain_id = 42`, `rmw = rmw_cyclonedds_cpp`, distro = Humble.

---

## LLM JSON contract

Every message on `/text_llm` is a single JSON object:

```json
{"intent": "<INTENT>", "target": "<TARGET>", "speech": "<spoken reply>"}
```

### Closed intent list

| Intent | Meaning | `target` |
|---|---|---|
| `full_inspection` | Inspect area, return to base, report | `""` |
| `inspect_target` | Inspect one machine | `"meshify3"` |
| `return_and_report` | Go back to base and report | `""` |
| `none` | Chit-chat / unclear — no action | `""` |

### Valid target values

`"meshify3"` · `"hacking_zone"` · `""` — **no other values are allowed.**

### `/action` format (output of splitter-node)

```
full_inspection
inspect_target:meshify3
return_and_report
```

`intent = none` → nothing is published to `/action`.

---

## Services

### `ollama/`
- Image: `ollama/ollama:latest`
- Model: `llama3.2:1b` (downloaded on first run, stored in a named volume)
- GPU entitlement declared but model runs on CPU (CUDA not available on this build)

### `stt-node/`
- Whisper `base` model via `faster-whisper`
- 5-second audio chunks, RMS threshold 0.25, Silero VAD
- Publishes to `/stt_output`

### `llm-node/`
- Queries Ollama `/api/generate` with `format: "json"` (constrained JSON sampling)
- `num_ctx: 768`, `num_predict: 100`, `temperature: 0.1`
- Timeout: 90 s
- Publishes raw JSON to `/text_llm`
- **Key file:** `llm-node/llm_node.py` — system prompt and Ollama call

### `splitter-node/`
- Parses `/text_llm`, validates intent against the closed list
- `none` → only `/input_tts`; all other intents → `/input_tts` + `/action`
- Invalid JSON or unknown intent → safe fallback speech, nothing to `/action`
- **Key file:** `splitter-node/splitter_node.py`
- Also provides `ros2cli` tooling so `wendy device ros2 topics` works

### `camera-node/`
- GStreamer + FastAPI + WebSocket — **not a ROS 2 node**
- Live MJPEG stream at `http://<jetson-ip>:3003`
- Pipeline always active from startup (does not stop when browser disconnects)
- Excluded from ROS 2 framework (`"frameworks": {}` in `wendy.json`)

---

## Deployment

```bash
wendy auth login          # first time only
wendy run                 # builds, pushes, deploys all services to Jetson
wendy device ros2 topics  # list live ROS 2 topics
```

Browser opens automatically at `http://<jetson-ip>:3003` after deploy.

Local dev (no Jetson):

```bash
docker compose up --build
```

---

## Adding the VLM node — your task

The VLM node is a **new service** (`vlm-node/`). It does not need its own camera.

### Frame source

The camera is already streaming. Pull frames from the WebSocket inside the container
(all services share host networking):

```
ws://localhost:3003/stream   — binary MJPEG frames, 10 fps
```

### Expected ROS 2 output

Publish your analysis to `/vlm_output` (`std_msgs/String`).
Format TBD with Diego — a JSON string is recommended for extensibility:

```json
{"label": "anomaly_detected", "confidence": 0.92, "description": "Oil leak near pump"}
```

### Minimum scaffold

```
vlm-node/
├── Dockerfile          # any base image you need; add ros-humble-rclpy + ros-humble-std-msgs
├── entrypoint.sh       # source /opt/ros/humble/setup.bash && exec python3 /app/vlm_node.py
└── vlm_node.py         # your node
```

Add to `wendy.json`:

```json
"vlm-node": {
    "context": "./vlm-node",
    "entitlements": [
        { "type": "gpu" },
        { "type": "network", "mode": "host" }
    ]
}
```

Add to `docker-compose.yml`:

```yaml
vlm-node:
  build:
    context: ./vlm-node
  network_mode: host
```

### Python stub

```python
import asyncio, websockets, rclpy
from rclpy.node import Node
from std_msgs.msg import String

class VLMNode(Node):
    def __init__(self):
        super().__init__("vlm_node")
        self._pub = self.create_publisher(String, "/vlm_output", 10)
        asyncio.get_event_loop().run_until_complete(self._stream())

    async def _stream(self):
        async with websockets.connect("ws://localhost:3003/stream") as ws:
            async for frame in ws:
                # frame is raw MJPEG bytes → decode with cv2 or PIL
                result = self._run_vlm(frame)
                msg = String(); msg.data = result
                self._pub.publish(msg)

    def _run_vlm(self, jpeg_bytes: bytes) -> str:
        # TODO: run your VLM here
        return '{"label":"ok","confidence":1.0,"description":""}'
```

---

## Hard rules

- **Do NOT** modify `stt-node/`, `llm-node/`, `splitter-node/`, `ollama/`, or `camera-node/`.
- **Do NOT** publish to `/action` or `/input_tts` directly from `vlm-node`.
- **Do NOT** open `/dev/video0` yourself — use `ws://localhost:3003/stream`.
- **Do NOT** touch any PDDL files or C++ PlanSys2 action executors (they live in a separate repo).
- Keep `domain_id = 42` and `rmw_cyclonedds_cpp` for all ROS 2 nodes.
