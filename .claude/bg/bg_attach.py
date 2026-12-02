"""Does a picture escape stay whole through a background session's relay? Start Claude with this mod as a background
session (--bg, fresh home, a ready-made session, a fake key: nothing is asked of the model), then attach to it N
times in a pty, each for SECONDS, recording every byte the viewer writes. Scan each record with apc_scan.py.
usage: python3 -I bg_attach.py <out dir> [attaches 6] [seconds 8] [size 15]
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "tools"))
import ptyrun  # noqa: E402
import smoke  # noqa: E402

out = Path(sys.argv[1]).resolve()
attaches = int(sys.argv[2]) if len(sys.argv) > 2 else 6
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 8
size = sys.argv[4] if len(sys.argv) > 4 else "15"
out.mkdir(parents=True, exist_ok=True)
claude = shutil.which("claude") or "claude"
version = os.popen(f"'{claude}' --version").read().split(" ")[0].strip()
os.environ["ANTHROPIC_API_KEY"] = "sk-ant-not-a-real-key-0000000000"
home, cwd = out / "home", out / "cwd"
home.mkdir(exist_ok=True)
cwd.mkdir(exist_ok=True)
smoke.seed_home(home, str(cwd), version)
smoke.write_session(home / ".claude", str(cwd), version)
env = {k: v for k, v in os.environ.items() if not k.startswith(("HERDR_", "KITTY_", "GHOSTTY_", "CLAUDE"))}
env.update(HOME=str(home), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1",
           DISABLE_ERROR_REPORTING="1", DISABLE_AUTOUPDATER="1", KAMI_DANCE_LOG=str(out / "kami.log"),
           TERM="xterm-kitty", KITTY_WINDOW_ID="1", TERM_PROGRAM="kitty", CLAUDE_CODE_FORCE_TERMINAL_IMAGES="1",
           ANTHROPIC_API_KEY=os.environ["ANTHROPIC_API_KEY"])
settings = {
    "tui": "fullscreen",
    "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
    "pluginConfigs": {name: {"options": {"size": size}} for name in ("kami-dance@inline", "kami-dance")},
    "env": {"CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1"},
}
start = subprocess.run([claude, "--bg", "--resume", smoke.SESSION, "--plugin-dir", str(smoke.MOD),
                        "--settings", json.dumps(settings)], cwd=cwd, env=env, capture_output=True, text=True,
                       timeout=120)
(out / "bg-start.txt").write_text(start.stdout + start.stderr)
print("bg start exit", start.returncode, (start.stdout + start.stderr).strip()[-300:])
time.sleep(6)
for i in range(attaches):
    record = out / f"attach-{i}.bin"
    ptyrun.record(str(record), seconds, str(cwd), [claude, "attach", smoke.SESSION[:8]], env, [], (120, 40), None)
    scan = subprocess.run([sys.executable, "-I", str(here / "apc_scan.py"), str(record)], capture_output=True,
                          text=True)
    print(f"attach {i}: {scan.stdout.strip() or scan.stderr.strip()[-300:]}", flush=True)
    time.sleep(1)
stop = subprocess.run([claude, "stop", smoke.SESSION[:8]], cwd=cwd, env=env, capture_output=True, text=True,
                      timeout=60)
print("stop:", stop.returncode, (stop.stdout + stop.stderr).strip()[-200:])
