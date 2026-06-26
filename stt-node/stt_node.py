#!/usr/bin/env python3
import threading

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

SAMPLE_RATE = 16000
CHUNK_SECONDS = 5
RMS_THRESHOLD = 0.25


class STTNode(Node):
    def __init__(self):
        super().__init__("stt_node")
        self.declare_parameter("model", "base")
        self.declare_parameter("device", "cpu")
        self.declare_parameter("language", "en")

        model_size = self.get_parameter("model").get_parameter_value().string_value
        device = self.get_parameter("device").get_parameter_value().string_value
        self._lang = self.get_parameter("language").get_parameter_value().string_value
        compute = "float16" if device == "cuda" else "int8"

        self._pub = self.create_publisher(String, "/stt_output", 10)
        self.get_logger().info(f"Loading Whisper model={model_size} device={device}...")
        self._model = WhisperModel(model_size, device=device, compute_type=compute)
        self.get_logger().info(
            f"STT node ready — model={model_size} device={device} lang={self._lang}"
        )
        self._log_devices()
        threading.Thread(target=self._capture_loop, daemon=True).start()

    def _log_devices(self):
        try:
            devices = sd.query_devices()
            inputs = [
                f"  [{i}] {d['name']}"
                for i, d in enumerate(devices)
                if d["max_input_channels"] > 0
            ]
            self.get_logger().info("Available input devices:\n" + "\n".join(inputs))
        except Exception as exc:
            self.get_logger().warning(f"Could not list audio devices: {exc}")

    def _capture_loop(self):
        chunk_samples = SAMPLE_RATE * CHUNK_SECONDS
        self.get_logger().info(
            f"Listening — {CHUNK_SECONDS}s chunks, RMS threshold={RMS_THRESHOLD}, Silero VAD active"
        )
        while rclpy.ok():
            audio = sd.rec(chunk_samples, samplerate=SAMPLE_RATE, channels=1, dtype="float32")
            sd.wait()
            audio = audio.flatten()
            peak_rms = float(np.sqrt(np.mean(audio ** 2)))
            if peak_rms < RMS_THRESHOLD:
                continue
            threading.Thread(
                target=self._transcribe, args=(audio,), daemon=True
            ).start()

    def _transcribe(self, audio: np.ndarray) -> None:
        try:
            segments, _ = self._model.transcribe(
                audio, language=self._lang, vad_filter=True
            )
            text = " ".join(s.text for s in segments).strip()
            if text and any(c.isalpha() for c in text):
                self.get_logger().info(f"STT: {text!r}")
                msg = String()
                msg.data = text
                self._pub.publish(msg)
        except Exception as exc:
            self.get_logger().error(f"Transcription failed: {exc}")


def main(args=None):
    rclpy.init(args=args)
    node = STTNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
