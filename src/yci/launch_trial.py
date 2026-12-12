"""Supervised on-demand LaunchAgent trial in the logged-in user's domain."""

import json
import os
import re
import subprocess
import time
from .controller import LABEL, RUNTIME, plist


def launch(*args, check=True):
    result = subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True, timeout=30)
    if check and result.returncode:
        raise ValueError(
            f"launchctl {args[0]} failed ({result.returncode}): {result.stderr.strip()[:240]}"
        )
    return result


def trial():
    domain = f"gui/{os.getuid()}"
    label = LABEL + ".trial"
    service = domain + "/" + label
    if launch("print", service, check=False).returncode == 0:
        raise ValueError("Trial label already loaded. Inspect it before retrying.")
    config = plist(True)
    output = RUNTIME / (label + ".out.log")
    launch("bootstrap", domain, config["plist"])
    runs = []
    try:
        for _ in range(2):
            offset = output.stat().st_size if output.exists() else 0
            launch("kickstart", "-p", service)
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                state = launch("print", service).stdout
                if re.search(r"(?m)^\s*state = (?:not running|exited)\s*$", state):
                    if not re.search(r"(?m)^\s*last exit code = 0\s*$", state):
                        raise ValueError(
                            "Trial worker failed. Inspect the project trial error log."
                        )
                    with output.open("rb") as f:
                        f.seek(offset)
                        run = json.load(f)
                    if run["status"] not in ("partial", "complete") or run["api_calls"] != 0:
                        raise ValueError("Trial did not complete an offline reporting pass")
                    runs.append(
                        dict(run=run["run"], status=run["status"], api_calls=run["api_calls"])
                    )
                    break
                time.sleep(0.5)
            else:
                raise ValueError("Trial exceeded its deadline")
    finally:
        launch("bootout", service)
    return dict(
        label=label, runs=runs, unloaded=launch("print", service, check=False).returncode != 0
    )
