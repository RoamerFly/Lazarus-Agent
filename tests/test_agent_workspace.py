"""Bounded static navigation from visible APK text to decoded source."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import agent_workspace
from agent_workspace import Workspace, digest


class TextReferenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.workspace = Workspace(self.root)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_resource_text_maps_public_id_to_smali_method(self):
        self.write("res/values/public.xml", '<resources><public type="string" name="action" id="0x7f010000" /></resources>')
        resource = self.write("res/values/strings.xml", '<resources>\n  <string name="action">Open record</string>\n</resources>')
        source = self.write("smali/example/Screen.smali", ".class public Lexample/Screen;\n"
                            ".method public onCreate()V\n"
                            "    const/high16 v0, 0x7f010000\n"
                            "    invoke-virtual {p0, v0}, Landroid/widget/Button;->setText(I)V\n"
                            ".end method\n")
        result = self.workspace.trace_text_reference("Open record")
        self.assertEqual(result["resource_matches"][0]["id"], "0x7f010000")
        self.assertEqual(result["resource_matches"][0]["line"], 2)
        self.assertEqual(result["resource_matches"][0]["sha256"], digest(resource.read_bytes()))
        candidate = result["candidates"][0]
        self.assertEqual((candidate["kind"], candidate["resource"], candidate["line"], candidate["method"]),
                         ("resource_id", "string/action", 3, "onCreate()V"))
        self.assertEqual(candidate["sha256"], digest(source.read_bytes()))
        self.assertIn("setText", candidate["context"])
        self.assertIn("静态候选", result["interpretation"])
        self.assertNotIn("click_handler", candidate)

    def test_label_reference_suggests_bounded_same_class_listener_methods(self):
        self.write("res/values/public.xml", '<resources><public type="string" '
                   'name="action" id="0x7f010000" /></resources>')
        self.write("res/values/strings.xml", '<resources><string name="action">Open record</string></resources>')
        source = self.write("smali/example/Screen.smali", ".class public Lexample/Screen;\n"
            ".method public onCreate()V\n"
            "    const v0, 0x7f010000\n"
            "    invoke-virtual {v1, v0}, Landroid/widget/Button;->setText(I)V\n"
            "    invoke-virtual {v1, v2}, Landroid/widget/Button;->setOnClickListener(Landroid/view/View$OnClickListener;)V\n"
            ".end method\n"
            ".method private synthetic lambda$onCreate$0(Landroid/view/View;)V\n"
            "    add-int/lit8 v0, v0, 0x1\n"
            "    return-void\n.end method\n"
            ".method private synthetic lambda$onCreate$1(Landroid/view/View;)V\n"
            "    sub-int/lit8 v0, v0, 0x1\n"
            "    return-void\n.end method\n")
        self.write("smali/other/Unrelated.smali", ".method public onClick(Landroid/view/View;)V\n"
                   "    return-void\n.end method\n")
        result = self.workspace.trace_text_reference("Open record")
        self.assertEqual(len(result["event_hints"]), 1)
        hint = result["event_hints"][0]
        self.assertEqual(hint["path"], "smali/example/Screen.smali")
        self.assertEqual(hint["sha256"], digest(source.read_bytes()))
        self.assertEqual(hint["reference_methods"], ["onCreate()V"])
        self.assertEqual(hint["listener_registrations"], ["setOnClickListener"])
        self.assertEqual([row["signature"] for row in hint["handler_candidates"]],
                         ["lambda$onCreate$0(Landroid/view/View;)V",
                          "lambda$onCreate$1(Landroid/view/View;)V"])
        self.assertIn("add-int", hint["handler_candidates"][0]["body_preview"])
        self.assertIn("sub-int", hint["handler_candidates"][1]["body_preview"])
        self.assertIn("不能证明", hint["interpretation"])
        self.assertEqual(self.workspace.read_hashes, {})

    def test_unrelated_same_class_lambda_without_listener_is_not_suggested(self):
        self.write("res/values/public.xml", '<resources><public type="string" '
                   'name="action" id="0x7f010000" /></resources>')
        self.write("res/values/strings.xml", '<resources><string name="action">Open record</string></resources>')
        self.write("smali/example/Screen.smali", ".method public onCreate()V\n"
                   "    const v0, 0x7f010000\n.end method\n"
                   ".method private synthetic lambda$onCreate$0()V\n"
                   "    return-void\n.end method\n")
        hint = self.workspace.trace_text_reference("Open record")["event_hints"][0]
        self.assertEqual(hint["listener_registrations"], [])
        self.assertEqual(hint["handler_candidates"], [])

    def test_inline_smali_and_asset_text_without_resource(self):
        self.write("smali/example/Screen.smali", ".method public show()V\n"
                   '    const-string v0, "Open archived record"\n.end method\n')
        self.write("assets/help.json", '{"label":"Open archived record"}')
        result = self.workspace.trace_text_reference("Open archived record")
        self.assertEqual(result["resource_matches"], [])
        self.assertEqual({row["kind"] for row in result["candidates"]}, {"inline_text"})
        self.assertEqual({row["path"] for row in result["candidates"]},
                         {"smali/example/Screen.smali", "assets/help.json"})
        smali = next(row for row in result["candidates"] if row["path"].endswith(".smali"))
        self.assertEqual(smali["method"], "show()V")

    def test_missing_public_xml_still_finds_symbolic_reference(self):
        self.write("res/values/strings.xml", '<resources><string name="action">Open record</string></resources>')
        self.write("smali/example/Screen.smali", ".method public show()V\n"
                   "    sget v0, Lexample/R$string;->action:I\n.end method\n")
        self.write("res/layout/main.xml", '<Button android:text="@string/action" />')
        result = self.workspace.trace_text_reference("Open record")
        self.assertIsNone(result["resource_matches"][0]["id"])
        self.assertEqual(result["candidates"][0]["kind"], "resource_symbol")
        self.assertEqual(result["candidates"][0]["resource"], "string/action")
        self.assertEqual({row["path"] for row in result["candidates"]},
                         {"smali/example/Screen.smali", "res/layout/main.xml"})

    def test_exact_visible_text_precedes_earlier_partial_matches_under_cap(self):
        partials = [f'  <string name="replay_{index}">Replay item {index}</string>'
                    for index in range(16)]
        self.write("res/values/strings.xml", "<resources>\n" + "\n".join(partials) +
                   '\n  <string name="play"> Play </string>\n</resources>')
        self.write("res/values/public.xml", '<resources><public type="string" '
                   'name="play" id="0x7f010017" /></resources>')
        self.write("smali/example/Screen.smali", ".method public onCreate()V\n"
                   "    const v0, 0x7f010017\n.end method\n")
        result = self.workspace.trace_text_reference("Play")
        self.assertEqual(len(result["resource_matches"]), 16)
        self.assertEqual(result["resource_matches"][0]["name"], "play")
        self.assertTrue(result["resource_limited"])
        self.assertEqual(result["candidates"][0]["resource"], "string/play")

    def test_last_allowed_page_does_not_offer_invalid_next_offset(self):
        self.write("smali/example/Many.smali", ".method public show()V\n" +
                   ''.join(f'    const-string v0, "Repeat label {index}"\n'
                           for index in range(220)) + ".end method\n")
        result = self.workspace.trace_text_reference("Repeat label", offset=200)
        self.assertEqual(len(result["candidates"]), 12)
        self.assertIsNone(result["next_offset"])
        self.assertTrue(result["scan_limited"])

    def test_no_hit_and_invalid_query(self):
        result = self.workspace.trace_text_reference("Absent label")
        self.assertEqual(result["resource_matches"], [])
        self.assertEqual(result["candidates"], [])
        self.assertIsNone(result["next_offset"])
        for query in ("x", " open", "open ", "bad\nlabel", "bad\0label", "x" * 121):
            with self.subTest(query=query), self.assertRaises(ValueError):
                self.workspace.trace_text_reference(query)
        for offset in (-1, True, 201):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.workspace.trace_text_reference("label", offset)

    def test_page_and_file_budget_are_reported(self):
        self.write("smali/example/Screen.smali", ".method public show()V\n" +
                   ''.join(f'    const-string v0, "Sample label {number}"\n' for number in range(14)) +
                   ".end method\n")
        first = self.workspace.trace_text_reference("Sample label")
        second = self.workspace.trace_text_reference("Sample label", offset=12)
        self.assertEqual(len(first["candidates"]), 12)
        self.assertEqual(first["next_offset"], 12)
        self.assertEqual(len(second["candidates"]), 2)
        self.assertIsNone(second["next_offset"])
        with patch.object(agent_workspace, "MAX_REFERENCE_FILES", 0):
            limited = self.workspace.trace_text_reference("Sample label")
        self.assertTrue(limited["scan_limited"])
        self.assertEqual(limited["files_scanned"], 0)
        self.assertEqual(limited["candidates"], [])
        with patch.object(agent_workspace, "MAX_REFERENCE_BYTES", 0):
            limited = self.workspace.trace_text_reference("Sample label")
        self.assertTrue(limited["scan_limited"])
        self.assertEqual(limited["bytes_scanned"], 0)

    def test_linked_source_is_not_read(self):
        with tempfile.TemporaryDirectory() as external:
            outside = Path(external) / "outside.smali"
            outside.write_text('const-string v0, "Secret label"', encoding="utf-8")
            linked = self.root / "smali/example/Linked.smali"
            linked.parent.mkdir(parents=True)
            try:
                linked.symlink_to(outside)
            except OSError:
                self.skipTest("当前 Windows 配置不允许创建符号链接")
            result = self.workspace.trace_text_reference("Secret label")
            self.assertEqual(result["candidates"], [])

    def test_existing_fixture_resource_value_is_located(self):
        source = (Path(__file__).resolve().parents[1] /
                  "fixtures/umbrella-desk/res/values/strings.xml")
        self.write("res/values/strings.xml", source.read_text(encoding="utf-8"))
        self.write("res/values/public.xml", '<resources><public type="string" '
                   'name="borrow" id="0x7f010000" /></resources>')
        self.write("smali/example/Screen.smali", ".method public onCreate()V\n"
                   "    const/high16 v0, 0x7f010000\n.end method\n")
        result = self.workspace.trace_text_reference("Lend one umbrella")
        self.assertEqual(result["resource_matches"][0]["name"], "borrow")
        self.assertEqual(result["candidates"][0]["method"], "onCreate()V")


class BatchEditSafetyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.workspace = Workspace(self.root)
        self.name = "smali/example/Screen.smali"
        self.source = self.root / self.name
        self.source.parent.mkdir(parents=True, exist_ok=True)
        self.source.write_text("first\nsecond\nthird\n", encoding="utf-8")

    def test_same_reply_can_refresh_successive_own_edits(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            first = self.workspace.replace_text(self.name, original, "first", "FIRST")
            with self.assertRaisesRegex(ValueError, "请先读取当前文件"):
                self.workspace.replace_text(self.name, original, "second", "SECOND")
            self.assertEqual(self.workspace.refresh_after_batch_edit(self.name, original, token),
                             first["sha256"])
            second = self.workspace.replace_text(self.name, first["sha256"], "second", "SECOND")
            self.assertEqual(self.workspace.refresh_after_batch_edit(self.name, original, token),
                             second["sha256"])
            self.workspace.replace_text(self.name, second["sha256"], "third", "THIRD")
        finally:
            self.workspace.end_tool_batch(token)
        self.assertEqual(self.source.read_text(encoding="utf-8"), "FIRST\nSECOND\nTHIRD\n")

    def test_same_reply_rebases_disjoint_equal_length_line_edits(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            first = self.workspace.replace_lines(self.name, original, 1, 1, "FIRST")
            with self.assertRaisesRegex(ValueError, "请先读取当前文件"):
                self.workspace.replace_lines(self.name, original, 3, 3, "THIRD")
            current = self.workspace.refresh_after_batch_line_edit(
                self.name, original, 3, 3, token)
            self.assertEqual(current, first["sha256"])
            second = self.workspace.replace_lines(self.name, current, 3, 3, "THIRD")
            self.assertEqual(second["sha256"], digest(self.source.read_bytes()))
        finally:
            self.workspace.end_tool_batch(token)
        self.assertEqual(self.source.read_text(encoding="utf-8"), "FIRST\nsecond\nTHIRD\n")

    def test_same_reply_line_rebase_preserves_crlf(self):
        self.source.write_bytes(b"first\r\nsecond\r\nthird\r\n")
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_lines(self.name, original, 1, 1, "FIRST")
            current = self.workspace.refresh_after_batch_line_edit(
                self.name, original, 3, 3, token)
            self.workspace.replace_lines(self.name, current, 3, 3, "THIRD")
        finally:
            self.workspace.end_tool_batch(token)
        self.assertEqual(self.source.read_bytes(), b"FIRST\r\nsecond\r\nTHIRD\r\n")

    def test_line_rebase_rejects_shift_and_overlapping_prior_edit(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_lines(self.name, original, 1, 1, "FIRST\ninserted")
            with self.assertRaisesRegex(ValueError, "影响行号"):
                self.workspace.refresh_after_batch_line_edit(self.name, original, 3, 3, token)
        finally:
            self.workspace.end_tool_batch(token)

        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_lines(self.name, original, 3, 3, "SECOND")
            with self.assertRaisesRegex(ValueError, "目标行"):
                self.workspace.refresh_after_batch_line_edit(self.name, original, 3, 3, token)
        finally:
            self.workspace.end_tool_batch(token)

    def test_line_rebase_rejects_external_change_and_later_reply(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_lines(self.name, original, 1, 1, "FIRST")
            self.source.write_text("external\nsecond\nthird\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "发生变化"):
                self.workspace.refresh_after_batch_line_edit(self.name, original, 3, 3, token)
        finally:
            self.workspace.end_tool_batch(token)

        current = self.workspace.read_text(self.name)["sha256"]
        old_token = self.workspace.begin_tool_batch()
        self.workspace.replace_lines(self.name, current, 1, 1, "FIRST")
        self.workspace.end_tool_batch(old_token)
        new_token = self.workspace.begin_tool_batch()
        try:
            with self.assertRaisesRegex(ValueError, "批次无效"):
                self.workspace.refresh_after_batch_line_edit(self.name, current, 3, 3, old_token)
            with self.assertRaisesRegex(ValueError, "没有对应的前序编辑"):
                self.workspace.refresh_after_batch_line_edit(self.name, current, 3, 3, new_token)
        finally:
            self.workspace.end_tool_batch(new_token)

    def test_line_rebase_after_text_edit_requires_stable_coordinates(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_text(self.name, original, "first", "FIRST")
            current = self.workspace.refresh_after_batch_line_edit(
                self.name, original, 3, 3, token)
            self.workspace.replace_lines(self.name, current, 3, 3, "THIRD")
        finally:
            self.workspace.end_tool_batch(token)

        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_text(self.name, original, "FIRST\nsecond", "first\nSECOND")
            with self.assertRaisesRegex(ValueError, "影响行号"):
                self.workspace.refresh_after_batch_line_edit(self.name, original, 3, 3, token)
        finally:
            self.workspace.end_tool_batch(token)

    def test_external_change_after_own_write_is_not_rebased(self):
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_text(self.name, original, "first", "FIRST")
            self.source.write_text("external\nsecond\nthird\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "发生变化"):
                self.workspace.refresh_after_batch_edit(self.name, original, token)
            with self.assertRaisesRegex(ValueError, "请先读取当前文件"):
                self.workspace.replace_text(self.name, original, "second", "SECOND")
        finally:
            self.workspace.end_tool_batch(token)
        self.assertEqual(self.source.read_text(encoding="utf-8"), "external\nsecond\nthird\n")

    def test_old_sha_cannot_be_reused_in_later_reply(self):
        original = self.workspace.read_text(self.name)["sha256"]
        old_token = self.workspace.begin_tool_batch()
        self.workspace.replace_text(self.name, original, "first", "FIRST")
        self.workspace.end_tool_batch(old_token)
        new_token = self.workspace.begin_tool_batch()
        try:
            with self.assertRaisesRegex(ValueError, "批次无效"):
                self.workspace.refresh_after_batch_edit(self.name, original, old_token)
            with self.assertRaisesRegex(ValueError, "没有对应的前序编辑"):
                self.workspace.refresh_after_batch_edit(self.name, original, new_token)
            with self.assertRaisesRegex(ValueError, "请先读取当前文件"):
                self.workspace.replace_text(self.name, original, "second", "SECOND")
        finally:
            self.workspace.end_tool_batch(new_token)

    def test_rebase_does_not_skip_exact_unique_old_text(self):
        self.source.write_text("same\nsame\nother\n", encoding="utf-8")
        original = self.workspace.read_text(self.name)["sha256"]
        token = self.workspace.begin_tool_batch()
        try:
            self.workspace.replace_text(self.name, original, "other", "OTHER")
            current = self.workspace.refresh_after_batch_edit(self.name, original, token)
            with self.assertRaisesRegex(ValueError, "原文必须唯一匹配"):
                self.workspace.replace_text(self.name, current, "same", "SAME")
        finally:
            self.workspace.end_tool_batch(token)
        self.assertEqual(self.source.read_text(encoding="utf-8"), "same\nsame\nOTHER\n")


if __name__ == "__main__":
    unittest.main()
