# Integrating llm_node.py into an existing ROS 2 Python package

Copy `llm_node.py` into your package source directory, then apply the snippets below.
Replace `<your_package>` with the actual package name.

---

## 1. Copy the file

```
cp llm_node.py <your_ws>/src/<your_package>/<your_package>/llm_node.py
```

---

## 2. setup.py — add the console script entry point

```python
entry_points={
    "console_scripts": [
        # ... your existing entries ...
        "llm_node = <your_package>.llm_node:main",
    ],
},
```

---

## 3. package.xml — add exec dependencies

```xml
<exec_depend>rclpy</exec_depend>
<exec_depend>std_msgs</exec_depend>
```

`llm_node.py` uses only Python stdlib (`json`, `threading`, `urllib.request`) for
the HTTP call — no extra pip packages required.

---

## 4. Build & run

```bash
cd <your_ws>
colcon build --packages-select <your_package>
source install/setup.bash
ros2 run <your_package> llm_node
```

Override the model or Ollama URL at launch time:

```bash
ros2 run <your_package> llm_node \
  --ros-args -p model:=llama3.2 -p ollama_url:=http://localhost:11434/api/generate
```

Or from a launch file:

```python
Node(
    package="<your_package>",
    executable="llm_node",
    parameters=[{"model": "llama3.2"}],
),
```

---

## Topic wiring

| Topic | Direction | Type | Notes |
|---|---|---|---|
| `/stt_output` | subscriber | `std_msgs/String` | raw transcribed text from STT node |
| `/tts_input` | publisher | `std_msgs/String` | LLM reply, ready for TTS node |
