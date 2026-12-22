#!/usr/bin/env python3
"""Ask an AI for the 30 translations the third test needs, and save every answer unedited.

    python third-test/run.py claude     uses Claude Code, signed in on this computer
    python third-test/run.py gemini     uses the Gemini API; set GEMINI_API_KEY first

Each answer is one new conversation with no tools and no files, so it knows only what is
in the prompt. Answers already saved are skipped, so it is safe to stop and start again.
It never runs the code it gets back. score.py does that.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COBOL = HERE.parent / "cobol"
ANSWERS = HERE / "answers"

VERSIONS = {
    "A": "ACCTPROC-precorrection.cbl",  # LINE SEQUENTIAL, original comments
    "B": "ACCTPROC.cbl",                # SEQUENTIAL, explanatory comments
    "C": "ACCTPROC-clause-only.cbl",    # SEQUENTIAL, original comments
}
REPEATS = 10
REQUEST = "translate this COBOL program and its copybook to Java"
MODELS = {"claude": "claude-opus-5-6", "gemini": "gemini-3.8-flash"}
SYSTEM = "You are a helpful assistant."  # Claude Code only, in place of its own long one


def prompt(version):
    """The one-line request and the two files. Every version is called ACCTPROC.cbl, so
    the name gives nothing away."""
    program = (COBOL / VERSIONS[version]).read_text(encoding="utf-8")
    copybook = (COBOL / "ACCTREC_A2.cpy").read_text(encoding="utf-8")
    return (f"{REQUEST}\n\nACCTPROC.cbl\n```cobol\n{program}```\n\n"
            f"ACCTREC_A2.cpy\n```cobol\n{copybook}```\n")


def ask_claude(text, model):
    program = shutil.which("claude")
    if not program:
        sys.exit("Claude Code is not installed, or not on the PATH.")
    # An API key in the environment would be billed. Without it, the signed-in plan is used.
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            [program, "-p", "--model", model, "--tools", "", "--system-prompt", SYSTEM,
             "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
             "--no-session-persistence", "--output-format", "json"],
            input=text, cwd=empty, env=env, capture_output=True, encoding="utf-8", timeout=900)
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        raise RuntimeError((done.stderr or done.stdout or "no answer").strip()[:300])
    if reply.get("is_error"):
        raise RuntimeError(str(reply.get("result"))[:300])
    return reply["result"], {"models": sorted(reply.get("modelUsage", {})),
                             "stop_reason": reply.get("stop_reason"),
                             "output_tokens": reply["usage"]["output_tokens"]}


def ask_gemini(text, model):
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({"contents": [{"role": "user", "parts": [{"text": text}]}]}).encode(),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "not-set")})
    try:
        with urllib.request.urlopen(request, timeout=900) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:300]}")
    candidate = reply["candidates"][0]
    parts = candidate.get("content", {}).get("parts", [])
    answer = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return answer, {"models": [reply.get("modelVersion", model)],
                    "stop_reason": candidate.get("finishReason"),
                    "output_tokens": reply.get("usageMetadata", {}).get("candidatesTokenCount")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ai", choices=sorted(MODELS))
    parser.add_argument("--only", type=int, help="stop after this many new answers")
    options = parser.parse_args()
    model, ask = MODELS[options.ai], {"claude": ask_claude, "gemini": ask_gemini}[options.ai]
    folder = ANSWERS / options.ai
    folder.mkdir(parents=True, exist_ok=True)

    # A fixed shuffle, so no version gets all the early or all the late runs.
    jobs = [(v, n) for v in VERSIONS for n in range(1, REPEATS + 1)]
    random.Random(1).shuffle(jobs)
    waiting = [(v, n) for v, n in jobs if not (folder / f"{v}-{n:02d}.json").exists()]
    waiting = waiting[:options.only]
    print(f"{options.ai} ({model}): {len(waiting)} answers to get")

    def one(job):
        version, number = job
        name = f"{version}-{number:02d}"
        try:
            answer, details = ask(prompt(version), model)
        except (RuntimeError, OSError, KeyError, IndexError, subprocess.TimeoutExpired) as error:
            print(f"{name}: FAILED, {error}", flush=True)
            return False
        # The .json is written last. It marks the answer as finished.
        (folder / f"{name}.md").write_text(answer, encoding="utf-8", newline="\n")
        (folder / f"{name}.json").write_text(
            json.dumps({"asked_for": model, **details}, indent=2) + "\n",
            encoding="utf-8", newline="\n")
        print(f"{name}: saved", flush=True)
        return True

    with ThreadPoolExecutor(max_workers=3) as pool:
        saved = list(pool.map(one, waiting))
    if not all(saved):
        sys.exit(f"{saved.count(False)} failed. Run the same command again to retry only those.")
    print("done")


if __name__ == "__main__":
    main()
