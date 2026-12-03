"""Loopback startup must handle occupied and reserved ports without a GUI error."""
import socket
import unittest
from unittest.mock import patch

from desktop_ports import bind_service


class DesktopPortTests(unittest.TestCase):
    def test_default_port_falls_back_to_an_os_assigned_loopback_port(self):
        held = socket.socket()
        held.bind(("127.0.0.1", 0))
        held.listen()
        try:
            socket_for_app, actual, owns = bind_service(
                held.getsockname()[1], explicit=False, existing_app=lambda _: False)
            try:
                self.assertTrue(owns)
                self.assertNotEqual(actual, held.getsockname()[1])
                self.assertEqual(socket_for_app.getsockname(), ("127.0.0.1", actual))
            finally:
                socket_for_app.close()
        finally:
            held.close()

    def test_explicit_port_conflict_fails_before_window_start(self):
        held = socket.socket()
        held.bind(("127.0.0.1", 0))
        held.listen()
        try:
            with self.assertRaisesRegex(RuntimeError, "本地端口"):
                bind_service(held.getsockname()[1], explicit=True,
                             existing_app=lambda _: False)
        finally:
            held.close()

    def test_reserved_port_error_is_distinguished_from_a_listener(self):
        class Denied:
            def bind(self, _address):
                raise OSError(10013, "access denied")

            def close(self):
                pass

        with patch("desktop_ports._new_socket", return_value=Denied()):
            with self.assertRaisesRegex(RuntimeError, "系统保留或访问被拒"):
                bind_service(60847, explicit=True, existing_app=lambda _: False)

    def test_default_reserved_port_uses_an_available_port(self):
        class Denied:
            def bind(self, _address):
                raise OSError(10013, "access denied")

            def close(self):
                pass

        with patch("desktop_ports._new_socket", side_effect=[Denied(), socket.socket()]):
            socket_for_app, actual, owns = bind_service(
                60847, explicit=False, existing_app=lambda _: False)
        try:
            self.assertTrue(owns)
            self.assertNotEqual(actual, 60847)
            self.assertEqual(socket_for_app.getsockname(), ("127.0.0.1", actual))
        finally:
            socket_for_app.close()

    def test_configured_port_conflict_can_fall_back_without_strict_mode(self):
        held = socket.socket()
        held.bind(("127.0.0.1", 0))
        held.listen()
        try:
            requested = held.getsockname()[1]
            socket_for_app, actual, owns = bind_service(
                requested, explicit=False, existing_app=lambda _: False)
            try:
                self.assertTrue(owns)
                self.assertNotEqual(actual, requested)
            finally:
                socket_for_app.close()
        finally:
            held.close()


if __name__ == "__main__":
    unittest.main()
