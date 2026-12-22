"""Record kami-dance in a pseudo-terminal and check how smoothly her pictures reach it.

Writes a session (a question and a reply with room beside it) for a working folder, starts claude on it with this
mod (--plugin-dir) in a pty that says it is kitty, records every byte for --seconds, then measures the frames inside
the walks the mod logged (tools/meter.py). Passes when, while she walks, frames come at --min-fps or more and the
slowest 1% are under --max-p99 ms apart.

usage: python3 -I tools/smoke.py [--size 7] [--seconds 30] [--out DIR] [--fresh-home]
                                 [--terminal kitty|herdr|herdr-bare|plain]
                                 [--min-fps 58] [--max-p99 25] [--away] [--claude PATH]
  --fresh-home  a new HOME seeded to skip onboarding and the trust dialog, as on CI; needs ANTHROPIC_API_KEY set
                (any value: the session is only shown, nothing is asked of the model)
  --terminal    kitty (default): pictures forced on; herdr: herdr's env, pictures turned on as the README says
                (CLAUDE_CODE_FORCE_TERMINAL_IMAGES in the environment); herdr-bare: herdr's env and nothing else,
                Claude refuses pictures and she must fall back to block characters; plain: none, block characters
                from the start
  --away        the terminal loses the focus for AWAY_SECONDS before the end's last 5 s: she must send no picture
                while it is gone, and dance on when it is back (the only checks then)
Writes <out>/smoke.bin (+ .meta.json), <out>/kami.log, <out>/result.json. Exit 0 on a pass.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import meter  # noqa: E402
import ptyrun  # noqa: E402

MOD = Path(__file__).resolve().parent.parent
SESSION = "3a1f0c52-7d9e-4b6a-9a51-6b0d2f1e8c11"
AWAY_SECONDS = 8
REPLY = "\n".join(
    ["Here is the plan:", ""]
    + [f"- step {c}" for c in "abcdefghijklmnop"]
    + ["", "This last line is a long line of words that runs far across the terminal window so she can rest on it."]
)


def project_dir(config: Path, cwd: str) -> Path:
    return config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", cwd)


def write_session(config: Path, cwd: str, version: str) -> None:
    """A question and its reply, as a session file claude --resume reads."""
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    user, reply = str(uuid.uuid4()), str(uuid.uuid4())
    base = {"isSidechain": False, "userType": "external", "cwd": cwd, "sessionId": SESSION, "version": version,
            "timestamp": now}
    lines = [
        {**base, "parentUuid": None, "type": "user", "uuid": user,
         "message": {"role": "user", "content": "Show me the plan."}},
        {**base, "parentUuid": user, "type": "assistant", "uuid": reply,
         "message": {"id": "msg_smoke", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
                     "content": [{"type": "text", "text": REPLY}], "stop_reason": "end_turn", "stop_sequence": None,
                     "usage": {"input_tokens": 1, "output_tokens": 1}}},
    ]
    folder = project_dir(config, cwd)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{SESSION}.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))


def seed_home(home: Path, cwd: str, version: str) -> None:
    """A home where claude has been set up: onboarding done, the folder trusted, the API key approved."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    config = {
        "hasCompletedOnboarding": True,
        "lastOnboardingVersion": version,
        "numStartups": 1,
        "projects": {cwd: {"hasTrustDialogAccepted": True, "allowedTools": []}},
        "customApiKeyResponses": {"approved": [key[-20:]] if key else [], "rejected": []},
    }
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    (home / ".claude.json").write_text(json.dumps(config))


