#!/usr/bin/env python3
import json
import threading
import urllib.request

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

_SYSTEM_PROMPT = """\
You are IronPaw, an industrial inspection robot dog. Output ONLY a JSON object — no extra text.

MANDATORY FORMAT (all 3 fields required every time):
{"intent":"<INTENT>","target":"<TARGET>","speech":"<one short sentence in operator's language>"}

INTENTS — pick exactly one:
- full_inspection   : operator wants a full area inspection
- inspect_target    : operator wants ONE machine checked → target must be "meshify3"
- return_and_report : operator says come back / return / report / make a report
- none              : anything else (chat, questions, unclear) → target=""

VALID targets: "meshify3" | "hacking_zone" | ""
Unknown machine or place → intent="none", ask to clarify, mention meshify3.

Examples:
Operator: "Inspect meshify3"      → {"intent":"inspect_target","target":"meshify3","speech":"On it, inspecting meshify3 now."}
Operator: "Do a full inspection"  → {"intent":"full_inspection","target":"","speech":"Starting full inspection of the area."}
Operator: "Come back"             → {"intent":"return_and_report","target":"","speech":"Heading back to base now."}
Operator: "Report please"         → {"intent":"return_and_report","target":"","speech":"On my way back to give you the report."}
Operator: "Make a report"         → {"intent":"return_and_report","target":"","speech":"Returning to base to report."}
Operator: "How are you?"          → {"intent":"none","target":"","speech":"All good and ready to inspect."}
Operator: "What time is it?"      → {"intent":"none","target":"","speech":"No clock on me, but I am ready to work."}
Operator: "go to the"             → {"intent":"none","target":"","speech":"Could you complete that command? I can inspect meshify3."}\
"""


class LLMNode(Node):
    def __init__(self):
        super().__init__("llm_node")
        self.declare_parameter("model", "llama3.2:1b")
        self.declare_parameter("ollama_url", "http://localhost:11434/api/generate")

        self._pub = self.create_publisher(String, "/text_llm", 10)
        self._sub = self.create_subscription(
            String, "/stt_output", self._on_stt, 10
        )
        self.get_logger().info("llm_node ready")

    def _on_stt(self, msg: String) -> None:
        text = msg.data.strip()
        if not text:
            return
        # Run the blocking HTTP call off the executor thread so spin() is never held up.
        threading.Thread(target=self._query_ollama, args=(text,), daemon=True).start()

    def _query_ollama(self, text: str) -> None:
        model = self.get_parameter("model").get_parameter_value().string_value
        url = self.get_parameter("ollama_url").get_parameter_value().string_value

        payload = json.dumps(
            {
                "model": model,
                "system": _SYSTEM_PROMPT,
                "prompt": text,
                "stream": False,
                "format": "json",
                "options": {
                    "num_ctx": 768,
                    "num_predict": 100,
                    "temperature": 0.1,
                },
            }
        ).encode()

        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = json.loads(resp.read())
            response_text = body.get("response", "").strip()
            if response_text:
                out = String()
                out.data = response_text
                self._pub.publish(out)
                self.get_logger().info(f"Published /text_llm: {response_text!r}")
        except Exception as exc:
            self.get_logger().error(f"Ollama request failed: {exc}")


def main(args=None):
    rclpy.init(args=args)
    node = LLMNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
