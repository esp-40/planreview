"""Offline only. Replace configuration and transport before any call."""
import json

import pytest

from evaluation import live
from planreview import provider
from planreview.demo import generate


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(provider.os, "getenv", lambda name, default="": {
        "OPENAI_MODEL":"gpt-5.4-mini", "OPENAI_API_KEY":"synthetic-placeholder"
    }.get(name,default))
    monkeypatch.setattr(provider,"send",lambda *_: pytest.fail("No provider access"))


def test_opt_in():
    with pytest.raises(SystemExit) as exit_info:
        live.main([])
    assert exit_info.value.code == 2


def test_five_envelopes(monkeypatch,capsys):
    calls = []

    def simulated(body,key):
        calls.append(body)
        text = generate(body["input"]).model_dump_json()
        return {"status":"completed","model":"gpt-5.4-mini-2026-03-17","usage":{"total_tokens":15,"other":key},
                "output":[{"type":"message","content":[{"type":"output_text","text":text}]}]}

    monkeypatch.setattr(provider,"send",simulated)
    assert live.main(["--live"]) == 0
    output = capsys.readouterr().out
    assert "synthetic-placeholder" not in output and "def " not in output
    rows = [json.loads(line) for line in output.splitlines()]
    assert len(calls) == len(rows) == 5
    assert all(r["model"] == "gpt-5.4-mini-2026-03-17" and r["elapsed_ms"] >= 0
               and r["usage"] == {"total_tokens":15} for r in rows)


def test_stop_on_timeout(monkeypatch,capsys):
    def timeout(*_):
        raise TimeoutError("synthetic-placeholder")
    monkeypatch.setattr(provider,"send",timeout)
    assert live.main(["--live"]) == 1
    output = capsys.readouterr().out
    assert "timed out" in json.loads(output)["error"]
    assert "synthetic-placeholder" not in output


def test_mock_provenance(monkeypatch,capsys):
    def mocked(self, request, **kwargs):
        kwargs["metrics"]["model"] = "mock"
        self.generate_original(request, assisted=True, transport=lambda *_: {
            "status":"completed","output":[{"type":"message","content":[
                {"type":"output_text","text":generate(request).model_dump_json()}]}]})
    monkeypatch.setattr(live.Session,"generate_original",live.Session.generate,raising=False)
    monkeypatch.setattr(live.Session,"generate",mocked)
    assert live.main(["--live"]) == 1
    assert "provenance" in capsys.readouterr().out


def envelope(text):
    return {"model":provider.TARGET_MODEL, "status":"completed",
            "output":[{"type":"message", "role":"assistant", "status":"completed",
                       "content":[{"type":"output_text", "text":text}]}]}


def test_schema_and_limits():
    assert len(live.CASES) == 5
    for _, request, _ in live.CASES:
        payload = provider.payload_for(request, provider.TARGET_MODEL)
        assert payload["max_output_tokens"] == 3000
        assert not payload["store"] and "tools" not in payload
        assert payload["service_tier"] == "default"
        assert len(json.dumps(payload).encode()) < 4000
        fmt = payload["text"]["format"]
        assert fmt["type"] == "json_schema" and fmt["strict"]
        schema = fmt["schema"]
        for obj in (schema, schema["$defs"]["Requirements"]):
            assert obj["additionalProperties"] is False
            assert set(obj["required"]) == set(obj["properties"])


def test_private_records_and_missed_clarification(monkeypatch, capsys, tmp_path):
    def simulated(body, key):
        p = generate(body["input"])
        if body["input"] == live.CASES[2][1]:
            p = generate("Sum a list. Return 0 if empty.")
        r = p.requirements.model_copy(update={"constraints": ()})
        return envelope(p.model_copy(update={"requirements":r}).model_dump_json())

    monkeypatch.setattr(provider, "send", simulated)
    path = tmp_path / "review.jsonl"
    assert live.main(["--live", "--evidence", str(path)]) == 1
    summaries = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(summaries) == len(records) == 5
    assert summaries[2]["matched"] and not summaries[2]["response_shape_matched"]
    assert summaries[-1]["restored_constraints"] == ["Standard library only"]
    assert records[0]["review"]["proposal"]["tests"]
    assert records[0]["review"]["findings"]
    assert path.stat().st_mode & 0o777 == 0o600
    assert all("Approved" not in r["review"]["history"] for r in records)
    assert "synthetic-placeholder" not in path.read_text()
    monkeypatch.setattr(provider, "send", lambda *_: pytest.fail("File exists"))
    with pytest.raises(SystemExit):
        live.main(["--live", "--evidence", str(path)])


def test_wrong_model_or_partial_flag_fails_closed(monkeypatch):
    with pytest.raises(SystemExit):
        live.main(["--li"])
    monkeypatch.setattr(provider.os, "getenv", lambda *_: "unexpected-model")
    with pytest.raises(SystemExit):
        live.main(["--live"])


@pytest.mark.parametrize("mode,expected", [
    ("limit","token limit"), ("refusal","refused"), ("wrong","Unexpected response model"),
    ("mixed","refused"), ("partial","Invalid provider"), ("secret","discarded"),
    ("no_model","model identifier"), ("malformed","Invalid provider"),
])
def test_error_stops_and_does_not_leak(monkeypatch, capsys, tmp_path, mode, expected):
    calls = []

    def simulate(body, key):
        calls.append(body)
        data = envelope(generate(body["input"]).model_dump_json())
        message = data["output"][0]
        if mode == "limit":
            data.update(status="incomplete", incomplete_details={"reason":"max_output_tokens"})
        if mode in ("mixed", "refusal"):
            if mode == "refusal":
                message["content"].clear()
            message["content"].append({"type":"refusal", "refusal":key})
        if mode == "partial":
            message["status"] = "incomplete"
        if mode == "wrong":
            data["model"] = "another-model"
        if mode == "no_model":
            del data["model"]
        if mode == "secret":
            text = message["content"][0]["text"]
            message["content"][0]["text"] = text.replace("Calculate", key.replace("-", r"\u002d"))
        if mode == "malformed":
            message["content"][0]["text"] = key
        return data

    monkeypatch.setattr(provider, "send", simulate)
    dest = tmp_path / "case.jsonl"
    assert live.main(["--live", "--evidence", str(dest)]) == 1
    output = capsys.readouterr().out
    assert len(calls) == 1 and expected in json.loads(output)["error"]
    assert "synthetic-placeholder" not in output + dest.read_text()
    assert json.loads(dest.read_text())["review"] is None


def test_semantic_error_visible_even_if_state_matches(monkeypatch, tmp_path):
    # Intentional false positive. No text from this proposed test is run.
    def simulate(body, key):
        p = generate(body["input"])
        if body["input"] == live.CASES[0][1]:
            p = p.model_copy(update={"tests":p.tests.replace("== 12", "== 999")})
        return envelope(p.model_dump_json())

    monkeypatch.setattr(provider, "send", simulate)
    path = tmp_path / "review.jsonl"
    assert live.main(["--live", "--evidence", str(path)]) == 0
    record = json.loads(path.read_text().splitlines()[0])
    assert record["summary"]["matched"] and record["summary"]["response_shape_matched"]
    assert "== 999" in record["review"]["proposal"]["tests"]
    assert record["review"]["history"][-1] == "Awaiting human review"
