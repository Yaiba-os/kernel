"""Regression tests for the shell paint scheduler and GTK layout coalescing."""
import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import cairo

gui = Path(sys.argv.pop(1)).resolve() / "usr/share/yaiba-shell"
sys.path.insert(0, str(gui))
import workspace


class Paint(unittest.TestCase):
    def setUp(self):
        # Load the real methods without starting the packaged layer shell.
        node = next(c for c in ast.parse((gui/"shell.py").read_text()).body
                    if isinstance(c, ast.ClassDef) and c.name == "Desktop")
        node.body = [m for m in node.body if m.name in
                     ("paint", "load_wall", "cancel_wall_timer", "rebuild", "queue_rebuild")]
        self.jobs, self.timers = [], {}
        self.seq = 0
        self.gdk = Mock()
        self.gdk.cairo_surface_create_from_pixbuf.side_effect = lambda p, d, win: p
        scope = dict(GLib=SimpleNamespace(timeout_add=self.timer, source_remove=self.timers.pop),
                     background=lambda work, ready: self.jobs.append((work, ready)),
                     render_svg=lambda src, w, h: (src, w, h), Gdk=self.gdk)
        exec(compile(ast.Module([node], []), "shell.py", "exec"), scope)
        self.desktop = d = scope["Desktop"]()
        d.dark, d.wallpapers, d.rebuild_timer = False, ["light", "dark"], 0
        self.area, self.cr = Mock(spec=["get_allocated_width", "get_allocated_height",
                                        "get_scale_factor", "queue_draw"]), Mock()
        d.outputs = [dict(wall=self.area)]
        self.draw()
        self.finish()
        self.draw()

    def draw(self, w=1280, h=720, scale=1):
        self.area.get_allocated_width.return_value = w
        self.area.get_allocated_height.return_value = h
        self.area.get_scale_factor.return_value = scale
        self.desktop.paint(self.area, self.cr)

    def timer(self, ms, func, *args):
        self.seq += 1
        self.timers[self.seq] = lambda: func(*args)
        return self.seq

    def fire(self):
        self.assertEqual(len(self.timers), 1)
        self.timers.popitem()[1]()

    def finish(self):
        self.assertEqual(len(self.jobs), 1)
        work, ready = self.jobs.pop()
        ready(work())

    def test_repaint_and_resize_burst(self):
        for _ in range(60):
            self.draw()
        self.assertEqual(self.gdk.cairo_surface_create_from_pixbuf.call_count, 1)
        self.assertFalse(self.jobs or self.timers)
        for w in range(1300, 1921):
            self.draw(w, 1080)
        self.assertFalse(self.jobs)
        self.fire()
        self.finish()
        self.assertEqual(self.area.wall_surface, ("light", 1920, 1080))
        self.assertEqual(self.gdk.cairo_surface_create_from_pixbuf.call_count, 2)

    def test_restore_cancels_resize(self):
        self.draw(1920, 1080)
        self.draw()
        self.assertFalse(self.jobs or self.timers)

    def test_delayed_result_theme_change(self):
        self.draw(1920, 1080)
        self.fire()
        self.desktop.dark = True
        self.draw()
        self.finish()
        self.assertEqual(self.area.wall_surface, ("light", 1280, 720))
        self.draw()
        self.finish()
        self.assertEqual(self.area.wall_surface, ("dark", 1280, 720))

    def test_hidpi_cap(self):
        self.draw(1920, 1080, 2)
        self.fire()
        self.finish()
        self.draw(1920, 1080, 2)
        self.assertEqual(self.area.wall_surface, ("light", 2560, 1440))
        self.cr.scale.assert_called_with(.75, .75)

    def test_detach(self):
        self.draw(1920, 1080)
        self.fire()
        self.desktop.outputs.clear()
        self.finish()
        self.assertEqual(self.area.wall_surface, ("light", 1280, 720))

    def test_rebuild_reuses_surface(self):
        d = self.desktop
        monitor = Mock()
        monitor.get_geometry.return_value = SimpleNamespace(width=1280, height=720)
        d.outputs[0].update(monitor=monitor, signals=[])
        d.display, d.controls = Mock(), SimpleNamespace(hide=Mock(), channels=[])
        d.display.get_n_monitors.return_value = 1
        d.display.get_monitor.return_value = monitor
        d.current, d.layout_timer, d.layers, d.windows = 1, 1, [], {}
        d.quick, d.focused = Mock(), Mock()
        d.shortcuts = d.tabs = d.docks = d.active = d.language = d.clock = None
        d.build_output = lambda: setattr(d, "wall", SimpleNamespace())
        self.draw(1600, 900)
        d.rebuild()
        self.assertIs(d.wall.wall_surface, self.area.wall_surface)
        self.assertFalse(self.timers)

    def test_layout_hint_and_latest_size(self):
        layout = workspace.Workspace.__new__(workspace.Workspace)
        layout.layout_pending, layout.last_allocation, layout.adapt = False, None, Mock()
        win = Mock()
        with patch.object(workspace, "HAS_CAIRO", True), patch.object(workspace.GLib, "idle_add") as idle:
            for width in [1280, 1280, 1920, 1920]:
                win.get_allocated_width.return_value = width
                win.get_allocated_height.return_value = 1080
                layout.queue_layout(win, SimpleNamespace(width=width, height=1080))
            self.assertEqual(idle.call_count, 1)
            idle.call_args.args[0]()
            layout.adapt.assert_called_once_with(1920, 1080)
            hint = win.get_window().set_opaque_region
            self.assertEqual(hint.call_count, 2)
            region = hint.call_args.args[0]
            self.assertIsInstance(region, cairo.Region)
            self.assertFalse(region.contains_point(1, 1))
            self.assertTrue(region.contains_point(1000, 500))
            layout.queue_layout(win, SimpleNamespace(width=30, height=30))
            hint.assert_called_with(None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
