"""The README demo inside a real terminal: a saved session (an Edit's diff and a reply), Claude with this mod.

Run inside the terminal to film (film.sh opens Ghostty on it). First it paints the whole terminal magenta and waits
for <go file>, so the filmer can find the terminal's cells on the screen. Then it starts claude on the session in a
pty, passes every byte through, records when the terminal took each one (tools/ptyrun.py's format, so tools/meter.py
measures it), and types the given keys at their times (seconds after claude started).

usage: python3 -I demo_run.py <mod dir> <size> <out dir> <go file> <seconds> [--key T:TEXT ...]
  TEXT takes backslash escapes (\\x1b[5~ is Page Up).
Writes <out dir>/demo.bin (+ .meta.json: wall_start, the wall clock when claude started) and <out dir>/kami.log.
"""
import fcntl
import json
import os
import pty
import select
import shutil
import signal
import struct
import sys
import tempfile
import termios
import time
import tty
import uuid
from pathlib import Path

SESSION = "6c2d9a40-5b1e-4f7a-8c3d-2e9f0a1b7d55"
PROMPT = "Let greet.py greet someone by name, with an option to shout."
BEFORE = 'import argparse\n\n\ndef main():\n    print("Hello, world!")\n\n\nif __name__ == "__main__":\n    main()\n'
OLD = 'def main():\n    print("Hello, world!")'
NEW = '''def greet(name, shout=False):
    """The greeting, in capitals when shouting."""
    text = f"Hello, {name}!"
    return text.upper() if shout else text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="world")
    parser.add_argument("--shout", action="store_true")
    args = parser.parse_args()
    print(greet(args.name, args.shout))'''
REPLY = """Done. `greet.py` now takes two flags:

- `--name NAME`: who to greet
- `--shout`: greet in capitals

The greeting moved into `greet()`,
so it can be tested on its own:

- `greet("Kami")` is `Hello, Kami!`
- `greet("Kami", True)` is `HELLO, KAMI!`

Without flags it still says `Hello, world!`.

Run `python greet.py --name Kami --shout` to try it: it prints `HELLO, KAMI!` in capitals."""


def write_session(config: Path, cwd: str, version: str) -> None:
    """The question, an Edit of greet.py with its diff, and the reply, as a session file claude --resume reads."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import smoke  # noqa: E402

    after = BEFORE.replace(OLD, NEW)
    path = os.path.join(cwd, "greet.py")
    Path(path).write_text(after)
    old_lines, new_lines = BEFORE.rstrip("\n").split("\n"), after.rstrip("\n").split("\n")
    hunk = ([" " + l for l in old_lines[:3]] + ["-" + l for l in OLD.split("\n")] + ["+" + l for l in NEW.split("\n")]
            + [" " + l for l in old_lines[5:]])
    patch = [{"oldStart": 1, "oldLines": len(old_lines), "newStart": 1, "newLines": len(new_lines), "lines": hunk}]
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    ids = [str(uuid.uuid4()) for _ in range(5)]
    tool = "toolu_01DemoGreetEditKamiDance0"
    base = {"isSidechain": False, "userType": "external", "cwd": cwd, "sessionId": SESSION, "version": version,
            "timestamp": now}
    msg = lambda mid, content: {"id": mid, "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                                "content": content, "stop_reason": "end_turn", "stop_sequence": None,
                                "usage": {"input_tokens": 1, "output_tokens": 1}}
    lines = [
        {**base, "parentUuid": None, "type": "user", "uuid": ids[0], "message": {"role": "user", "content": PROMPT}},
        {**base, "parentUuid": ids[0], "type": "assistant", "uuid": ids[1],
         "message": msg("msg_demo_1", [{"type": "tool_use", "id": tool, "name": "Edit",
                                        "input": {"file_path": path, "old_string": OLD, "new_string": NEW,
                                                  "replace_all": False}}])},
        {**base, "parentUuid": ids[1], "type": "user", "uuid": ids[2],
         "message": {"role": "user", "content": [{"tool_use_id": tool, "type": "tool_result",
                                                  "content": f"The file {path} has been updated successfully."}]},
         "toolUseResult": {"filePath": path, "oldString": OLD, "newString": NEW, "originalFile": BEFORE,
                           "structuredPatch": patch, "userModified": False, "replaceAll": False},
         "sourceToolAssistantUUID": ids[1]},
        {**base, "parentUuid": ids[2], "type": "assistant", "uuid": ids[3],
         "message": msg("msg_demo_2", [{"type": "text", "text": REPLY}])},
    ]
    folder = smoke.project_dir(config, cwd)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{SESSION}.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))


def main() -> None:
    mod, size, out, go, seconds = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]), sys.argv[4], float(sys.argv[5])
    rest = sys.argv[6:]
    keys = sorted((float(rest[i + 1].split(":", 1)[0]), rest[i + 1].split(":", 1)[1].encode().decode("unicode_escape").encode("latin-1"))
                  for i in range(len(rest)) if rest[i] == "--key")
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(mod / "tools"))
    import smoke  # noqa: E402

    # Magenta over every cell until the filmer has found us.
    rows, cols = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8))[:2]
    os.write(1, b"\x1b[?25l\x1b[48;2;255;0;255m\x1b[2J" + (b" " * cols) * rows)
    while not os.path.exists(go):
        time.sleep(0.05)
    os.write(1, b"\x1b[0m\x1b[2J\x1b[H")

    claude = shutil.which("claude") or "claude"
    version = os.popen(f"'{claude}' --version").read().split(" ")[0].strip() or "2.1.0"
    home = Path(tempfile.mkdtemp(prefix="kami-home-"))
    cwd = os.path.realpath(tempfile.mkdtemp(prefix="kami-cwd-"))
    smoke.seed_home(home, cwd, version)
    write_session(home / ".claude", cwd, version)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    env.update(HOME=str(home), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1",
               DISABLE_ERROR_REPORTING="1", DISABLE_AUTOUPDATER="1", KAMI_DANCE_LOG=str(out.resolve() / "kami.log"))
    settings = {
        "tui": "fullscreen",
        "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
        "pluginConfigs": {name: {"options": {"size": size, **({"pictures": os.environ["KAMI_FILM_PICTURES"]}
                                                         if os.environ.get("KAMI_FILM_PICTURES") else {})}}
                          for name in ("kami-dance@inline", "kami-dance")},
    }
    argv = [claude, "--resume", SESSION, "--permission-mode", "manual", "--plugin-dir", str(mod),
            "--settings", json.dumps(settings)]
    win = fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8)
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe(argv[0], argv, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, win)
    saved = termios.tcgetattr(0)
    tty.setraw(0)
    wall = time.time()
    t0 = time.perf_counter()
    rec = open(out / "demo.bin", "wb")
    try:
        while (now := time.perf_counter() - t0) < seconds:
            while keys and keys[0][0] <= now:
                os.write(fd, keys.pop(0)[1])
            ready, _, _ = select.select([fd, 0], [], [], 0.01)
            if fd in ready:
                try:
                    chunk = os.read(fd, 1 << 16)
                except OSError:
                    break
                if not chunk:
                    break
                view = memoryview(chunk)
                while view:
                    view = view[os.write(1, view):]
                rec.write(struct.pack("<dI", time.perf_counter() - t0, len(chunk)) + chunk)
            if 0 in ready:
                os.write(fd, os.read(0, 1024))
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, saved)
        rec.close()
        json.dump({"wall_start": wall}, open(out / "demo.bin.meta.json", "w"))
        os.kill(pid, signal.SIGTERM)


if __name__ == "__main__":
    main()
