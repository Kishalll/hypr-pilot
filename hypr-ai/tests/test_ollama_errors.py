import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import requests
import brain as brain_mod
from brain import HyprBrain
from config import LLM_MODEL

CODING_AGENT_QUERY = "write a python script that prints primes"  # agent mode, no RAG needed


def response(status, body):
    r = requests.Response()
    r.status_code, r._content, r.url = status, json.dumps(body).encode(), "http://localhost:11434/api/chat"
    return r


def run(query, fake_post):
    """Collect what generate_response yields with requests.post replaced. Returns (yields, post calls)."""
    calls = []

    def post(*a, **kw):
        calls.append(1)
        return fake_post(len(calls))

    b = HyprBrain.__new__(HyprBrain)  # skip __init__, no model or index needed
    b.history, b._override_mode, b._override_domain = [], None, None
    old = brain_mod.requests.post
    brain_mod.requests.post = post
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            out = [t.strip() for t in b.generate_response(query) if t.strip()]
    finally:
        brain_mod.requests.post = old
    return out, len(calls), b.history


def refused(n):
    raise requests.ConnectionError("Connection refused")


def test_ollama_down_agent_says_it_once():
    out, calls, history = run(CODING_AGENT_QUERY, refused)
    assert calls == 1 and len(out) == 1, out
    assert "ollama serve" in out[0], out
    assert history[-1]["content"] == out[0]


def test_ollama_down_answer_mode():
    out, calls, _ = run("explain recursion", refused)
    assert calls == 1 and len(out) == 1 and "ollama serve" in out[0], out


def test_missing_model_gives_pull_hint():
    out, _, _ = run(CODING_AGENT_QUERY, lambda n: response(404, {"error": f"model '{LLM_MODEL}' not found"}))
    assert len(out) == 1 and f"ollama pull {LLM_MODEL}" in out[0], out


def test_iteration_limit_is_reported():
    def endless_tools(n):
        call = {"function": {"name": "list_directory", "arguments": {"dir_path": f"/nonexistent/{n}"}}}
        return response(200, {"message": {"role": "assistant", "content": "", "tool_calls": [call]}})

    out, calls, _ = run(CODING_AGENT_QUERY, endless_tools)
    assert calls == 10, calls
    assert out and out[-1].startswith("Stopped after 10 steps"), out


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
