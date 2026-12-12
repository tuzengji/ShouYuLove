#!/usr/bin/env python3
"""Install or update the homepage message board on the server (run as root from the uploaded directory).

It owns its own account, state directory, unit and Nginx snippet. The snippet only takes effect once the
homepage snippet includes it, which a homepage release does; this installer does not reload Nginx.
"""
from pathlib import Path
import hashlib
import json
import pwd
import shutil
import subprocess
import time
import urllib.request

source = Path(__file__).resolve().parent
ACCOUNT = "shouyulove-feedback"
targets = {
    "server.py": (Path("/opt/shouyulove-feedback/server.py"), 0o644),
    "shouyulove-feedback.service": (Path("/etc/systemd/system/shouyulove-feedback.service"), 0o644),
    "nginx-feedback.conf": (Path("/etc/nginx/snippets/shouyulove-feedback.conf"), 0o644),
    "shouyulove-feedback": (Path("/usr/local/bin/shouyulove-feedback"), 0o755),
}
try:
    pwd.getpwnam(ACCOUNT)
except KeyError:
    subprocess.run(["useradd", "--system", "--no-create-home", "--home-dir", "/nonexistent",
                    "--shell", "/usr/sbin/nologin", ACCOUNT], check=True)
for name, (destination, mode) in targets.items():
    destination.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    if not destination.exists() or destination.read_bytes() != (source / name).read_bytes():
        shutil.copyfile(source / name, destination)
    destination.chmod(mode)
subprocess.run(["systemctl", "daemon-reload"], check=True)
subprocess.run(["systemctl", "enable", "shouyulove-feedback.service"], check=True)
subprocess.run(["systemctl", "restart", "shouyulove-feedback.service"], check=True)
for _ in range(50):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8770/__syl/feedback", timeout=3) as response:
            board = json.loads(response.read())
        break
    except OSError:
        time.sleep(.2)
else:
    raise AssertionError("The message board did not come up")
state = Path("/var/lib/shouyulove-feedback")
result = {"active": subprocess.check_output(["systemctl", "is-active", "shouyulove-feedback.service"], text=True).strip(),
          "files": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path, _ in targets.values()},
          "state": {path.name: [oct(path.stat().st_mode & 0o777), path.owner()] for path in [state, *sorted(state.iterdir())]},
          "messages": board["total"]}
print(json.dumps(result, indent=2))
