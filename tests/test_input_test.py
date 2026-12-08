"""Regression checks for the 2026 Input Test app without simulator shims."""

from pathlib import Path
import types
import unittest
from unittest.mock import Mock, patch


APP = Path(__file__).resolve().parents[1] / "badge/apps/input_test/__init__.py"


class InputTestTests(unittest.TestCase):
    def setUp(self):
        self.badge = Mock()
        self.badge.touched.return_value = False
        self.badge.held.return_value = ()
        self.badge.imu.return_value = (0, 16384, 0, 0, 0, 0)
        self.badge.upside_down.return_value = False
        self.move = Mock(x=0, y=0)
        self.move.length.return_value = 0
        self.badge.direction.return_value = self.move
        self.screen = Mock(width=320, height=240)
        self.screen.measure_text.side_effect = lambda text: (len(text) * 5, 10)
        self.home = Mock()
        self.namespace = {
            "__name__": "input_test_probe", "badge": self.badge,
            "screen": self.screen, "image": Mock(), "font": Mock(),
            "color": Mock(), "shape": Mock(), "run": Mock(), "HIRES": 1, "VSYNC": 2,
        }
        for name in ("UP", "DOWN", "LEFT", "RIGHT", "SELECT", "HOME"):
            pin = self.home if name == "HOME" else Mock()
            pin.value.return_value = 1
            self.namespace["BUTTON_" + name] = pin
        self.namespace["BUTTON_BACK"] = "BUTTON_BACK"
        self.namespace["BUTTON_MENU"] = "BUTTON_MENU"
        modules = {
            "os": Mock(), "sys": types.SimpleNamespace(path=[]),
            "machine": types.SimpleNamespace(Pin=types.SimpleNamespace(
                board=types.SimpleNamespace(BUTTON_HOME=self.home))),
            "brand": None,
        }
        with patch.dict("sys.modules", modules):
            exec(compile(APP.read_text(), str(APP), "exec"), self.namespace)

    def test_launch_and_first_frame_without_brand_module(self):
        self.namespace["run"].assert_called_once_with(self.namespace["update"])
        self.namespace["update"]()
        self.assertIn("INPUT TEST", [call.args[0] for call in self.screen.text.call_args_list])
        self.home.irq.assert_called_once_with(handler=None, trigger=0)
        pads = [(label, button) for label, button, *_ in self.namespace["ROUND_PADS"]]
        self.assertEqual(pads, [
            ("SE", "BUTTON_MENU"), ("ST", self.home),
            ("B", self.namespace["BUTTON_SELECT"]), ("A", "BUTTON_BACK"),
        ])

    def test_touch_and_physical_inputs_are_independent(self):
        select = self.namespace["BUTTON_SELECT"]
        self.badge.touched.side_effect = lambda key: key is select
        slab = Mock()
        ring = Mock()
        self.namespace.update(slab=slab, ring=ring)
        self.namespace["draw_pad"]()
        self.assertEqual(sum(bool(call.args[3]) for call in ring.call_args_list), 1)
        select.value.return_value = 0
        self.namespace["draw_physical"]()
        self.assertEqual(sum(bool(call.args[4]) for call in slab.call_args_list), 1)

    def test_direction_and_inverted_orientation_render(self):
        self.move.x, self.move.y = -0.707, -0.707
        self.move.length.return_value = 1
        self.move.angle.return_value = -2.356
        self.badge.upside_down.return_value = True
        self.namespace["update"]()
        labels = [call.args[0] for call in self.screen.text.call_args_list]
        self.assertIn("upside-down", labels)
        self.assertIn("-0.7,-0.7", labels)
        self.badge.autorotate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
