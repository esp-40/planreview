import json

import pytest

from planreview import provider
from planreview.demo import generate
from planreview.intent import LIB
from planreview.models import State
from planreview.workflow import Session

REQUEST = "Sum a list. Return 0 for empty input. Standard library only."
original_send = provider.send


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(provider, "send", lambda *_: pytest.fail("Unexpected network attempt"))
    monkeypatch.setattr(provider.os, "getenv", lambda *_: "")


def response(text):
    return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":text}]}]}


@pytest.mark.parametrize("payload", [{},None,{"status":"incomplete"},response("no json"),response("{}"),response(123),
                                     {"status":"completed","output":[]}])
def test_malformed(payload):
    with pytest.raises(provider.ProviderError):
        provider.propose(REQUEST, lambda *_: payload)


def test_credentials():
    with pytest.raises(provider.ProviderError, match="No live model"):
        provider.propose(REQUEST)


@pytest.mark.parametrize("error", [TimeoutError(), ConnectionError(), provider.ProviderError("HTTP 404")])
def test_unavailable(error):
    def fail(*_):
        raise error
    with pytest.raises(provider.ProviderError):
        provider.propose(REQUEST, fail)


@pytest.mark.parametrize("violate", [True,False])
def test_omitted_constraint(violate):
    data = generate(REQUEST).model_dump(mode="json")
    data["requirements"]["constraints"] = []
    if violate:
        data["code"] = "import pandas\n" + data["code"]

    def mock(body, key):
        assert body["text"]["format"]["strict"] and key == "mock"
        return response(json.dumps(data))

    s = Session()
    s.generate(REQUEST, assisted=True, transport=mock)
    assert s.current.source == "mocked"
    assert LIB in s.current.proposal.requirements.constraints
    assert s.state == (State.FAILED if violate else State.REVIEW)


@pytest.mark.parametrize("change", ["redefine", "unrelated_tests", "module_call"])
def test_weak_proposals_are_blocked(change):
    data = generate(REQUEST).model_dump(mode="json")
    if change == "redefine":
        data["code"] += "\ndef sum_values(values): return 9"
    if change == "unrelated_tests":
        data["tests"] = "def test_unrelated(): assert True"
    if change == "module_call":
        data["code"] += "\nprint('side effect')"
    s = Session()
    s.generate(REQUEST, assisted=True, transport=lambda *_: response(json.dumps(data)))
    assert s.state == State.FAILED
    with pytest.raises(ValueError):
        s.decide(True)
    with pytest.raises(ValueError):
        s.export()


def test_auth_failure_no_retry(monkeypatch):
    calls = []

    class FakeConnection:
        status = 401

        def request(self, method, path, body, headers):
            assert (method, path) == ("POST", "/v1/responses")
            assert "Authorization" in headers and "synthetic-placeholder" not in body.decode()
            calls.append(path)

        def getresponse(self):
            return self

        def close(self):
            pass

    monkeypatch.setattr(provider.http.client, "HTTPSConnection", lambda *_a, **_k: FakeConnection())
    with pytest.raises(provider.ProviderError, match="401"):
        original_send({}, "synthetic-placeholder")
    assert calls == ["/v1/responses"]
