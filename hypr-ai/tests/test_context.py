"""Checks real prompt sizes against NUM_CTX using the local Ollama.
Skips when Ollama or the model isn't available. HYPR_TEST_MODEL picks another
model with the same tokenizer (e.g. qwen2.5:3b) if LLM_MODEL isn't pulled."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import requests
from config import (
    OLLAMA_URL, LLM_MODEL, NUM_CTX, NUM_PREDICT_AGENT, NUM_PREDICT_ANSWER,
    HYPRLAND_AGENT_PROMPT, HYPRLAND_ANSWER_PROMPT, CODING_AGENT_PROMPT, _PERSONALITY,
)
from schemas import HYPRLAND_TOOLS, CODING_TOOLS

MODEL = os.environ.get("HYPR_TEST_MODEL", LLM_MODEL)
HOME = os.path.expanduser("~")
# a read_file result at its 8000 char cap
READ_FILE = [{"role": "tool", "content": "windowrule = float on, match:class ^(pavucontrol)$\n" * 155}]


def prompt_tokens(system, user, tools=None, extra=()):
    payload = {
        "model": MODEL, "stream": False,
        "messages": [{"role": "system", "content": system}, *extra, {"role": "user", "content": user}],
        "options": {"num_ctx": 32768, "num_predict": 1},
    }
    if tools:
        payload["tools"] = tools
    r = requests.post(OLLAMA_URL, json=payload, timeout=300)
    r.raise_for_status()
    return r.json()["prompt_eval_count"]


def rag(query):
    from vectorstore import HyprVectorStore
    store = HyprVectorStore()
    chunks = store.search(query, k=3)
    refs = "".join(f"\n--- Reference {i+1} ---\n{c['content']}\n" for i, c in enumerate(chunks))
    return f"[SYSTEM: Here is relevant Hyprland context.]\n{refs}\n\n[USER QUERY]: {query}"


def available():
    try:
        r = requests.post(OLLAMA_URL, json={"model": MODEL, "messages": [], "stream": False}, timeout=10)
        return r.status_code == 200
    except requests.RequestException:
        return False


def test_hypr_agent_turn_fits():
    prompt = HYPRLAND_AGENT_PROMPT.format(personality=_PERSONALITY, home_dir=HOME)
    used = prompt_tokens(prompt, rag("make firefox float"), HYPRLAND_TOOLS, READ_FILE)
    print(f"  hypr agent + RAG + read_file: {used} tokens + {NUM_PREDICT_AGENT} reply")
    assert used + NUM_PREDICT_AGENT <= NUM_CTX


def test_coding_agent_turn_fits():
    prompt = CODING_AGENT_PROMPT.format(personality=_PERSONALITY, home_dir=HOME, cwd=HOME)
    used = prompt_tokens(prompt, "write a python script that prints primes", CODING_TOOLS, READ_FILE)
    print(f"  coding agent + read_file: {used} tokens + {NUM_PREDICT_AGENT} reply")
    assert used + NUM_PREDICT_AGENT <= NUM_CTX


def test_hypr_answer_fits():
    prompt = HYPRLAND_ANSWER_PROMPT.format(personality=_PERSONALITY, home_dir=HOME)
    used = prompt_tokens(prompt, rag("how do window rules work"))
    print(f"  hypr answer + RAG: {used} tokens + {NUM_PREDICT_ANSWER} reply")
    assert used + NUM_PREDICT_ANSWER <= NUM_CTX


if __name__ == "__main__":
    if not available():
        print(f"skipped: Ollama not running or model '{MODEL}' not pulled")
        sys.exit(0)
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
