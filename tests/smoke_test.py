#!/usr/bin/env python3
"""Offline smoke test for PersonaClone; uses synthetic data only."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
sys.path.insert(0, str(APP))

def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main():
    reply_engine = load("reply_engine", "app/reply_engine.py")
    draft_panel = importlib.util.spec_from_file_location("draft_panel", ROOT / "app/draft_panel.py")
    dp = importlib.util.module_from_spec(draft_panel)
    draft_panel.loader.exec_module(dp)
    msgs, style, friend, mem = reply_engine.load_all()
    assert msgs, "synthetic corpus missing"
    assert style and friend and mem, "profile placeholders missing"
    reply_engine.load_context()
    system = reply_engine.build_system(style, friend, mem, reply_engine.load_latest_state())
    assert "示例角色" in system and len(system) > 100
    picked, recalled = reply_engine.retrieve_context(
        [{"from": "friend", "text": "周末有空聊聊吗"}], msgs)
    assert isinstance(picked, list) and isinstance(recalled, list)
    assert "文字分身（草稿模式）" in dp.PAGE
    for f in ("requirements.txt", ".env.example", "docs/ARCHITECTURE.md", "docs/TESTING.md", "docs/FAQ.md"):
        assert (ROOT / f).exists(), f"missing {f}"
    print("persona-clone smoke test: OK")

if __name__ == "__main__":
    main()
