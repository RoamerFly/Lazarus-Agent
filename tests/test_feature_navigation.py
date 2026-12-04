"""Generic UI-text navigation in an APK feature request."""
import base64
from contextlib import nullcontext
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent_workspace import Workspace
from feature_agent import Session, _compact_history, _loop, _text_reference_evidence, run, tool_definitions


class FeatureNavigationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "res/values").mkdir(parents=True)
        (self.root / "smali/example").mkdir(parents=True)
        (self.root / "res/values/public.xml").write_text(
            '<resources><public type="string" name="open" id="0x7f010000" /></resources>',
            encoding="utf-8")
        (self.root / "res/values/strings.xml").write_text(
            '<resources><string name="open">Open record</string></resources>', encoding="utf-8")
        (self.root / "smali/example/Screen.smali").write_text(
            ".class public Lexample/Screen;\n.method public onCreate()V\n"
            "    const/high16 v0, 0x7f010000\n.end method\n", encoding="utf-8")

    @staticmethod
    def handler_references(signature="onCreate()V"):
        return {"matches": [{"text": "Open record", "code_candidates": [{
            "path": "smali/example/Screen.smali", "method": "onCreate()V"}],
            "event_hints": [{"path": "smali/example/Screen.smali",
                             "handler_candidates": [{"signature": signature}]}]}]}

    def prefetch_handler_references(self, session, signature="onCreate()V"):
        session.workspace  # Real prefetch decodes the APK before returning static hints.
        return self.handler_references(signature)

    def test_tool_and_prefetch_expose_static_candidates_without_marking_file_read(self):
        session = Session(self.root, Path("source.apk"), self.root / "out.apk",
                          Path("tools"), 36, {}, lambda _: None, None)
        session.acceptance_steps = [{"action": "tap", "value": "Open record"},
                                    {"action": "tap", "value": "Open record"},
                                    {"action": "expect", "value": "Opened"}]
        evidence = _text_reference_evidence(session)
        self.assertEqual(len(evidence["matches"]), 1)
        self.assertEqual(evidence["matches"][0]["code_candidates"][0]["method"], "onCreate()V")
        self.assertIn("不能据此认定", evidence["interpretation"])
        self.assertEqual(session.trace[0]["tool"], "trace_text_reference")
        self.assertTrue(session.trace[0]["preflight"])
        self.assertEqual(session.workspace.read_hashes, {})
        self.assertIn("trace_text_reference",
                      {row["function"]["name"] for row in tool_definitions(False)})

    def test_run_gives_first_model_call_bounded_navigation_and_preserves_tool_access(self):
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            return {"role": "assistant", "content": "分析完成", "tool_calls": [{
                "id": "finish-1", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "analysis", "summary": "已找到界面文字的静态引用"})}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "点击 Open record 后处理记录", {
                             "url": "http://local", "model": "flash", "key": ""},
                         lambda _: None, acceptance_steps=[
                             {"action": "tap", "value": "Open record"},
                             {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(result["tool_trace"][0], {"tool": "trace_text_reference", "ok": True})
        first = json.loads(requests[0]["messages"][1]["content"])
        self.assertEqual(first["ui_text_references"]["matches"][0]["text"], "Open record")
        self.assertIn("静态方法候选", first["navigation_scope"])
        self.assertIn("trace_text_reference",
                      {row["function"]["name"] for row in requests[0]["tools"]})
        names = {row["function"]["name"] for row in requests[0]["tools"]}
        self.assertIn("list_methods", names)
        self.assertIn("read_method", names)
        self.assertIn("expand_scope", names)
        self.assertIn("localize_resources", names)
        self.assertNotIn("list_files", names)
        self.assertNotIn("search_text", names)

    def test_navigation_scope_can_expand_and_later_budget_does_not_renarrow(self):
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            names = {row["function"]["name"] for row in payload["tools"]}
            number = len(requests)
            if number == 1:
                self.assertNotIn("list_files", names)
                tool, args = "expand_scope", {
                    "reason": "静态引用只说明文字位置，还需要搜索另一处业务状态存储"}
            elif number == 2:
                self.assertIn("list_files", names)
                kwargs["observe_usage"]({"prompt_tokens": 100, "completion_tokens": 10,
                                         "total_tokens": 4000}, "stub", None)
                tool, args = "read_method", {
                    "path": "smali/example/Screen.smali", "method": "onCreate()V"}
            else:
                self.assertIn("list_files", names)
                self.assertIn("search_text", names)
                self.assertNotIn("expand_scope", names)
                tool, args = "finish", {"outcome": "analysis", "summary": "已找到业务代码"}
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": str(number), "function": {"name": tool, "arguments": json.dumps(args)}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._request", side_effect=model),
              patch.dict(os.environ, {"REVIVER_AGENT_MODEL_TOKEN_CAP": "10000"})):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "点击 Open record 后更新状态", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, acceptance_steps=[
                             {"action": "tap", "value": "Open record"},
                             {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(len(requests), 3)
        self.assertEqual(result["tool_trace"][1], {"tool": "expand_scope", "ok": True})

    def test_handler_hint_requires_precise_method_read_before_regular_navigation(self):
        requests = []

        def event_only(session):
            references = self.prefetch_handler_references(session)
            references["matches"][0]["code_candidates"] = []
            return references

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            names = {row["function"]["name"] for row in payload["tools"]}
            if len(requests) == 1:
                self.assertEqual(names, {"read_method", "list_methods", "expand_scope", "finish"})
                tool, args = "read_method", {"path": "smali/example/Screen.smali",
                                             "method": "onCreate()V"}
            else:
                self.assertIn("read_text", names)
                self.assertIn("replace_text", names)
                self.assertIn("build_apk", names)
                self.assertNotIn("list_files", names)
                tool, args = "finish", {"outcome": "analysis", "summary": "方法已核对"}
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": str(len(requests)), "function": {"name": tool,
                                                 "arguments": json.dumps(args)}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._text_reference_evidence",
                    side_effect=event_only),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "点击 Open record 后处理记录", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, acceptance_steps=[
                             {"action": "tap", "value": "Open record"},
                             {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(result["tool_trace"][0], {"tool": "read_method", "ok": True})
        self.assertEqual(len(requests), 2)

    def test_handler_hint_gate_expires_after_first_reply_without_precise_read(self):
        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        for first in ("list_methods", "no_tools"):
            with self.subTest(first=first):
                requests = []

                def model(url, payload, key, **kwargs):
                    requests.append(payload)
                    names = {row["function"]["name"] for row in payload["tools"]}
                    if len(requests) == 1:
                        self.assertEqual(names, {"read_method", "list_methods",
                                                 "expand_scope", "finish"})
                        if first == "no_tools":
                            return {"role": "assistant", "content": "需要更多线索"}
                        tool, args = "list_methods", {"path": "smali/example/Screen.smali"}
                    else:
                        self.assertIn("read_text", names)
                        self.assertIn("replace_text", names)
                        self.assertNotIn("list_files", names)
                        self.assertIn("首轮未读取事件方法候选", json.dumps(
                            payload["messages"], ensure_ascii=False))
                        tool, args = "finish", {"outcome": "analysis", "summary": "继续检查代码"}
                    return {"role": "assistant", "content": "", "tool_calls": [{
                        "id": str(len(requests)), "function": {"name": tool,
                                                       "arguments": json.dumps(args)}}]}

                with (patch("feature_agent.inspect_package", return_value=facts),
                      patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
                      patch("feature_agent._text_reference_evidence",
                            side_effect=self.prefetch_handler_references),
                      patch("feature_agent._request", side_effect=model)):
                    result = run(Path("source.apk"), self.root / f"{first}-candidate.apk",
                                 Path("tools"), 36, "source", "点击 Open record 后处理记录", {
                                     "url": "http://local", "model": "stub", "key": ""},
                                 lambda _: None, acceptance_steps=[
                                     {"action": "tap", "value": "Open record"},
                                     {"action": "expect", "value": "Opened"}])
                self.assertEqual(result["outcome"], "analysis")
                self.assertEqual(len(requests), 2)

    def test_resource_request_can_expand_handler_hint_and_keep_full_tools(self):
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            names = {row["function"]["name"] for row in payload["tools"]}
            number = len(requests)
            if number == 1:
                self.assertNotIn("read_text", names)
                self.assertIn("资源或布局", json.dumps(payload["messages"], ensure_ascii=False))
                tool, args = "expand_scope", {
                    "reason": "本需求只修改文字和布局，静态点击回调无关，需要读取资源文件"}
            elif number == 2:
                self.assertIn("list_files", names)
                kwargs["observe_usage"]({"prompt_tokens": 3900, "completion_tokens": 100,
                                         "total_tokens": 4000}, "stub", None)
                tool, args = "read_method", {"path": "smali/example/Screen.smali",
                                             "method": "onCreate()V"}
            else:
                self.assertIn("list_files", names)
                self.assertIn("search_text", names)
                self.assertNotIn("expand_scope", names)
                tool, args = "finish", {"outcome": "analysis", "summary": "已恢复完整检索"}
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": str(number), "function": {"name": tool,
                                              "arguments": json.dumps(args)}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._text_reference_evidence",
                    side_effect=self.prefetch_handler_references),
              patch("feature_agent._request", side_effect=model),
              patch.dict(os.environ, {"REVIVER_AGENT_MODEL_TOKEN_CAP": "10000"})):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "修改 Open record 的文字和布局", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, acceptance_steps=[
                             {"action": "tap", "value": "Open record"},
                             {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(result["tool_trace"][0], {"tool": "expand_scope", "ok": True})
        self.assertEqual(len(requests), 3)

    def test_handler_hint_long_or_stale_method_can_recover_with_read_text(self):
        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        for case in ("stale", "long"):
            with self.subTest(case=case):
                if case == "long":
                    (self.root / "smali/example/Screen.smali").write_text(
                        ".class public Lexample/Screen;\n.method public large()V\n"
                        "    .locals 0\n" + "    nop\n" * 4000 +
                        ".end method\n", encoding="utf-8")
                signature = "missing()V" if case == "stale" else "large()V"
                requests = []

                def model(url, payload, key, **kwargs):
                    requests.append(payload)
                    names = {row["function"]["name"] for row in payload["tools"]}
                    if len(requests) == 1:
                        self.assertNotIn("read_text", names)
                        tool, args = "read_method", {"path": "smali/example/Screen.smali",
                                                     "method": signature}
                    else:
                        self.assertIn("read_text", names)
                        self.assertIn("expand_scope", names)
                        self.assertIn("候选方法", json.dumps(payload["messages"], ensure_ascii=False))
                        tool, args = "finish", {"outcome": "analysis", "summary": "继续分段定位"}
                    return {"role": "assistant", "content": "", "tool_calls": [{
                        "id": str(len(requests)), "function": {"name": tool,
                                                       "arguments": json.dumps(args)}}]}

                with (patch("feature_agent.inspect_package", return_value=facts),
                      patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
                      patch("feature_agent._text_reference_evidence",
                            side_effect=lambda session: self.prefetch_handler_references(
                                session, signature)),
                      patch("feature_agent._request", side_effect=model)):
                    result = run(Path("source.apk"), self.root / f"{case}-candidate.apk",
                                 Path("tools"), 36, "source", "点击 Open record 后处理记录", {
                                     "url": "http://local", "model": "stub", "key": ""},
                                 lambda _: None, acceptance_steps=[
                                     {"action": "tap", "value": "Open record"},
                                     {"action": "expect", "value": "Opened"}])
                self.assertEqual(result["outcome"], "analysis")
                self.assertEqual(result["tool_trace"][0]["ok"], case == "long")
                self.assertEqual(len(requests), 2)

    def test_handler_hint_runtime_feedback_does_not_force_method_gate(self):
        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            names = {row["function"]["name"] for row in payload["tools"]}
            self.assertIn("list_files", names)
            self.assertIn("read_text", names)
            self.assertNotIn("expand_scope", names)
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": "done", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "analysis", "summary": "先查看运行问题"})}}]}

        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._text_reference_evidence",
                    side_effect=self.prefetch_handler_references),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "运行中偶尔报错", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, runtime_context={"error": "intermittent"},
                         acceptance_steps=[{"action": "tap", "value": "Open record"},
                                           {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(len(requests), 1)

    def test_resume_without_edits_keeps_prefetch_but_full_toolset(self):
        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            names = {row["function"]["name"] for row in payload["tools"]}
            self.assertIn("read_text", names)
            self.assertIn("read_method", names)
            self.assertIn("list_files", names)
            self.assertNotIn("expand_scope", names)
            self.assertIn("ui_text_references", json.loads(payload["messages"][1]["content"]))
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": "done", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "analysis", "summary": "依据已有轨迹继续检查"})}}]}

        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._resume_draft", return_value=[]),
              patch("feature_agent._text_reference_evidence",
                    side_effect=self.prefetch_handler_references),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "继续检查 Open record", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, resume_trace=Path("old-trace.json"),
                         acceptance_steps=[{"action": "tap", "value": "Open record"},
                                           {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertEqual(len(requests), 1)

    def test_same_reply_screen_capture_is_recorded_before_finish_returns(self):
        class Tester:
            def capture_screen(self):
                return {"jpeg": b"\xff\xd8\xffsample", "width": 1, "height": 1}

        session = Session(self.root, Path("source.apk"), self.root / "candidate.apk",
                          Path("tools"), 36, {}, lambda _: None, Tester())
        session.vision_enabled = True
        session.artifact = self.root / "signed.apk"
        session.built_revision = session.workspace.revision
        session.build_report = {"sha256": "a" * 64}
        session.device_report = {"installed_sha256": "a" * 64}
        messages = [{"role": "system", "content": "rules"},
                    {"role": "user", "content": "check screen"}]

        def model(url, payload, key, **kwargs):
            names = {row["function"]["name"] for row in payload["tools"]}
            self.assertIn("capture_screen", names)
            return {"role": "assistant", "content": "", "tool_calls": [
                {"id": "image", "function": {"name": "capture_screen", "arguments": "{}"}},
                {"id": "done", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "analysis", "summary": "已查看截图"})}}]}

        with patch("feature_agent._request", side_effect=model):
            _loop(session, messages, tool_definitions(True, vision_available=True),
                  {"url": "http://local", "model": "stub", "key": ""}, lambda _: None)
        self.assertTrue(session.finished)
        self.assertEqual(len(session.screen_captures), 1)
        self.assertTrue(any(isinstance(row.get("content"), list) and any(
            part.get("type") == "image_url" for part in row["content"])
            for row in messages if row.get("role") == "user"))

    def test_runtime_feedback_does_not_hide_full_toolset(self):
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            return {"role": "assistant", "content": "", "tool_calls": [{
                "id": "done", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "analysis", "summary": "先核对运行问题"})}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "Open record 偶尔报错", {
                             "url": "http://local", "model": "stub", "key": ""},
                         lambda _: None, runtime_context={"message": "intermittent error"},
                         acceptance_steps=[{"action": "tap", "value": "Open record"},
                                           {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "analysis")
        self.assertIn("list_files", {row["function"]["name"] for row in requests[0]["tools"]})
        first = json.loads(requests[0]["messages"][1]["content"])
        self.assertIn("ui_text_references", first)
        self.assertNotIn("navigation_scope", first)

    def test_missing_static_method_and_screenshot_leave_full_tools_available(self):
        for screenshot in (False, True):
            with self.subTest(screenshot=screenshot):
                requests = []

                def model(url, payload, key, **kwargs):
                    requests.append(payload)
                    return {"role": "assistant", "content": "", "tool_calls": [{
                        "id": "done", "function": {"name": "finish", "arguments": json.dumps({
                            "outcome": "analysis", "summary": "核对界面证据"})}}]}

                facts = {"sha256": "source", "package": "example", "min_sdk": 2,
                         "target_sdk": 24}
                image = ("data:image/png;base64," + base64.b64encode(
                    b"\x89PNG\r\n\x1a\nfake").decode("ascii")) if screenshot else None
                label = "Open record" if screenshot else "Missing label"
                with (patch("feature_agent.inspect_package", return_value=facts),
                      patch("feature_agent.decoded_apk", return_value=nullcontext(self.root)),
                      patch("feature_agent._request", side_effect=model)):
                    result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                                 36, "source", f"检查 {label}", {
                                     "url": "http://local", "model": "stub", "key": ""},
                                 lambda _: None, feedback_image=image,
                                 acceptance_steps=[{"action": "tap", "value": label},
                                                   {"action": "expect", "value": "Opened"}])
                self.assertEqual(result["outcome"], "analysis")
                names = {row["function"]["name"] for row in requests[0]["tools"]}
                self.assertIn("list_files", names)
                self.assertIn("search_text", names)
                self.assertNotIn("expand_scope", names)

    def test_prefetch_prioritizes_method_and_exposes_more_static_candidates(self):
        session = Session(self.root, Path("source.apk"), self.root / "out.apk",
                          Path("tools"), 36, {}, lambda _: None, None)
        session.acceptance_steps = [{"action": "tap", "value": "Open record"}]
        rows = [{"kind": "resource_id", "path": f"smali/example/R$string{i}.smali",
                 "line": i, "method": None} for i in range(6)]
        rows.append({"kind": "resource_id", "path": "smali/example/Screen.smali",
                     "line": 7, "method": "onCreate()V"})
        with patch.object(session, "dispatch", return_value={
                "resource_matches": [], "candidates": rows, "next_offset": None,
                "scan_limited": False}):
            evidence = _text_reference_evidence(session)
        match = evidence["matches"][0]
        self.assertEqual(match["code_candidates"][0]["method"], "onCreate()V")
        self.assertEqual(match["next_offset"], 5)
        self.assertEqual(match["additional_candidates_on_page"], 2)
        self.assertIn("静态定位", evidence["interpretation"])

    def test_prefetch_bounds_handler_preview_and_deduplicates_across_labels(self):
        session = Session(self.root, Path("source.apk"), self.root / "out.apk",
                          Path("tools"), 36, {}, lambda _: None, None)
        session.acceptance_steps = [{"action": "tap", "value": "Open record"},
                                    {"action": "tap", "value": "Close record"}]
        path = "smali/example/Screen.smali"
        result = {"resource_matches": [], "candidates": [{"path": path,
                  "method": "onCreate()V", "kind": "resource_id", "line": 3}],
                  "event_hints": [{"path": path, "reference_methods": ["onCreate()V"],
                   "listener_registrations": ["setOnClickListener"],
                   "handler_candidates": [{"signature": f"lambda$onCreate${i}()V",
                    "start_line": i * 10, "end_line": i * 10 + 3,
                    "body_preview": "x" * 1100, "truncated": False} for i in range(3)]}],
                  "next_offset": None, "scan_limited": False,
                  "files_scanned": 3, "bytes_scanned": 4000}
        with patch.object(session, "dispatch", return_value=result):
            evidence = _text_reference_evidence(session)
        first, second = evidence["matches"]
        self.assertEqual(len(first["event_hints"]), 1)
        self.assertEqual(len(first["event_hints"][0]["handler_candidates"]), 2)
        self.assertTrue(all(len(row["body_preview"]) == 700 and row["truncated"]
                            for row in first["event_hints"][0]["handler_candidates"]))
        self.assertEqual(second["event_hints"][0]["handler_candidates"][0]["signature"],
                         "lambda$onCreate$2()V")
        self.assertIn("编辑前须用 read_method", first["event_hints"][0]["interpretation"])

    def test_large_first_scan_skips_optional_second_automatic_label(self):
        session = Session(self.root, Path("source.apk"), self.root / "out.apk",
                          Path("tools"), 36, {}, lambda _: None, None)
        session.acceptance_steps = [{"action": "tap", "value": "Open record"},
                                    {"action": "tap", "value": "Close record"}]
        first = {"resource_matches": [{"path": "res/values/strings.xml", "line": 1,
                                       "name": "open", "id": "0x7f010000"}],
                 "candidates": [], "next_offset": None, "scan_limited": False,
                 "files_scanned": 2001, "bytes_scanned": 100}
        with patch.object(session, "dispatch", return_value=first) as dispatch:
            evidence = _text_reference_evidence(session)
        dispatch.assert_called_once_with("trace_text_reference", {"query": "Open record"})
        self.assertTrue(evidence["second_label_skipped"])
        self.assertIn("trace_text_reference", evidence["note"])
        self.assertEqual([row["arguments"]["query"] for row in session.trace], ["Open record"])

    def test_prefetch_decode_failure_is_bounded_and_model_can_finish_analysis(self):
        requests = []

        def model(url, payload, key, **kwargs):
            requests.append(payload)
            return {"role": "assistant", "content": "解包受阻", "tool_calls": [{
                "id": "finish-1", "function": {"name": "finish", "arguments": json.dumps({
                    "outcome": "needs_input", "summary": "静态解包失败，需要可解包的 APK"})}}]}

        facts = {"sha256": "source", "package": "example", "min_sdk": 2, "target_sdk": 24}
        with (patch("feature_agent.inspect_package", return_value=facts),
              patch("feature_agent.decoded_apk", side_effect=RuntimeError("private path and detail")),
              patch("feature_agent._request", side_effect=model)):
            result = run(Path("source.apk"), self.root / "candidate.apk", Path("tools"),
                         36, "source", "点击 Open record 后处理记录", {
                             "url": "http://local", "model": "flash", "key": ""},
                         lambda _: None, acceptance_steps=[
                             {"action": "tap", "value": "Open record"},
                             {"action": "expect", "value": "Opened"}])
        self.assertEqual(result["outcome"], "needs_input")
        self.assertEqual(result["tool_trace"][0], {"tool": "trace_text_reference", "ok": False})
        self.assertEqual(len(requests), 1)
        self.assertNotIn("ui_text_references", json.loads(requests[0]["messages"][1]["content"]))
        trace = (self.root / "agent-trace.json").read_text(encoding="utf-8")
        self.assertNotIn("private path and detail", trace)
        self.assertIn("RuntimeError", trace)

    def test_budget_compaction_keeps_bounded_crash_location_after_phase_hint(self):
        messages = [{"role": "system", "content": "rules"},
                    {"role": "user", "content": "fix crash"},
                    {"role": "user", "content": "本轮模型预算上限为 50000 tokens"},
                    {"role": "user", "content": "预算引导实施阶段：read code"},
                    {"role": "user", "content": "异常栈预定位：" + "X" * 10000}]
        for index in range(4):
            messages.extend([{"role": "assistant", "content": str(index)},
                             {"role": "tool", "content": "result"}])
        trace = [{"tool": "read_stack_frame", "preflight": True, "ok": True,
                  "arguments": {"class_name": "example.Screen", "method": "onTick",
                                "source_line": 23},
                  "result": {"path": "smali/example/Screen.smali", "smali_line": 57,
                             "sha256": "a" * 64}}]
        _compact_history(messages, trace)
        body = json.dumps(messages, ensure_ascii=False)
        self.assertIn("example.Screen", body)
        self.assertIn("onTick", body)
        self.assertIn("smali/example/Screen.smali", body)
        self.assertNotIn("X" * 100, body)
        self.assertLess(len(body), 4000)


if __name__ == "__main__":
    unittest.main()
