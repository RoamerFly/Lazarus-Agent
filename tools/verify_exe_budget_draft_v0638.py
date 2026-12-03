"""Exercise EXE budget fallback using real Flash edits and a local no-edit stub.

The stub only reports token exhaustion after the resumed draft's build check.
It neither authors the two edits nor calls finish. The workbench runs the
unchanged independent Android 16 acceptance steps afterward.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import verify_exe_sensor_draft_checkpoint_v0636 as trial


class BudgetStub(trial.FinishStub):
    label = "local-budget-stub"

    def do_POST(self):
        cls = type(self)
        try:
            if self.path != "/chat/completions" or cls.calls:
                raise ValueError("Unexpected stub call")
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            checkpoint = next((item for item in payload["messages"] if
                               item.get("role") == "user" and
                               "恢复草稿后的自动构建检查" in str(item.get("content"))), None)
            if checkpoint is None:
                raise ValueError("Automatic build checkpoint missing")
            content = str(checkpoint["content"])
            evidence = json.loads(content[content.index("{"):content.rindex("。请检查结果")])
            if evidence.get("ok") is not True or evidence["result"].get("built") is not True:
                raise ValueError("Real draft did not build")
            cls.checkpoint_sha = evidence["result"]["sha256"]
            changed = {item["path"] for item in evidence["result"].get("changed_files", [])}
            if changed != {"smali/de/onyxbits/sensorreadout/ReadoutActivity.smali",
                           "smali/de/onyxbits/sensorreadout/OverviewActivity.smali"}:
                raise ValueError("Edits differ from real Flash draft")
            reply = {"id": "budget-stub", "object": "chat.completion", "model": "local-budget-stub",
                     "usage": {"prompt_tokens": 250_000, "completion_tokens": 0,
                               "total_tokens": 250_000},
                     "choices": [{"index": 0, "finish_reason": "stop", "message": {
                         "role": "assistant", "content": "本轮模型预算已用尽。"}}]}
            data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
            cls.calls += 1
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            cls.error = type(exc).__name__ + ": " + str(exc)[:300]
            self.send_error(500, "Budget stub rejected checkpoint")


if __name__ == "__main__":
    trial.FinishStub = BudgetStub
    trial.DEFAULT_OUT = trial.ROOT / "build/f01-v0638-sensor-budget-auto-draft-exe"
    sys.argv[0] = str(Path(__file__))
    trial.main()
