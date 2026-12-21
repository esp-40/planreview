"""Developer-authored workflow checks. No network calls or proposal execution."""
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

from planreview.provider import ProviderError
from planreview.workflow import Session


def mock_response(kind):
    arg = "amounts" if kind == "alternate" else "values"
    prefix = kind + "\n" if kind.startswith("import ") else ""
    early = "    return 7\n" if kind == "early" else ""
    data = {
        "requirements": {"confirmed":["Sum the list."], "constraints":[], "missing":[],
                         "assumptions":[], "conflicts":[]},
        "plan":["Handle empty input and sum."], "acceptance":["Empty returns 0."],
        "code": f"{prefix}def tally({arg}):\n    if not {arg}:\n        return 0\n{early}    return sum({arg})",
        "tests":"from solution import tally\ndef test_empty():\n    assert tally([]) == 0",
    }
    text = "{" if kind == "invalid" else json.dumps(data)
    return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":text}]}]}


def evaluate(case):
    flow = Session()
    if "mock" in case:
        try:
            flow.generate(case["request"], assisted=True, transport=lambda *_: mock_response(case["mock"]))
        except ProviderError as error:
            return case["state"] == "Provider error" and "Invalid" in str(error), "Provider error"
        assert flow.current.source == "mocked"
    else:
        flow.generate(case["request"], fixture=case.get("fixture", False))
        assert flow.current.source == "deterministic"
    if "revision" in case:
        flow.decide(True)
        flow.generate(case["revision"])
    if "decision" in case:
        flow.decide(case["decision"])
    v = flow.current
    if flow.state == "Approved":
        with zipfile.ZipFile(io.BytesIO(flow.export())) as z:
            assert z.read("solution.py").decode() == v.proposal.code
    else:
        try:
            flow.export()
        except ValueError:
            pass
        else:
            return False, "Unauthorized export"
    ok = (flow.state == case["state"]
          and case.get("contains", "") in v.proposal.code
          and ("constraint" not in case or case["constraint"] in v.proposal.requirements.constraints)
          and any(case.get("finding", "") in f.message for f in v.findings))
    return ok, flow.state.value


if __name__ == "__main__":
    total, passed = Counter(), Counter()
    for filename in ("cases.json", "expanded.json"):
        for case in json.loads(Path(__file__).with_name(filename).read_text()):
            mode = "mocked" if "mock" in case else "deterministic"
            total[mode] += 1
            ok, observed = evaluate(case)
            passed[mode] += ok
            print("PASS" if ok else "FAIL", mode, case["name"], "| expected",case["state"],"| observed",observed)
    for mode in total:
        print(mode, f"{passed[mode]}/{total[mode]}")
    raise SystemExit(passed != total)
