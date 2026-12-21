"""Verify case definitions and CLI routing without generating any new answers."""
import hashlib
import json

import pytest

from evaluation import live
from planreview import provider


def test_original_cases_unchanged():
    frozen = "fbea7fc27c2c19d5133f51b0618cc61bc4efc228b496f96834add2e938377eef"
    assert hashlib.sha256(json.dumps(live.CASES).encode()).hexdigest() == frozen


def test_disjoint_prompts_with_same_scoring_contract():
    assert len(live.CASES) == len(live.SUPPLEMENTARY) == 5
    assert [(key, state) for key, _, state in live.CASES] == [
        (key, state) for key, _, state in live.SUPPLEMENTARY]
    assert len({text for _, text, _ in live.CASES + live.SUPPLEMENTARY}) == 10


@pytest.mark.parametrize("flag,suite", [([], "original"), (["--suite","supplementary"], "supplementary")])
def test_cli_selects_one_suite(monkeypatch, flag, suite):
    monkeypatch.setattr(live.os, "getenv", lambda *_: provider.TARGET_MODEL)
    monkeypatch.setattr(provider, "send", lambda *_: pytest.fail("No network"))
    selected = []
    monkeypatch.setattr(live, "_run", lambda _, name: selected.append(name))
    live.main(["--live", *flag])
    assert selected == [suite]
