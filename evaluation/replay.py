"""Replay two reconstructed examples offline. No historical responses are included."""
import json
from pathlib import Path

from planreview.models import Proposal
from planreview.workflow import Session


def replay():
    path = Path(__file__).with_name("reconstructed.json")
    cases = json.loads(path.read_text(encoding="utf-8"))
    if len(cases) != 2:
        raise ValueError("Expected both reconstructed examples.")
    print("Synthetic reconstructions only. No live requests or historical scores.")
    for case in cases:
        text = json.dumps(case["proposal"])
        expected = Proposal.model_validate_json(text, strict=True)

        def mock_response(*_):
            part = {"type": "output_text", "text": text}
            return {"status": "completed", "output": [{"type": "message", "content": [part]}]}

        session = Session()
        session.generate(case["request"], assisted=True, transport=mock_response)
        revision = session.current
        if revision.source != "mocked" or revision.proposal != expected:
            raise ValueError("Unexpected provenance or changed proposal.")
        blocks = [f.message for f in revision.findings if f.level == "block"]
        reason = case["expected_block"]
        matched = any(reason in b for b in blocks) if reason else not blocks
        if revision.state != case["expected"] or not matched:
            raise ValueError(f"Unexpected review for {case['name']}")
        print(f"{case['name']} → {revision.state}")
        for message in blocks:
            print(f"  • {message}")


if __name__ == "__main__":
    replay()