def main() -> int:
    args = sys.argv[1:]
    opt = lambda name, default: args[args.index(name) + 1] if name in args else default
    size, seconds = opt("--size", "7"), float(opt("--seconds", "30"))
    terminal = opt("--terminal", "kitty")
    claude = opt("--claude", shutil.which("claude") or "claude")
    out = Path(opt("--out", tempfile.mkdtemp(prefix="kami-smoke-"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fresh = "--fresh-home" in args
    version = os.popen(f"'{claude}' --version").read().split(" ")[0].strip() or "2.1.0"

    env = {k: v for k, v in os.environ.items() if not k.startswith(("HERDR_", "KITTY_", "GHOSTTY_", "CLAUDE"))}
    # Nothing on the network that the session does not need: it only shows a session, asks nothing.
    env.update(CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1", DISABLE_ERROR_REPORTING="1",
               DISABLE_AUTOUPDATER="1")
    env.pop("TERM_PROGRAM", None)
    env.pop("TMUX", None)
    keys: list[tuple[float, bytes]] = []
    if fresh:
        home = Path(tempfile.mkdtemp(prefix="kami-home-"))
        cwd = os.path.realpath(tempfile.mkdtemp(prefix="kami-cwd-"))
        seed_home(home, cwd, version)
        env["HOME"] = str(home)
        config = home / ".claude"
    else:
        cwd = os.path.realpath(os.path.expanduser("~/.cache/kami-dance-bench/fixture"))
        os.makedirs(cwd, exist_ok=True)
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR", os.path.expanduser("~/.claude")))
        # The trust dialog, where the folder is new: "Yes" is the second choice.
        keys = [(2.5, b"\x1b[B"), (3.0, b"\r")]
    write_session(config, cwd, version)

    settings: dict = {
        "tui": "fullscreen",
        "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
        "pluginConfigs": {name: {"options": {"size": size}} for name in ("kami-dance@inline", "kami-dance")},
    }
    if terminal == "kitty":
        env.update(TERM="xterm-kitty", KITTY_WINDOW_ID="1", TERM_PROGRAM="kitty", CLAUDE_CODE_FORCE_TERMINAL_IMAGES="1")
    elif terminal in ("herdr", "herdr-bare"):
        env.update(TERM="xterm-256color", TERM_PROGRAM="herdr", TERM_PROGRAM_VERSION="0.9.5")
        if terminal == "herdr":
            env["CLAUDE_CODE_FORCE_TERMINAL_IMAGES"] = "1"
    else:
        env.update(TERM="xterm-256color")
    back = seconds - 5
    if "--away" in args:
        keys += [(back - AWAY_SECONDS, b"\x1b[O"), (back, b"\x1b[I")]
    log = out / "kami.log"
    log.unlink(missing_ok=True)
    env["KAMI_DANCE_LOG"] = str(log)
    record = str(out / "smoke.bin")
    argv = [claude, "--resume", SESSION, "--plugin-dir", str(MOD), "--settings", json.dumps(settings)]
    start = min(10.0, seconds / 3)
    say = lambda line: print(f"smoke: {line}", file=sys.stderr, flush=True)
    say(f"recording {seconds:.0f} s, height {size}, terminal {terminal}{', fresh home' if fresh else ''}")
    ptyrun.record(record, seconds, cwd, argv, env, keys, (120, 40), [start, seconds - 0.5])
    say("measuring")

    text = log.read_text(encoding="utf8") if log.exists() else ""
    result = meter.measure(record, start, seconds, str(log) if log.exists() else None)
    result.update(size=size, terminal=terminal, fresh_home=fresh, claude=version, platform=sys.platform)
    result["refused"] = "pictures refused" in text
    result["pictures"] = "pictures: true" in text and not result["refused"]
    walking = result.get("walking", {})
    checks = {}
    if "--away" in args:
        # Half a second for the last frames on their way, and one to dance on.
        frames, _ = meter.frames_of(record)
        count = lambda a, b: sum(a <= t <= b for t in frames)
        result["away"] = {"before": count(start, back - AWAY_SECONDS), "gone": count(back - AWAY_SECONDS + 0.5, back),
                          "back": count(back + 1, seconds - 0.5)}
        checks["pictures drawn"] = result["pictures"] and result["away"]["before"] > 0
        checks["none sent while away"] = result["away"]["gone"] <= 1
        checks["dances on when back"] = result["away"]["back"] > 30
    elif terminal == "plain":
        checks["block characters"] = "pictures: false" in text and "sprite sextant-" in text
    elif terminal == "herdr-bare":
        checks["pictures refused"] = result["refused"]
        checks["block characters"] = "sprite sextant-" in text
        # Whether the fix (the mod's $.ui.log line) reached the screen, its words between the escapes.
        screen = re.sub(rb"\x1b(\[[0-9;?<>=]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)|_[^\x1b]*\x1b\\|.)", b"",
                        meter.bytes_of(record))
        result["fix_on_screen"] = b"CLAUDE_CODE_FORCE_TERMINAL_IMAGES" in screen
    else:
        checks["pictures drawn"] = result["pictures"] and result["all"]["frames"] > 0
        checks["walked"] = walking.get("windows", 0) >= 1 and walking.get("seconds", 0) >= 1.0
        checks[f"fps >= {opt('--min-fps', '58')}"] = walking.get("fps", 0) >= float(opt("--min-fps", "58"))
        checks[f"p99 < {opt('--max-p99', '25')} ms"] = walking.get("gap_ms", {}).get("p99", 1e9) < float(opt("--max-p99", "25"))
    result["checks"] = checks
    result["pass"] = all(checks.values())
    (out / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    if not result["pass"]:
        print(f"FAIL; log and record in {out}", file=sys.stderr)
        print(text[-3000:], file=sys.stderr)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
