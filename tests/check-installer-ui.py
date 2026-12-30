"""Drive the real GTK form against a fake candidate and a non-writing sink."""
from pathlib import Path
from unittest.mock import patch, Mock
import sys
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/"usr/share/yaiba-shell"))
import view, hub_ui
from view import Gtk
api=hub_ui.api
drive="/dev/vda"
identity=["254:0",8*1024**3,None,"1"]
def check(accept):
    hub=hub_ui.Hub.__new__(hub_ui.Hub)
    hub.alive=True
    hub.window=Gtk.OffscreenWindow()
    hub.install_status=Gtk.Label()
    hub.install_button=Gtk.Button()
    hub.watch_install=Mock()
    answers=[]
    captured=[]
    def exercise(dialog):
        body=dialog.get_content_area()
        combo=next(e for e in body.get_children() if isinstance(e,Gtk.ComboBoxText))
        entries=[e for e in body.get_children() if isinstance(e,Gtk.Entry)]
        login,pw,repeat,confirm=entries
        assert not pw.get_visibility() and not repeat.get_visibility()
        submit=dialog.get_widget_for_response(Gtk.ResponseType.OK)
        assert not submit.get_sensitive()
        combo.set_active(0)
        login.set_text("root")
        pw.set_text("temporary-test")
        repeat.set_text(pw.get_text())
        confirm.set_text("install "+drive)
        assert not submit.get_sensitive()
        login.set_text("developer")
        assert submit.get_sensitive()
        repeat.set_text("mismatch")
        assert not submit.get_sensitive()
        repeat.set_text(pw.get_text())
        confirm.set_text("install /dev/vdb")
        assert not submit.get_sensitive()
        confirm.set_text("install "+drive)
        assert submit.get_sensitive()
        answers.extend(entries)
        return Gtk.ResponseType.OK if accept else Gtk.ResponseType.CANCEL
    def sink(token,form):
        assert len(token)==32 and form["drive"]==drive and form["identity"]==identity
        captured.append(form)
        return Mock()
    with patch.object(api,"DISK_HELPER",__file__),patch.object(api,"live_stage",return_value=(None,None)), \
         patch.object(api,"install_candidates",return_value=[(drive,identity)]),patch.object(api,"submit_install",sink), \
         patch.object(hub_ui,"background",lambda work,done:done(work())), \
         patch.object(Gtk.Dialog,"show_all",lambda _:None),patch.object(Gtk.Dialog,"run",exercise):
        hub.install_live()
    assert len(answers)==4 and all(not e.get_text() for e in answers)
    assert captured==([{}] if accept else [])
    assert hub.watch_install.called==accept
    hub.window.destroy()
for ok in (False,True):check(ok)
print("PASS GTK installer validation, cancel, submit and clear (stub disk and process)")
