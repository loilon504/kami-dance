"""Write <dir>/run.sh: Claude with this mod (height 15, real pictures forced as the README's herdr setup does) in a
fresh home with smoke.py's ready-made session, to run inside a herdr pane. No network use beyond what it needs.
usage: python3 -I herdr_claude.py <dir> [size]
"""
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import smoke  # noqa: E402

out = Path(sys.argv[1]).resolve()
size = sys.argv[2] if len(sys.argv) > 2 else "15"
claude = shutil.which("claude") or "claude"
version = os.popen(f"'{claude}' --version").read().split(" ")[0].strip()
home, cwd = out / "home", out / "cwd"
home.mkdir(parents=True, exist_ok=True)
cwd.mkdir(parents=True, exist_ok=True)
smoke.seed_home(home, str(cwd), version)
smoke.write_session(home / ".claude", str(cwd), version)
settings = {
    "tui": "fullscreen",
    "enabledPlugins": {"kami-dance@local-mods": False, "kami-dance@kami-dance": False},
    "pluginConfigs": {name: {"options": {"size": size}} for name in ("kami-dance@inline", "kami-dance")},
    "env": {"CLAUDE_CODE_FORCE_TERMINAL_IMAGES": "1"},
}
env = {"HOME": str(home), "ANTHROPIC_API_KEY": "sk-ant-not-a-real-key-0000000000",
       "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1",
       "DISABLE_AUTOUPDATER": "1", "KAMI_DANCE_LOG": str(out / "kami.log")}
argv = [claude, "--resume", smoke.SESSION, "--plugin-dir", str(smoke.MOD), "--settings", json.dumps(settings)]
script = ["#!/bin/sh", f"cd {shlex.quote(str(cwd))}"]
script += [f"export {k}={shlex.quote(v)}" for k, v in env.items()]
script += ["unset CLAUDE_CONFIG_DIR CLAUDECODE CLAUDE_CODE_ENTRYPOINT", "exec " + " ".join(map(shlex.quote, argv))]
(out / "run.sh").write_text("\n".join(script) + "\n")
print(out / "run.sh")
