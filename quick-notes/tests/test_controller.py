"""Pure geometry and compositor isolation checks; no graphical session needed."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from geometry import Rect, clamp, drag, initial, terminal_rect, workarea
from terminal import APP_CLASS, PARK, Controller, owned


def monitor(name="one", x=0, y=0, scale=1, width=1920, height=1080):
    return dict(name=name, x=x, y=y, scale=scale, width=width, height=height,
                reserved=[0, 45, 0, 0], activeWorkspace={"name": "2"}, focused=True)


class GeometryTests(unittest.TestCase):
    def test_scale_rotation_and_reserved_area(self):
        m = monitor(x=-1920, scale=1.5, width=2560, height=1440)
        self.assertEqual(workarea(m), Rect(-1912, 53, 1691, 899))
        m["transform"] = 1
        self.assertEqual(workarea(m).width, 944)

    def test_all_edges_keep_opposite_edge_fixed_and_axis_independent(self):
        area = Rect(-100, 50, 1600, 900)
        r = Rect(200, 200, 700, 500)
        for edge in ("n", "s", "e", "w", "nw", "ne", "sw", "se"):
            d = drag(r, area, edge, 20, 35)
            with self.subTest(edge=edge):
                if "w" not in edge:
                    self.assertEqual(d.x, r.x)
                else:
                    self.assertEqual(d.x + d.width, r.x + r.width)
                if "n" not in edge:
                    self.assertEqual(d.y, r.y)
                else:
                    self.assertEqual(d.y + d.height, r.y + r.height)
                if edge in ("n", "s"):
                    self.assertEqual(d.width, r.width)
                if edge in ("e", "w"):
                    self.assertEqual(d.height, r.height)

    def test_extreme_drag_and_tiny_monitor_stay_visible(self):
        for area in (Rect(0, 53, 1904, 1019), Rect(-1280, 40, 350, 200)):
            for edge in ("move", "n", "s", "e", "w", "nw", "ne", "sw", "se"):
                for amount in (-100000, 100000):
                    r = drag(initial(area), area, edge, amount, amount)
                    self.assertGreaterEqual(r.x, area.x)
                    self.assertGreaterEqual(r.y, area.y)
                    self.assertLessEqual(r.x + r.width, area.x + area.width)
                    self.assertLessEqual(r.y + r.height, area.y + area.height)

    def test_monitor_removal_clamps_to_remaining_output(self):
        area = workarea(monitor())
        r = clamp(Rect(3300, -600, 2200, 1400), area)
        self.assertEqual(r, area)
        self.assertEqual(terminal_rect(r), Rect(16, 115, area.width - 16, area.height - 70))


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.queries = {"monitors": [monitor()], "clients": [], "activewindow": {"address": "0x123"}}
        self.query = patch("terminal.query", side_effect=lambda name: self.queries[name]).start()
        self.lua = patch("terminal.lua").start()
        self.addCleanup(patch.stopall)
        self.c = Controller()
        self.c.outside = Mock()

    def child(self):
        process = Mock(pid=12345)
        process.poll.return_value = None
        self.c.process = process
        self.c.launched = True
        self.c.client = {"class": APP_CLASS, "pid": 12345, "address": "0xabc"}
        return process

    def test_ownership_requires_both_exact_class_and_child_pid(self):
        process = self.child()
        self.assertTrue(owned(self.c.client, process))
        for candidate in ({"class": "kitty", "pid": 12345}, {"class": APP_CLASS, "pid": 44}):
            self.assertFalse(owned(candidate, process))
        process.poll.return_value = 0
        self.assertFalse(owned(self.c.client, process))

    def test_switch_and_close_park_without_terminating_shell(self):
        process = self.child()
        self.c.opened = True
        self.c.tab = "terminal"
        self.c.sync()
        self.assertTrue(self.c.ready)
        self.c.command({"action": "tab", "tab": "notes"})
        self.assertFalse(self.c.ready)
        self.assertIn(PARK, self.lua.call_args.args[0])
        self.assertIn("follow=false", self.lua.call_args.args[0])
        self.assertIn("w.pid == 12345", self.lua.call_args.args[0])
        process.terminate.assert_not_called()

    def test_stale_outside_token_cannot_close_new_session(self):
        self.c.opened = True
        self.c.command({"action": "outside", "token": "stale"})
        self.assertTrue(self.c.opened)
        self.c.command({"action": "outside", "token": self.c.token})
        self.assertFalse(self.c.opened)

    def test_dead_shell_is_not_automatically_restarted(self):
        self.c.launched = True
        self.c.spawn = Mock()
        self.c.command({"action": "tab", "tab": "terminal"})
        self.c.spawn.assert_not_called()

    def test_first_terminal_tab_launches_lazily(self):
        self.c.spawn = Mock()
        self.c.command({"action": "tab", "tab": "notes"})
        self.c.spawn.assert_not_called()
        self.c.command({"action": "tab", "tab": "terminal"})
        self.c.spawn.assert_called_once()

    def test_workspace_change_hides_panel(self):
        self.c.opened = True
        self.c.workspace = "2"
        self.queries["monitors"][0]["activeWorkspace"]["name"] = "3"
        self.c.refresh()
        self.assertFalse(self.c.opened)

    def test_unrelated_kitty_never_receives_operations(self):
        self.child()
        self.queries["clients"] = [{"class": "kitty", "pid": 99, "address": "0x456"}]
        self.c.refresh()
        self.assertIsNone(self.c.client)
        self.lua.assert_not_called()


if __name__ == "__main__":
    unittest.main()
