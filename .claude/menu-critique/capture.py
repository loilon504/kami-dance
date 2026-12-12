"""The /dance menu in a real Claude Code, off screen: a detached tmux on its own socket, one session a scenario.

Each scenario starts claude on a fresh home (onboarding done, the folder trusted, tools/smoke.py's session: a question
and a reply with room beside it) with this mod (--plugin-dir) and a clean environment, types its steps, and writes
each capture as <out>/<scenario>-<step>.txt (plain) and .ansi (with colours and weights, tmux capture-pane -e).
Nothing is asked of the model.

usage: ANTHROPIC_API_KEY=dummy-not-a-key python3 -I capture.py <mod dir> <out dir> [scenario ...]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOCKET = "kamimenu"
PLAIN = {"TERM": "xterm-256color"}
GHOSTTY = {"TERM": "xterm-256color", "TERM_PROGRAM": "ghostty", "TERM_PROGRAM_VERSION": "1.4.0"}
VI = {"LC_ALL": "vi_VN.UTF-8"}
OPEN = [("text", "/dance"), ("wait", 0.8), ("key", "Enter"), ("menu", None), ("wait", 3.0), ("capture", "open")]

# name: (columns, rows, environment, settings, .claude.json, steps)
SCENARIOS = {
    "en-150": (150, 45, PLAIN, {}, {}, OPEN + [
        ("key", "Tab"), ("wait", 0.6), ("capture", "tab1"),
        ("key", "Tab"), ("wait", 0.6), ("capture", "tab2"),
        ("key", "Tab"), ("wait", 0.6), ("capture", "tab3"),
        ("key", "Escape"), ("wait", 1.5), ("capture", "closed"),
        ("text", "/dance sideways"), ("wait", 0.8), ("key", "Enter"), ("wait", 2.0), ("capture", "bad-word"),
        ("text", "/dance help"), ("wait", 0.8), ("key", "Enter"), ("wait", 2.0), ("capture", "help"),
    ]),
    "en-220": (220, 50, PLAIN, {}, {}, OPEN),
    "en-100": (100, 34, PLAIN, {}, {}, OPEN),
    "en-80": (80, 26, PLAIN, {}, {}, OPEN),
    "vi-150": (150, 45, {**PLAIN, **VI}, {}, {}, OPEN),
    "vi-220": (220, 50, {**PLAIN, **VI}, {}, {}, OPEN),
    "theme-dark": (150, 45, PLAIN, {}, {"theme": "dark"}, OPEN),
    "theme-light": (150, 45, PLAIN, {}, {"theme": "light"}, OPEN),
    "ghostty": (150, 45, GHOSTTY, {}, {}, OPEN + [("wait", 3.0), ("capture", "later")]),
    "tmux": (150, 45, {"TERM": "tmux-256color", "TERM_PROGRAM": "tmux", "TMUX": "inherit"}, {}, {},
             OPEN + [("wait", 3.0), ("capture", "later")]),
    "reduced": (150, 45, PLAIN, {"prefersReducedMotion": True}, {}, OPEN),
    # Claude Code 2.1.346 takes "default" or "fullscreen" (classic is "default").
    "classic": (150, 45, PLAIN, {"tui": "default"}, {}, OPEN),
    # Focus: on (autofocus), off, then the height's minus; Enter there says 3 is the smallest.
    "size3": (150, 45, PLAIN, {}, {}, [("options", {"size": "3"})] + OPEN + [
        ("key", "Tab"), ("wait", 0.4), ("key", "Tab"), ("wait", 0.6), ("capture", "minus"),
        ("key", "Enter"), ("wait", 1.0), ("capture", "toast"),
    ]),
    # A fresh home has no theme, which Claude takes as dark: these set the auto theme.
    "auto-150": (150, 45, PLAIN, {}, {"theme": "auto"}, OPEN),
    "vi-auto-150": (150, 45, {**PLAIN, **VI}, {}, {"theme": "auto"}, OPEN),
    "en-120": (120, 40, PLAIN, {}, {}, OPEN),
    "en-130": (130, 40, PLAIN, {}, {}, OPEN),
    # Where the dock gets narrowest before Claude moves the pane to the bottom.
    "en-110": (110, 40, PLAIN, {}, {}, OPEN),
    "en-105": (105, 40, PLAIN, {}, {}, OPEN),
    "vi-110": (110, 40, {**PLAIN, **VI}, {}, {}, OPEN),
    # The layout pass: her beside or under the rows, by height and width; the inline form.
    **{f"L-{c}-h{h}": (c, r, PLAIN, {}, {}, [("options", {"size": str(h)})] + OPEN)
       for c, r, hs in ((220, 50, (15,)), (150, 45, (3, 4, 9, 10, 12, 15)), (110, 40, (4, 9)),
                        (105, 40, (4,)), (100, 34, (4,)), (80, 26, (4, 12)))
       for h in hs},
    "L-vi-150-h4": (150, 45, {**PLAIN, **VI}, {}, {}, [("options", {"size": "4"})] + OPEN),
    "L-vi-80-h4": (80, 26, {**PLAIN, **VI}, {}, {}, [("options", {"size": "4"})] + OPEN),
    "L-tmux-80-h4": (80, 26, {"TERM": "tmux-256color", "TERM_PROGRAM": "tmux", "TMUX": "inherit"}, {}, {},
                     [("options", {"size": "4"})] + OPEN + [("wait", 3.0), ("capture", "later")]),
    "L-classic-150-h4": (150, 45, PLAIN, {"tui": "default"}, {}, [("options", {"size": "4"})] + OPEN),
    "L-light-150-h4": (150, 45, PLAIN, {}, {"theme": "light"}, [("options", {"size": "4"})] + OPEN),
    # F3: are the chat's lost words hers? The same dock with her hidden, and with her on diffs only.
    "F3-off": (150, 45, PLAIN, {}, {}, [("options", {"show": "off"})] + OPEN),
    "F3-diffs": (150, 45, PLAIN, {}, {}, [("options", {"places": "diffs"})] + OPEN),
    # F3 without the menu: the chat at the width it has beside the dock.
    **{f"F3-{c}-nomenu": (c, 45, PLAIN, {}, {}, [("wait", 6.0), ("capture", "chat")]) for c in (89, 73, 67, 62)},
    # F10: a press writes /config and reloads the mod: where is focus after it, and what do quick presses do?
    "F10-walk": (150, 45, PLAIN, {}, {}, [("user-config", None)] + OPEN + [
        *[step for _ in range(10) for step in (("key", "Tab"), ("wait", 0.3))], ("wait", 0.5), ("capture", "on-off"),
        ("key", "Enter"), ("wait", 0.3), ("capture", "0.3s"), ("wait", 3.0), ("capture", "3s"),
        ("key", "Tab"), ("wait", 0.6), ("capture", "tab-after"),
    ]),
    "F10-plus3": (150, 45, PLAIN, {}, {}, [("user-config", None)] + OPEN + [
        *[step for _ in range(3) for step in (("key", "Tab"), ("wait", 0.3))], ("wait", 0.5), ("capture", "on-plus"),
        ("key", "Enter"), ("wait", 0.15), ("key", "Enter"), ("wait", 0.15), ("key", "Enter"),
        ("wait", 0.3), ("capture", "0.3s"), ("wait", 4.0), ("capture", "4s"),
    ]),
    "F10-plus3-fine": (150, 45, PLAIN, {}, {}, [("user-config", None)] + OPEN + [
        *[step for _ in range(3) for step in (("key", "Tab"), ("wait", 0.3))], ("wait", 0.5),
        ("key", "Enter"), ("wait", 0.15), ("key", "Enter"), ("wait", 0.15), ("key", "Enter"),
        *[step for i in range(1, 25) for step in (("wait", 0.1), ("capture", f"t{i:02d}"))],
    ]),
    # F14: a refused save (the height is set by --settings, so Claude refuses to write it) said under the rows.
    "F14-refused": (150, 45, PLAIN, {}, {}, OPEN + [
        *[step for _ in range(3) for step in (("key", "Tab"), ("wait", 0.3))],
        ("key", "Enter"), ("wait", 0.2), ("capture", "0.2s"), ("wait", 1.0), ("capture", "1.2s"),
        ("wait", 3.0), ("capture", "refused"), ("key", "Tab"), ("key", "Tab"), ("key", "Tab"), ("wait", 0.3),
        ("key", "Enter"), ("wait", 1.0), ("capture", "next-press"),
    ]),
    # F24: /dance typed with the menu open (focus back on the prompt) closes it, saying nothing.
    "F24-close": (150, 45, PLAIN, {}, {}, OPEN + [
        ("key", "C-x"), ("key", "Tab"), ("wait", 0.6), ("capture", "prompt"),
        ("text", "/dance"), ("wait", 0.8), ("key", "Enter"), ("wait", 2.0), ("capture", "closed"),
    ]),
    # Audit: do the arrow keys move between buttons, as the menu's hint says? And a shorter bottom panel.
    "A-arrows": (150, 45, PLAIN, {}, {}, OPEN + [
        ("key", "Down"), ("wait", 0.5), ("capture", "down1"), ("key", "Down"), ("wait", 0.5), ("capture", "down2"),
        ("key", "Right"), ("wait", 0.5), ("capture", "right1"),
    ]),
    "A-80x20": (80, 20, PLAIN, {}, {}, OPEN + [("key", "Down"), ("wait", 0.5), ("capture", "down1")]),
    # Prototype: the choices as Claude's Select (one stop a row).
    "P-select": (150, 45, PLAIN, {}, {}, [("user-config", None)] + OPEN + [
        ("key", "Right"), ("wait", 0.5), ("capture", "right"), ("key", "Down"), ("wait", 0.5), ("capture", "down"),
        ("key", "Tab"), ("wait", 0.5), ("capture", "tab"), ("key", "Enter"), ("wait", 0.8), ("capture", "enter"),
        ("key", "Down"), ("wait", 0.4), ("capture", "enter-down"), ("key", "Enter"), ("wait", 2.0), ("capture", "picked"),
    ]),
    # Distill: a row is one stop; Up/Down/Tab go row to row, Left/Right change the row.
    "K-keys": (150, 45, PLAIN, {}, {"theme": "light"}, [("user-config", None)] + OPEN + [
        ("key", "Down"), ("wait", 0.4), ("capture", "down1"),
        ("key", "Down"), ("wait", 0.4), ("capture", "down2"),
        ("key", "Right"), ("wait", 0.4), ("capture", "right"),
        ("key", "Tab"), ("wait", 0.4), ("capture", "tab"),
        ("key", "BTab"), ("wait", 0.4), ("capture", "shift-tab"),
        ("key", "Up"), ("wait", 0.4), ("key", "Left"), ("wait", 0.2), ("key", "Left"), ("wait", 0.4), ("capture", "left2"),
        ("wait", 3.0), ("capture", "after-reload"), ("key", "Down"), ("wait", 0.5), ("capture", "after-reload-down"),
    ]),
    # Clarify: her hidden; Walking paused under Reduce motion.
    "C-hidden": (150, 45, PLAIN, {}, {}, [("options", {"show": "off"})] + OPEN),
    # Adapt: 4 rows above the prompt; Down walks the rows into view, the notes name the rest.
    "D-80x20": (80, 20, PLAIN, {}, {"theme": "auto"}, [("user-config", None)] + OPEN + [
        ("key", "Down"), ("wait", 0.4), ("key", "Down"), ("wait", 0.4), ("key", "Down"), ("wait", 0.5), ("capture", "down3"),
        ("key", "Down"), ("wait", 0.5), ("capture", "down4"),
        ("key", "Down"), ("wait", 0.5), ("capture", "down5"),
        ("key", "Up"), ("wait", 0.4), ("key", "Up"), ("wait", 0.4), ("key", "Up"), ("wait", 0.4), ("key", "Up"),
        ("wait", 0.5), ("capture", "up4"),
    ]),
    "D-vi-80x20": (80, 20, {**PLAIN, **VI}, {}, {"theme": "auto"}, OPEN),
    # The bottom panel in a small terminal: does focus moving down bring the rest into view?
    "en-80-tabs": (80, 26, PLAIN, {}, {}, OPEN + [
        *[step for _ in range(14) for step in (("key", "Tab"), ("wait", 0.3))], ("wait", 0.5), ("capture", "tab14"),
    ]),
}


def tmux(*args: str) -> str:
    return subprocess.run(["tmux", "-L", SOCKET, "-f", "/dev/null", *args], capture_output=True, text=True).stdout


def screen(target: str, colours: bool = False) -> str:
    return tmux("capture-pane", "-p", *(["-e"] if colours else []), "-t", target)


def wait_for(target: str, words: tuple[str, ...], seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        text = screen(target)
        if any(word in text for word in words):
            return True
        time.sleep(0.3)
    return False


def run(mod: Path, out: Path, name: str) -> None:
    cols, rows, terminal, extra_settings, extra_config, steps = SCENARIOS[name]
    claude = shutil.which("claude") or "claude"
    version = subprocess.run([claude, "--version"], capture_output=True, text=True).stdout.split(" ")[0].strip()
    sys.path.insert(0, str(mod / "tools"))
    import smoke  # noqa: E402

    home = Path(tempfile.mkdtemp(prefix="kami-menu-home-"))
    cwd = os.path.realpath(tempfile.mkdtemp(prefix="kami-menu-cwd-"))
    smoke.seed_home(home, cwd, version)
    if extra_config:
        config = json.loads((home / ".claude.json").read_text())
        config.update(extra_config)
        (home / ".claude.json").write_text(json.dumps(config))
    smoke.write_session(home / ".claude", cwd, version)
    options = {"size": "4"}
    for step in steps:
        if step[0] == "options":
            options.update(step[1])
    settings = {
        "tui": "fullscreen",
        "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
        "pluginConfigs": {n: {"options": options} for n in ("kami-dance@inline", "kami-dance")},
        **extra_settings,
    }
    # A press writes /config: with the options in --settings Claude refuses it, so they go to the user's settings.
    if any(step[0] == "user-config" for step in steps):
        user = home / ".claude" / "settings.json"
        saved = json.loads(user.read_text()) if user.exists() else {}
        saved["pluginConfigs"] = settings.pop("pluginConfigs")
        user.write_text(json.dumps(saved))
    log = out / f"{name}.kami.log"
    log.unlink(missing_ok=True)
    env = {
        "HOME": str(home), "PATH": os.environ["PATH"], "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "COLORTERM": "truecolor",
        "ANTHROPIC_API_KEY": os.environ["ANTHROPIC_API_KEY"], "KAMI_DANCE_LOG": str(log),
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1",
        "DISABLE_AUTOUPDATER": "1",
    }
    env.update({k: v for k, v in terminal.items() if k != "TMUX"})
    keep_tmux = terminal.get("TMUX") == "inherit"
    argv = [claude, "--resume", smoke.SESSION, "--plugin-dir", str(mod), "--settings", json.dumps(settings)]
    script = home / "run.sh"
    exports = "".join(f"{k}={json.dumps(v)} " for k, v in env.items())
    tmux_var = ' TMUX="$TMUX" TMUX_PANE="$TMUX_PANE"' if keep_tmux else ""
    script.write_text(
        f"cd {json.dumps(cwd)}\nexec env -i{tmux_var} {exports}" + " ".join(json.dumps(a) for a in argv) + "\n")
    target = name
    tmux("kill-session", "-t", name)
    tmux("new-session", "-d", "-s", name, "-x", str(cols), "-y", str(rows), f"sh {script}; echo EXITED $?; sleep 300")
    tmux("set-option", "-t", name, "remain-on-exit", "on")
    if not wait_for(target, ("step p", "rest on it"), 40):
        print(f"{name}: the session never showed", file=sys.stderr)
    time.sleep(2.0)
    for step in steps:
        kind, value = step
        if kind == "text":
            tmux("send-keys", "-t", target, "-l", value)
        elif kind == "key":
            tmux("send-keys", "-t", target, value)
        elif kind == "wait":
            time.sleep(value)
        elif kind == "menu":
            if not wait_for(target, ("Dancer", "Cô bé", "settings", "cài đặt"), 15):
                print(f"{name}: the menu never showed", file=sys.stderr)
        elif kind == "capture":
            (out / f"{name}-{value}.txt").write_text(screen(target))
            (out / f"{name}-{value}.ansi").write_text(screen(target, colours=True))
            print(f"{name}-{value}", flush=True)
    meta = {"columns": cols, "rows": rows, "terminal": terminal, "settings": extra_settings, "config": extra_config,
            "options": options, "claude": version}
    (out / f"{name}.json").write_text(json.dumps(meta, indent=2))
    tmux("kill-session", "-t", name)
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(cwd, ignore_errors=True)


def main() -> None:
    mod, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[3:] or list(SCENARIOS):
        run(mod, out, name)
    tmux("kill-server")


if __name__ == "__main__":
    main()
