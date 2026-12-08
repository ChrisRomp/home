"""Host checks for the Badger NES launcher; no native-module or hardware mocks claim emulation."""

import errno
import importlib.util
import io
from pathlib import Path
import types
import unittest
from unittest.mock import Mock, patch


APP = Path(__file__).resolve().parents[1] / "badge/apps/nes"


class NesTests(unittest.TestCase):
    def setUp(self):
        self.keys = set()
        self.held = set()
        self.touch = set()
        self.physical_keys = set()
        self.physical_held = set()
        self.badge = Mock(ticks=100, ticks_delta=20)
        self.badge.pressed.side_effect = lambda key: key in self.keys or key in self.physical_keys
        self.badge.held.side_effect = lambda key: key in self.held or key in self.physical_held
        self.badge.touched.side_effect = lambda key: key in self.touch
        self.badge.buttons.pressed.side_effect = lambda key: key in self.physical_keys
        self.badge.buttons.held.side_effect = lambda key: key in self.physical_held
        self.screen = Mock(width=320, height=240)
        self.core = Mock()
        self.core.dirty.return_value = False
        self.os = Mock()
        self.os.ilistdir.return_value = [
            ("b.nes", 0x8000), ("a.nes", 0x8000),
            ("ignore.txt", 0x8000), ("folder.nes", 0x4000),
            ("._a.nes", 0x8000),
        ]
        self.sys = types.SimpleNamespace(path=[])
        self.modules = {"os": self.os, "sys": self.sys, "nescore": self.core}
        self.namespace = {
            "__name__": "nes_test", "badge": self.badge, "screen": self.screen,
            "color": Mock(), "image": Mock(), "font": Mock(),
            "vec2": lambda *args: args, "HIRES": 1, "run": Mock(),
        }
        self.namespace["image"].side_effect = lambda w, h, data, fmt: types.SimpleNamespace(raw=data)
        for key in ("UP", "DOWN", "LEFT", "RIGHT", "SELECT", "BACK", "MENU", "HOME"):
            self.namespace["BUTTON_" + key] = key
        self.load_app()

    def load_app(self):
        with patch.dict("sys.modules", self.modules):
            exec(compile((APP / "__init__.py").read_text(), str(APP / "__init__.py"), "exec"),
                 self.namespace)

    def test_picker_lists_only_rom_files_and_wraps(self):
        self.assertEqual(self.namespace["roms"], ["a.nes", "b.nes"])
        self.keys.add("UP")
        self.namespace["update"]()
        self.assertEqual(self.namespace["selected"], 1)
        self.assertIn("NES / BADGER", [c.args[0] for c in self.screen.text.call_args_list])

    def test_printed_pad_labels_map_to_matching_nes_buttons(self):
        for action, expected in (("BACK", 1), ("SELECT", 2), ("MENU", 4), ("HOME", 8)):
            self.touch.clear()
            self.touch.add(action)
            self.assertEqual(self.namespace["button_mask"](), expected)

    def test_diagonal_and_multiple_action_pads_are_supported(self):
        self.held.update(("RIGHT", "UP"))
        self.touch.update(("BACK", "SELECT"))
        self.assertEqual(self.namespace["button_mask"](), 128 | 16 | 1 | 2)

    def test_physical_enter_is_a_and_physical_home_is_not_start(self):
        self.physical_keys.add("SELECT")
        self.assertEqual(self.namespace["button_mask"](), 1)
        self.physical_keys.clear()
        self.physical_held.add("SELECT")
        self.assertEqual(self.namespace["button_mask"](), 1)
        self.physical_held.clear()
        self.physical_keys.add("HOME")
        self.assertEqual(self.namespace["button_mask"](), 0)
        self.touch.add("HOME")
        self.assertEqual(self.namespace["button_mask"](), 8)

    def test_dpad_uses_logical_actions_in_both_orientations(self):
        for upside_down in (False, True):
            self.badge.upside_down.return_value = upside_down
            for action, bit in (("UP", 16), ("DOWN", 32), ("LEFT", 64), ("RIGHT", 128)):
                self.keys.clear()
                self.keys.add(action)
                self.assertEqual(self.namespace["button_mask"](), bit)
        self.badge.upside_down.assert_not_called()
        self.badge.imu.assert_not_called()
        self.badge.autorotate.assert_not_called()
        self.badge.rotate_180.assert_not_called()

    def test_picker_accepts_printed_a_and_physical_enter_but_not_b(self):
        start = Mock()
        self.namespace["start_rom"] = start
        self.keys.add("SELECT")  # Printed B is firmware SELECT.
        self.touch.add("SELECT")
        self.namespace["update"]()
        start.assert_not_called()
        self.keys.clear()
        self.touch.clear()
        self.keys.add("BACK")
        self.namespace["update"]()
        start.assert_called_once()
        start.reset_mock()
        self.keys.clear()
        self.physical_keys.add("SELECT")
        self.namespace["update"]()
        start.assert_called_once()

    def test_rom_loading_keeps_buffers_and_uses_rgb565(self):
        data = b"NES\x1a" + bytes((1, 1, 0, 0)) + bytes(8)
        with patch("builtins.open", return_value=io.BytesIO(data)):
            self.namespace["start_rom"]()
        self.assertTrue(self.namespace["running"])
        self.assertIs(self.namespace["rom_data"], data)
        self.assertEqual(len(self.namespace["frame_data"]), 256 * 240 * 2)
        self.core.load.assert_called_once_with(data, self.namespace["frame_data"])
        self.namespace["on_exit"]()
        self.badge.autorotate.assert_not_called()
        self.badge.imu.assert_not_called()

    def test_emulation_rate_is_bounded_and_not_per_update(self):
        self.namespace.update(running=True, frame_image=Mock())
        self.badge.ticks_delta = 4
        for _ in range(4):
            self.namespace["update"]()
        self.core.frame.assert_not_called()
        self.namespace["update"]()
        self.core.frame.assert_called_once_with(0)
        self.badge.ticks_delta = 10000
        self.namespace["update"]()
        self.assertEqual(self.core.frame.call_count, 2)

    def test_short_press_is_latched_until_the_next_native_frame(self):
        self.namespace.update(running=True, frame_image=Mock())
        self.badge.ticks_delta = 4
        self.touch.add("BACK")
        self.namespace["update"]()
        self.touch.clear()
        for _ in range(4):
            self.namespace["update"]()
        self.core.frame.assert_called_once_with(1)
        self.badge.ticks_delta = 20
        self.namespace["update"]()
        self.core.frame.assert_called_with(0)

    def test_holding_select_and_start_returns_to_picker(self):
        self.namespace.update(running=True, frame_image=Mock(), picker_blocked=False)
        self.touch.update(("MENU", "HOME"))
        self.namespace["update"]()
        self.badge.ticks += 999
        self.namespace["update"]()
        self.assertTrue(self.namespace["running"])
        self.badge.ticks += 1
        self.namespace["update"]()
        self.assertFalse(self.namespace["running"])

    def test_holding_start_alone_keeps_game_running(self):
        self.namespace.update(running=True, frame_image=Mock(), picker_blocked=False)
        self.touch.add("HOME")
        self.namespace["update"]()
        self.badge.ticks += 1500
        self.namespace["update"]()
        self.assertTrue(self.namespace["running"])
        self.core.frame.assert_called_with(8)

    def test_picker_chord_requires_release_after_loading(self):
        self.namespace.update(running=True, frame_image=Mock())
        self.touch.update(("MENU", "HOME"))
        self.namespace["update"]()
        self.badge.ticks += 1500
        self.namespace["update"]()
        self.assertTrue(self.namespace["running"])

    def test_touch_start_does_not_trigger_physical_home_save(self):
        save = Mock()
        self.namespace.update(running=True, frame_image=Mock(), save_ram=save)
        self.touch.add("HOME")
        self.keys.add("HOME")
        self.namespace["update"]()
        save.assert_not_called()
        self.physical_keys.add("HOME")
        self.namespace["update"]()
        save.assert_called_once()

    def test_battery_save_is_atomic_and_marked_only_after_success(self):
        self.namespace["save_path"] = "/state/nes/a.nes.sav"
        self.core.dirty.return_value = True
        self.core.sram.return_value = bytes(8192)
        self.os.mkdir.side_effect = OSError(errno.EEXIST, "exists")
        file = Mock()
        file.__enter__ = Mock(return_value=file)
        file.__exit__ = Mock(return_value=False)
        file.write.return_value = 8192
        with patch("builtins.open", return_value=file):
            self.namespace["save_ram"]()
        self.os.rename.assert_called_once_with("/state/nes/a.nes.sav.tmp", "/state/nes/a.nes.sav")
        self.core.saved.assert_called_once()
        self.core.saved.reset_mock()
        file.write.return_value = 1
        with patch("builtins.open", return_value=file), self.assertRaises(OSError):
            self.namespace["save_ram"]()
        self.core.saved.assert_not_called()

    def test_native_load_failure_is_visible_not_fake_gameplay(self):
        self.core.load.side_effect = ValueError("incompatible native module")
        self.physical_keys.add("SELECT")
        with patch("builtins.open", return_value=io.BytesIO(bytes(16))):
            self.namespace["update"]()
        self.assertFalse(self.namespace["running"])
        self.assertIn("incompatible native module", self.namespace["error"])
        self.core.frame.assert_not_called()
        self.badge.autorotate.assert_not_called()

    def test_native_import_failure_still_renders_picker(self):
        self.modules["nescore"] = None
        self.load_app()
        self.physical_keys.add("SELECT")
        self.namespace["update"]()
        self.assertIn("Native module unavailable", self.namespace["error"])
        self.assertFalse(self.namespace["running"])

    def test_native_artifact_is_arm_thumb2_and_under_64_kib(self):
        data = (APP / "nescore.mpy").read_bytes()
        self.assertEqual(data[:4], bytes((0x4D, 6, (5 << 2) | 3, 31)))
        self.assertLess(len(data), 64 * 1024)
        self.assertNotIn(b"/Users/", data)

    def test_native_entry_trampoline_decoding(self):
        path = APP.parents[2] / "tools/nes/check_native.py"
        spec = importlib.util.spec_from_file_location("nes_native_check", path)
        native_check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native_check)
        self.assertEqual(native_check.thumb_entry(bytes.fromhex("f8e00000")), 500)
        self.assertEqual(native_check.thumb_entry(bytes.fromhex("fee70000")), 0)
        self.assertEqual(native_check.thumb_entry(bytes.fromhex("01f0febf")), 8192)
        self.assertEqual(native_check.thumb_entry(bytes.fromhex("10b5401c")), 0)


if __name__ == "__main__":
    unittest.main()
