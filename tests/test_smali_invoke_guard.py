"""Focused checks for build-time smali invoke register-word validation."""

import unittest

from smali_invoke_guard import check_changed_invokes


PATH = "smali/example/Screen.smali"


def check(after, before=""):
    return check_changed_invokes(PATH, before.encode(), after.encode())


class InvokeArityTests(unittest.TestCase):
    def test_instance_call_reports_added_missing_register_with_method_and_line(self):
        code = (".method public onCreate()V\n"
                "    .locals 2\n"
                "    invoke-virtual {p0, v0}, Lexample/Screen;->open(Ljava/lang/String;I)V\n"
                ".end method\n")
        self.assertEqual([(issue.line, issue.method, issue.expected, issue.actual)
                          for issue in check(code)],
                         [(3, "public onCreate()V", 3, 2)])

    def test_static_and_instance_receivers_are_counted_differently(self):
        code = ("invoke-static {v0}, Lexample/Api;->take(I)V\n"
                "invoke-virtual {v0}, Lexample/Api;->take(I)V\n")
        issues = check(code)
        self.assertEqual([(issue.line, issue.expected, issue.actual) for issue in issues],
                         [(2, 2, 1)])

    def test_wide_arguments_take_two_words_but_arrays_take_one(self):
        good = "invoke-static {v0, v1, v2}, Lexample/Api;->read(J[Ljava/lang/String;)V\n"
        bad = "invoke-static {v0, v1}, Lexample/Api;->read(J[Ljava/lang/String;)V\n"
        self.assertEqual(check(good), [])
        self.assertEqual([(issue.expected, issue.actual) for issue in check(bad)], [(3, 2)])
        self.assertEqual(check("invoke-static {v0, v1, v2, v3}, Lexample/Api;->read(JD)V"), [])

    def test_range_registers_and_comments(self):
        text = ("# invoke-static/range {v0 .. v1}, Lexample/Api;->read(JD)V\n"
                "const-string v0, \"invoke-static {v0}, Lexample/Api;->read(JD)V\"\n"
                "invoke-static/range {v0 .. v3}, Lexample/Api;->read(JD)V # valid\n"
                "invoke-static/range {p0 .. p2}, Lexample/Api;->read(JD)V\n")
        self.assertEqual([(issue.line, issue.expected, issue.actual) for issue in check(text)],
                         [(4, 4, 3)])

    def test_existing_bad_call_and_whitespace_changes_do_not_block(self):
        old = "invoke-virtual {p0,v0}, Lexample/Screen;->open(Ljava/lang/String;I)V\n"
        formatted = "    invoke-virtual {p0, v0}, Lexample/Screen;->open(Ljava/lang/String;I)V # old\n"
        self.assertEqual(check(formatted, old), [])
        self.assertEqual([(issue.line, issue.expected, issue.actual)
                          for issue in check(formatted + formatted, old)], [(2, 3, 2)])

    def test_unknown_forms_fail_open(self):
        code = ("invoke-polymorphic {v0}, Ljava/lang/invoke/MethodHandle;->invokeExact(I)V, (I)V\n"
                "invoke-custom {v0}, call_site@1\n"
                "invoke-static/range {v0 .. p2}, Lexample/Api;->read(JD)V\n"
                "invoke-static {v0}, Lexample/Api;->read(Lunfinished)V\n"
                "invoke-virtual {v0}, [Ljava/lang/Object;->clone()Ljava/lang/Object;\n")
        self.assertEqual(check(code), [])
        self.assertEqual(check_changed_invokes(PATH, b"\xff", code.encode()), [])

    def test_new_file_and_crlf_are_supported(self):
        code = b"invoke-interface {p0, v0}, Lexample/Api;->read(Ljava/lang/String;I)V\r\n"
        issues = check_changed_invokes(PATH, None, code)
        self.assertEqual([(issue.line, issue.expected, issue.actual) for issue in issues],
                         [(1, 3, 2)])


if __name__ == "__main__":
    unittest.main()
