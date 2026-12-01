"""Start claude with one copy of the mod on the smoke session, inside the terminal that runs this (Ghostty here).

The same session and settings as tools/smoke.py --fresh-home (a home seeded past onboarding, a question and a reply
with room beside it), but in a real terminal window, to film and screenshot. Pictures are not forced: the terminal's
own environment says it draws them.

usage: python3 -I ghostty_run.py <mod dir> <size> [walk on|off]
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

mod, size = Path(sys.argv[1]).resolve(), sys.argv[2]
walk = sys.argv[3] if len(sys.argv) > 3 else "on"
sys.path.insert(0, str(mod / "tools"))
import smoke  # noqa: E402

claude = shutil.which("claude") or "claude"
version = os.popen(f"'{claude}' --version").read().split(" ")[0].strip() or "2.1.0"
home = Path(tempfile.mkdtemp(prefix="kami-home-"))
cwd = os.path.realpath(tempfile.mkdtemp(prefix="kami-cwd-"))
smoke.seed_home(home, cwd, version)
smoke.write_session(home / ".claude", cwd, version)
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
env.update(HOME=str(home), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1",
           DISABLE_ERROR_REPORTING="1", DISABLE_AUTOUPDATER="1",
           KAMI_DANCE_LOG=os.environ.get("KAMI_LOG_OUT", str(home / "kami.log")))
settings = {
    "tui": "fullscreen",
    "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
    "pluginConfigs": {name: {"options": {"size": size, "walk": walk}} for name in ("kami-dance@inline", "kami-dance")},
}
os.chdir(cwd)
os.execvpe(claude, [claude, "--resume", smoke.SESSION, "--plugin-dir", str(mod), "--settings", json.dumps(settings)], env)
