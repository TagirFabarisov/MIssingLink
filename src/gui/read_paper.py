"""Model calls that read a paper and list what it has and lacks.

The calls go through the `claude` command of this computer, which the user has installed and signed in. The
text of the paper is sent to that service. Without the command the viewer places an upload by its text alone,
and nothing leaves the computer.

read_paper() is used by the viewer for an upload: it reads the first part of the text with the short
instruction src/prompts/read_upload.md. ask() is the single call behind it; src/describe_papers.py uses it
with the full instruction (src/prompts/extract_profile.md) on whole papers.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PROMPT = (Path(__file__).parent.parent / "prompts" / "read_upload.md").read_text()
MODEL = os.environ.get("MISSINGLINK_MODEL", "sonnet")
SYSTEM = "You describe research papers for a research tool. Follow the instructions in the message."
MAX_CHARS = 24000                                    # the first part of the paper is enough for the lists of an upload


def available():
    return shutil.which("claude") is not None


def ask(prompt, timeout=600):
    """One model call. Returns the JSON object found in the reply and the number of tokens the call used."""
    if not available():
        raise RuntimeError("the claude command is not installed")
    with tempfile.TemporaryDirectory() as empty:     # run in an empty folder and without tools: the model sees only the text
        r = subprocess.run(["claude", "-p", "--model", MODEL, "--tools", "", "--no-session-persistence", "--output-format", "json",
                            "--system-prompt", SYSTEM], input=prompt, capture_output=True, text=True, timeout=timeout, cwd=empty)
    if r.returncode != 0:
        raise RuntimeError(f"claude ended with code {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    out = json.loads(r.stdout)
    tokens = sum(v for k, v in (out.get("usage") or {}).items() if k.endswith("_tokens") and isinstance(v, int))
    found = re.search(r"\{.*\}", out.get("result") or "", re.S)        # the JSON object inside the reply
    if not found:
        raise RuntimeError("the model gave no list")
    return json.loads(found.group()), tokens


def read_paper(text):
    """Return {"field", "summary", "has": [text], "lacks": [text]} for the text of an upload."""
    raw, _ = ask(PROMPT.replace("{TEXT}", text[:MAX_CHARS]), timeout=300)
    items = lambda key: [str(i["neutral"]).strip() for i in raw.get(key, []) if isinstance(i, dict) and i.get("neutral")]
    return {"field": str(raw.get("field", "")), "summary": str(raw.get("summary", "")), "has": items("has"), "lacks": items("lacks")}
