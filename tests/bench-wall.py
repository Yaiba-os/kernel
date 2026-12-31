"""Measure GDK 3 pixbuf vs cached surface painting into an ARGB32 buffer.
Run in a GTK session, or use tests/wayland-fixture.py as described in HANDOFF.
No window manager or GPU is exercised. Excludes initial load and conversion.
"""
import ctypes as ct
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "usr/share/yaiba-shell"))
import view
if view.Gdk.Display.get_default() is None:
    sys.exit("GTK display required. Run through tests/wayland-fixture.py.")

gdk = ct.CDLL("libgdk-3.so.0")
cairo = ct.CDLL("libcairo.so.2")
P, D, I = ct.c_void_p, ct.c_double, ct.c_int


def api(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = args, result
    return fn


pointer = api(ct.pythonapi, "PyCapsule_GetPointer", P, ct.py_object, ct.c_char_p)
convert = api(gdk, "gdk_cairo_surface_create_from_pixbuf", P, P, I, P)
pixbuf = api(gdk, "gdk_cairo_set_source_pixbuf", None, P, P, D, D)
cached = api(cairo, "cairo_set_source_surface", None, P, P, D, D)
image = api(cairo, "cairo_image_surface_create", P, I, I, I)
data = api(cairo, "cairo_image_surface_get_data", P, P)
flush = api(cairo, "cairo_surface_flush", None, P)
context = api(cairo, "cairo_create", P, P)
status = api(cairo, "cairo_status", I, P)
scale = api(cairo, "cairo_scale", None, P, D, D)
save = api(cairo, "cairo_save", None, P)
restore = api(cairo, "cairo_restore", None, P)
paint = api(cairo, "cairo_paint", None, P)
drop = api(cairo, "cairo_destroy", None, P)
release = api(cairo, "cairo_surface_destroy", None, P)


def compare(theme, width, height):
    w, h = min(width, 2560), min(height, 1440)
    source = view.render_svg((view.ASSETS / (theme + ".svg")).read_text(), w, h)
    ptr = pointer(source.__gpointer__, None)
    surface = convert(ptr, 1, None)
    frames = [image(0, width, height) for _ in range(2)]
    contexts = [context(f) for f in frames]
    times = [[], []]
    try:
        for i in range(36):
            for j in (i % 2, 1 - i % 2):
                cr = contexts[j]
                start = time.perf_counter_ns()
                save(cr)
                scale(cr, width/w, height/h)
                if j:
                    cached(cr, surface, 0, 0)
                else:
                    pixbuf(cr, ptr, 0, 0)
                paint(cr)
                restore(cr)
                flush(frames[j])
                elapsed = time.perf_counter_ns() - start
                assert status(cr) == 0
                if i >= 4:
                    times[j].append(elapsed / 1e6)
        a, b = (ct.string_at(data(f), width*height*4) for f in frames)
        assert a == b and any(a)
        x, y = map(statistics.median, times)
        print(f"{theme} {width}x{height} 32 pairs, median {x:.3f} -> {y:.3f} ms, identical buffers")
    finally:
        for cr in contexts:
            drop(cr)
        for f in frames + [surface]:
            release(f)


for theme in ("light", "dark"):
    for size in ((1280, 720), (1920, 1080), (2560, 1440), (3840, 2160)):
        compare(theme, *size)
