#!/usr/bin/env python3
import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

KNOWN_INTENTS = {"full_inspection", "inspect_target", "return_and_report", "none"}
_FALLBACK_SPEECH = "Sorry, I did not understand that. Could you please repeat?"


class SplitterNode(Node):
    def __init__(self):
        super().__init__("splitter_node")
        self._tts_pub = self.create_publisher(String, "/input_tts", 10)
        self._action_pub = self.create_publisher(String, "/action", 10)
        self._sub = self.create_subscription(
            String, "/text_llm", self._on_llm, 10
        )
        self.get_logger().info("splitter_node ready — /text_llm -> /input_tts + /action")

    def _on_llm(self, msg: String) -> None:
        raw = msg.data.strip()
        try:
            data = json.loads(raw)
            intent = str(data.get("intent", "")).strip()
            target = str(data.get("target", "")).strip()
            speech = str(data.get("speech", "")).strip()
        except (json.JSONDecodeError, AttributeError, TypeError):
            self.get_logger().warning(f"Invalid JSON on /text_llm: {raw!r}")
            self._publish_tts(_FALLBACK_SPEECH)
            return

        if intent not in KNOWN_INTENTS or not speech:
            self.get_logger().warning(
                f"Unexpected intent={intent!r} or empty speech — using fallback"
            )
            self._publish_tts(_FALLBACK_SPEECH)
            return

        self._publish_tts(speech)

        if intent != "none":
            action_str = f"{intent}:{target}" if target else intent
            self._publish_action(action_str)
            self.get_logger().info(f"action={action_str!r}")

    def _publish_tts(self, text: str) -> None:
        msg = String()
        msg.data = text
        self._tts_pub.publish(msg)
        self.get_logger().info(f"tts={text!r}")

    def _publish_action(self, text: str) -> None:
        msg = String()
        msg.data = text
        self._action_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = SplitterNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
