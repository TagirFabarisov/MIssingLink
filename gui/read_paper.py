"""One model call that reads an uploaded paper and lists what it has and lacks.

The call goes through the `claude` command of this computer, which the user has installed and signed in. The
text of the paper is sent to that service. Without the command the viewer places the paper by its text alone,
and nothing leaves the computer.

The instruction given to the model is prompts/read_upload.md, a short form of the instruction used for the
analysed papers (experiments/method01/prompts/extract_profile.md).
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PROMPT = (Path(__file__).parent / "prompts" / "read_upload.md").read_text()
MODEL = os.environ.get("MISSINGLINK_MODEL", "sonnet")
MAX_CHARS = 24000                                    # the first part of the paper is enough for its lists


def available():
    return shutil.which("claude") is not None


def read_paper(text, timeout=300):
    """Return {"field", "summary", "has": [text], "lacks": [text]} for the paper text."""
    if not available():
        raise RuntimeError("the claude command is not installed")
    with tempfile.TemporaryDirectory() as empty:     # run in an empty folder and without tools: the model sees only the text
        r = subprocess.run(["claude", "-p", "--model", MODEL, "--tools", "", "--no-session-persistence", "--output-format", "json"],
                           input=PROMPT.replace("{TEXT}", text[:MAX_CHARS]), capture_output=True, text=True, timeout=timeout, cwd=empty)
    if r.returncode != 0:
        raise RuntimeError(f"claude ended with code {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    reply = json.loads(r.stdout).get("result") or ""
    found = re.search(r"\{.*\}", reply, re.S)        # the JSON object inside the reply
    if not found:
        raise RuntimeError("the model gave no list")
    raw = json.loads(found.group())
    items = lambda key: [str(i["neutral"]).strip() for i in raw.get(key, []) if isinstance(i, dict) and i.get("neutral")]
    return {"field": str(raw.get("field", "")), "summary": str(raw.get("summary", "")), "has": items("has"), "lacks": items("lacks")}
