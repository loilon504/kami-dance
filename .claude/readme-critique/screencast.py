"""Film part of a GNOME Wayland screen through Mutter's own screen cast (the GPU path, no XWayland), losslessly.

Asks org.gnome.Mutter.ScreenCast for a stream of the monitor or of an area of it (no cursor), then runs GStreamer:
pipewiresrc -> Huffyuv in Matroska, each frame stamped when Mutter painted it. Mutter sends a frame only when
the area changed, up to the monitor's rate, so the film has gaps where nothing moved: keep the timestamps.

usage: python3 -I screencast.py <out.mkv> <seconds> [x y w h]        (no area: the whole first monitor)
       python3 -I screencast.py --still <out.png> [x y w h]           (one frame)
"""
import subprocess
import sys

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

NAME = "org.gnome.Mutter.ScreenCast"


def call(bus, path, iface, method, args, reply):
    return bus.call_sync(NAME, path, iface, method, args, GLib.VariantType(reply), Gio.DBusCallFlags.NONE, -1,
                         None).unpack()


def connector(bus) -> str:
    state = bus.call_sync("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                          "org.gnome.Mutter.DisplayConfig", "GetCurrentState", None, None, Gio.DBusCallFlags.NONE,
                          -1, None).unpack()
    return state[1][0][0][0]


def main() -> None:
    args = sys.argv[1:]
    still = args[0] == "--still"
    if still:
        args = args[1:]
    out = args[0]
    seconds = 0.0 if still else float(args[1])
    area = [int(v) for v in args[1 if still else 2 :]]
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    session = call(bus, "/org/gnome/Mutter/ScreenCast", NAME, "CreateSession",
                   GLib.Variant("(a{sv})", ({},)), "(o)")[0]
    props = {"cursor-mode": GLib.Variant("u", 0)}
    if area:
        stream = call(bus, session, NAME + ".Session", "RecordArea",
                      GLib.Variant("(iiiia{sv})", (*area, props)), "(o)")[0]
    else:
        stream = call(bus, session, NAME + ".Session", "RecordMonitor",
                      GLib.Variant("(sa{sv})", (connector(bus), props)), "(o)")[0]
    loop = GLib.MainLoop()
    node: list[int] = []

    def added(_conn, _sender, _path, _iface, _signal, params):
        node.append(params.unpack()[0])
        loop.quit()

    bus.signal_subscribe(NAME, NAME + ".Stream", "PipeWireStreamAdded", stream, None, Gio.DBusSignalFlags.NONE,
                         added)
    call(bus, session, NAME + ".Session", "Start", None, "()")
    GLib.timeout_add_seconds(10, loop.quit)
    loop.run()
    if not node:
        sys.exit("no PipeWire stream from Mutter")
    src = ["pipewiresrc", f"path={node[0]}", "do-timestamp=true", "keepalive-time=0", "!", "videoconvert", "!"]
    if still:
        cmd = ["gst-launch-1.0", "-q", *src[:3], "num-buffers=3", *src[3:], "pngenc", "snapshot=false", "!",
               "multifilesink", f"location={out}"]
        subprocess.run(cmd, check=True, timeout=20)
    else:
        cmd = ["gst-launch-1.0", "-q", "-e", *src, "video/x-raw,format=BGRA", "!", "avenc_huffyuv", "!",
               "matroskamux", "!", "filesink", f"location={out}"]
        proc = subprocess.Popen(cmd)
        try:
            proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            proc.send_signal(2)  # SIGINT with -e: end of stream, so Matroska is closed properly
            proc.wait(timeout=30)
    call(bus, session, NAME + ".Session", "Stop", None, "()")


if __name__ == "__main__":
    main()
