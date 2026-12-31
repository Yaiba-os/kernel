"""Run under tests/wayland-fixture.py using /usr/bin/python3 -B and the extracted root."""
import ast
import os
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

gui = Path(sys.argv.pop(1)).resolve() / "usr/share/yaiba-shell"
sys.path.insert(0, str(gui))
import workspace
import hub_ui
import view
from view import Gdk, Gtk


def settle():
    end = time.monotonic() + 0.075
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.002)


def key(w, name):
    return w.key(None, SimpleNamespace(keyval=Gdk.keyval_from_name(name), group=0,
                                        state=Gdk.ModifierType.CONTROL_MASK))


class Tabs(unittest.TestCase):
    def setUp(self):
        view.theme(False, reduced_motion=True)
        self.desk = SimpleNamespace(width=996, height=700, project=Path.home(), windows={}, message=Mock())
        self.w = w = workspace.Workspace(self.desk)
        self.desk.windows[1] = w
        self.addCleanup(w.window.destroy)
        self.jobs = []
        p = patch.object(workspace, "background", lambda work, done: self.jobs.append(done))
        p.start()
        self.addCleanup(p.stop)
        w.window.set_default_size(780, 550)
        w.window.show_all()
        w.refresh()
        self.finish()

    def finish(self):
        while self.jobs:
            self.jobs.pop(0)(([], [] if self.w.path == "Favorites" else [("file.txt", 0, 10)], False))
        settle()

    def tab(self, index):
        return self.w.tab_buttons[id(self.w.tab_views[index])]

    def test_single_and_last(self):
        w = self.w
        self.assertTrue(self.tab(0).dismiss.get_mapped())
        self.assertEqual(len(w.tabstrip.get_children()), 1)
        self.tab(0).dismiss.clicked()
        settle()
        self.assertNotIn(1, self.desk.windows)
        self.assertTrue(w.closed)
        self.assertFalse(w.window.get_visible())

    def test_inactive_duplicate_during_search(self):
        w = self.w
        w.new_tab()
        w.new_tab()
        self.finish()
        first, middle, active = w.tab_views
        w.search.set_text("needle")
        state = w.find.timer, w.generation, w.data, w.history
        self.tab(1).dismiss.clicked()
        self.assertEqual(w.tab_views, [first, active])
        self.assertEqual(w.search.get_text(), "needle")
        self.assertEqual(state, (w.find.timer, w.generation, w.data, w.history))
        self.assertFalse(self.jobs)
        w.close_tab(middle)
        self.assertEqual(len(w.tab_buttons), 2)
        w.find.stop()

    def test_inactive_keeps_selection(self):
        w = self.w
        w.new_tab(Path("/tmp"))
        self.finish()
        w.home.select({Path("/tmp/file.txt")})
        self.tab(0).dismiss.clicked()
        self.assertEqual(w.home.selected, {Path("/tmp/file.txt")})
        self.assertTrue(self.tab(0).dismiss.get_mapped())

    def test_neighbor_and_stale_load(self):
        w = self.w
        first = w.history
        w.browse("Gallery")
        w.new_tab(Path("/tmp"))
        w.new_tab("Favorites")
        last = w.history
        self.tab(1).select.clicked()
        self.tab(1).dismiss.clicked()
        self.finish()
        self.assertIs(w.history, first)
        self.assertEqual(w.path, "Gallery")
        self.assertEqual(w.history.items, [Path.home(), "Gallery"])
        self.assertEqual(self.tab(0).dismiss.get_accessible().get_name(), "Close tab · Gallery")
        self.tab(0).dismiss.clicked()
        self.finish()
        self.assertIs(w.history, last)
        self.assertEqual(w.path, "Favorites")
        self.assertTrue(self.tab(0).get_style_context().has_class("selected"))

    def test_keyboard(self):
        w = self.w
        self.assertTrue(key(w, "t"))
        second = w.history
        self.assertTrue(key(w, "Tab"))
        self.assertTrue(key(w, "w"))
        self.assertEqual(w.tab_views, [second])
        self.assertTrue(key(w, "w"))
        self.finish()
        self.assertNotIn(1, self.desk.windows)

    def test_scroll_and_scale(self):
        w = self.w
        view.theme(True, True, True, True)
        for n in range(12):
            w.new_tab(Path("/tmp") / ("پوشه-شماره-آزمایشی-" + str(n)))
        self.finish()
        self.assertEqual(len(w.tabstrip.get_children()), 13)
        self.assertEqual(self.tab(-1).dismiss.get_scale_factor(), int(os.getenv("TEST_SCALE", "1")))
        adj = w.tab_scroll.get_hadjustment()
        self.assertGreater(adj.get_upper(), adj.get_page_size())
        for i in (-1, 0, 6):
            if i != -1:
                self.tab(i).select.clicked()
                self.finish()
            item = self.tab(i)
            rect = item.get_allocation()
            self.assertGreaterEqual(rect.x + 1, adj.get_value())
            self.assertLessEqual(rect.x + rect.width, adj.get_value() + adj.get_page_size() + 1)
            self.assertGreaterEqual(item.dismiss.get_allocated_width(), 24)
            self.assertGreaterEqual(item.dismiss.get_allocated_height(), 24)
        self.tab(6).dismiss.clicked()
        self.finish()
        self.assertEqual(len(w.tabstrip.get_children()), 12)

    def test_home_sections(self):
        w = self.w
        home = w.home
        for name in ("Recent", "Files", "Favorites"):
            home.sections.tabs[name].dismiss.clicked()
            self.finish()
            w.window.show_all()
            self.assertFalse(home.sections.tabs[name].get_visible())
        self.assertIsNone(home.tab)
        self.assertTrue(home.sections.restore.get_mapped())
        self.assertIn(1, self.desk.windows)
        for name in ("Favorites", "Files", "Recent"):
            home.sections.restore.clicked()
            self.finish()
            self.assertEqual(home.tab, name)
            self.assertTrue(home.sections.tabs[name].get_mapped())
        self.assertFalse(home.sections.restore.get_visible())

    def test_home_state_is_local_to_folder_tab(self):
        w = self.w
        w.home.sections.tabs["Files"].dismiss.clicked()
        self.finish()
        self.assertEqual(w.home.tab, "Favorites")
        w.new_tab()
        self.finish()
        self.assertEqual(w.home.tab, "Files")
        self.assertTrue(w.home.sections.tabs["Files"].get_visible())
        self.tab(1).dismiss.clicked()
        self.finish()
        self.assertEqual(w.home.tab, "Favorites")
        self.assertFalse(w.home.sections.tabs["Files"].get_visible())

    @patch.object(hub_ui, "background")
    def test_hub(self, jobs):
        win = Gtk.Window()
        self.addCleanup(win.destroy)
        parent = view.box(True)
        win.add(parent)
        hub = hub_ui.Hub(win, Gtk.Label(), parent, Mock())
        win.show_all()
        settle()
        bar = hub.sections
        self.assertLessEqual(bar.get_preferred_width().natural_width, 480)
        bar.tabs["Agents"].select.clicked()
        self.assertEqual(hub.tabs.get_visible_child_name(), "Agents")
        hub.process = player = Mock()
        bar.tabs["Media"].dismiss.clicked()
        player.terminate.assert_called_once()
        self.assertEqual(hub.tabs.get_visible_child_name(), "Agents")
        bar.restore.clicked()
        self.assertEqual(hub.tabs.get_visible_child_name(), "Media")
        for name in ("Setup", "VPN", "Agents", "Media"):
            bar.tabs[name].dismiss.clicked()
        settle()
        self.assertFalse(hub.alive)

    def test_desktop_modes(self):
        # Reuse actual panel code without starting a compositor or its event loop.
        tree = ast.parse((gui / "shell.py").read_text())
        node = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "Desktop")
        node.body = [f for f in node.body if f.name in ("top", "close_mode", "mode_open", "present")]
        ns = dict(vars(view), Layer=SimpleNamespace(Layer=SimpleNamespace(TOP=1)), TOP=1, LEFT=2, RIGHT=3,
                  time=time, Workspace=workspace.Workspace)
        exec(compile(ast.Module([node], []), "shell.py", "exec"), ns)
        desk = ns["Desktop"]()
        desk.target, desk.outputs, desk.windows = None, [], {}
        desk.width, desk.height, desk.project = 800, 600, Path.home()
        desk.recall = desk.terminal = Mock()
        desk.browser, desk.toggle, desk.open, desk.message = Mock(), Mock(), Mock(), Mock()
        desk.surface = Mock()
        for width in (720, 996):
            desk.width = width
            desk.top()
            panel = desk.surface.call_args.args[1]
            panel.show_all()
            self.addCleanup(panel.destroy)
            desk.outputs.append(dict(tabs=desk.tabs))
            self.assertFalse(desk.tabs[0].dismiss.get_visible())
        with patch.object(workspace.Workspace, "show"):
            desk.present(1)
            desk.present(2)
        for n in (1, 2):
            win = desk.windows[n].window
            self.addCleanup(win.destroy)
            win.show_all()
        settle()
        for out in desk.outputs:
            self.assertTrue(all(t.dismiss.get_visible() for t in out["tabs"]))
        desk.windows[2].center.jobs = {"busy": True}
        desk.tabs[1].dismiss.clicked()
        settle()
        self.assertIn(2, desk.windows)
        desk.message.assert_called_once()
        desk.tabs[0].dismiss.clicked()
        settle()
        self.assertEqual(list(desk.windows), [2])
        for out in desk.outputs:
            self.assertFalse(out["tabs"][0].dismiss.get_visible())
            self.assertTrue(out["tabs"][0].select.get_visible())
            self.assertTrue(out["tabs"][1].dismiss.get_visible())
        desk.open.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
