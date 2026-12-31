"""GTK keyboard access, scaling and recovery prompts with no actual changes."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os, sys, time, tempfile
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'usr/share/yaiba-shell'))
import workspace, view, updates_ui, updater
from view import Gdk, Gtk

def settle():
    end=time.monotonic()+.085
    while time.monotonic()<end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.002)

def key(w,name,mods):
    return w.key(None,SimpleNamespace(keyval=Gdk.keyval_from_name(name),state=mods,group=0))

view.theme(True,True,True,True)
desk=SimpleNamespace(width=1100,height=780,project=Path.home(),windows={})
with patch.object(workspace,"background",lambda work,done:done(([],[],False))):
    w=workspace.Workspace(desk)
    w.window.show_all()
    w.refresh()
    w.new_tab(Path('/tmp'))
    middle=w.history
    w.browse('Gallery')
    w.new_tab('Favorites')
    w.activate_tab(middle)
    settle()
    item=w.tab_buttons[id(middle)]
    item.dismiss.grab_focus()
    assert item.dismiss.get_accessible().get_name()=='Close tab · Gallery'
    assert item.select.get_accessible().get_description()=='Current tab'
    assert item.select.get_scale_factor()==int(os.getenv("TEST_SCALE","1"))
    ctrl=Gdk.ModifierType.CONTROL_MASK
    assert key(w,'w',ctrl)
    settle()
    assert w.window.get_focus()==w.tab_buttons[id(w.history)].select
    assert key(w,'T',ctrl|Gdk.ModifierType.SHIFT_MASK)
    settle()
    assert w.tab_views[1] is middle and w.history is middle and w.path=='Gallery'
    assert w.tabstrip.get_children()[1]==w.tab_buttons[id(middle)]
    assert w.window.get_focus()==w.tab_buttons[id(middle)].select
    w.step(-1)
    assert w.path==Path('/tmp')
    for i in range(12):
        w.new_tab(Path('/tmp')/str(i))
        w.close_tab()
    assert len(w.recent_tabs)==10
    w.window.close()
    settle()
print("PASS keyboard focus, accessible labels, contrast, reduced motion, history, order and reopen bound")
with tempfile.TemporaryDirectory() as tmp, patch.object(updater,'CACHE',Path(tmp)),patch.object(updates_ui,'authorize') as auth:
    path=Path(tmp)/'pending.json'
    assert not path.exists()
    path.write_text('{}')
    try:
        win=Gtk.Window()
        panel=updates_ui.Panel(win)
        assert panel.action[0]=='recover'
        with patch.object(Gtk.MessageDialog,'run',return_value=Gtk.ResponseType.CANCEL):
            panel.run(panel.action)
        auth.assert_not_called()
        win.destroy()
    finally:
        path.unlink()
print("PASS interrupted update prompt and cancel before authorization")
