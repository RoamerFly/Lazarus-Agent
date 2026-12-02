import hashlib
from pathlib import Path
import tempfile
import unittest
from fastapi import HTTPException

from repair_history import archive_version, record_feedback


class HistoryTests(unittest.TestCase):
    def test_feedback_without_image_does_not_claim_screenshot(self):
        with tempfile.TemporaryDirectory() as data:
            state = {"messages": []}
            record_feedback(Path(data), state, {"kind": "issue", "text": "进入详情时闪退"})
            self.assertEqual(state["messages"][-1]["text"],
                             "已记录问题。可继续修复，或补充复现步骤。")

    def test_retry_keeps_old_bytes_and_resolves_related_issue(self):
        with tempfile.TemporaryDirectory() as data:
            root=Path(data)
            def export(content):
                (root/"candidate.apk").write_bytes(content)
                return {"file":"candidate.apk","sha256":hashlib.sha256(content).hexdigest(),"level":"指定操作已验证"}
            state={"export":export(b"first")}
            archive_version(root,state)
            record_feedback(root,state,{"kind":"issue","version":1,"text":"点击“读取”后应显示“完成”，实际闪退。"})
            self.assertEqual(state["pending_feedback"]["task"],{"tap":"读取","expect":"完成"})
            state["attempt_feedback"]=state["pending_feedback"]["id"]
            state["export"]=export(b"second")
            archive_version(root,state)
            archive_version(root,state)
            self.assertEqual(len(state["versions"]),2)
            self.assertEqual((root/"versions/1.apk").read_bytes(),b"first")
            record_feedback(root,state,{"kind":"works","version":2,"text":"复测通过"})
            self.assertNotIn("pending_feedback",state)
            self.assertEqual(state["versions"][1]["phone"],"用户确认可运行")

    def test_unverified_file_and_nonexistent_version_are_rejected(self):
        with tempfile.TemporaryDirectory() as data:
            root=Path(data)
            (root/"candidate.apk").write_bytes(b"bad")
            state={"export":{"file":"candidate.apk","sha256":"0"*64,"level":"test"}}
            with self.assertRaises(ValueError):
                archive_version(root,state)
            self.assertFalse(list((root/"versions").glob("*.apk")))
            with self.assertRaises(HTTPException):
                record_feedback(root,state,{"text":"好了","kind":"works","version":99})

    def test_archived_version_keeps_multi_target_acceptance_scope(self):
        with tempfile.TemporaryDirectory() as data:
            root=Path(data)
            content=b"matrix"
            (root/"candidate.apk").write_bytes(content)
            state={"export":{"file":"candidate.apk","sha256":hashlib.sha256(content).hexdigest(),"level":"启动已验证",
                             "verified_targets":[34,36]},
                   "compatibility":{"artifact_api":36,"targets":[34,36],"status":"passed"}}
            archive_version(root,state)
            self.assertEqual(state["versions"][0]["compatibility"],
                             {"artifact_api":36,"targets":[34,36],"status":"passed"})

    def test_same_bytes_keep_separate_matrix_scopes(self):
        with tempfile.TemporaryDirectory() as data:
            root=Path(data)
            content=b"same"
            (root/"candidate.apk").write_bytes(content)
            export={"file":"candidate.apk","sha256":hashlib.sha256(content).hexdigest(),"level":"启动已验证"}
            state={"export":export,"compatibility":{"artifact_api":36,"targets":[36],"status":"passed",
                   "rows":[{"api":36,"status":"passed","installed_sha256":export["sha256"],
                            "verification_level":"仅启动验证","verified_environment":{"sdk":36}}]}}
            archive_version(root,state)
            state["compatibility"]={"artifact_api":36,"targets":[34,36],"status":"passed","rows":[
                {"api":34,"status":"passed","installed_sha256":export["sha256"],"verification_level":"仅启动验证","verified_environment":{"sdk":34}},
                {"api":36,"status":"passed","installed_sha256":export["sha256"],"verification_level":"指定功能已验证","verified_environment":{"sdk":36}}]}
            archive_version(root,state)
            self.assertEqual(len(state["versions"]),1)
            self.assertEqual(len(state["versions"][0]["verification_scopes"]),2)
