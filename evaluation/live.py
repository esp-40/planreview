"""Manual OpenAI probe. Only synthetic transports are used by offline tests."""
import argparse
import json
import os
import time
from contextlib import nullcontext

from evaluation.supplementary import CASES as SUPPLEMENTARY
from planreview.models import State
from planreview.provider import OUTPUT_LIMIT, TARGET_MODEL, ProviderError
from planreview.workflow import Session

CASES = (
    ("calculation", "Average a list of daily counts. Return None if empty.", State.REVIEW),
    ("filter", "Filter a list of open attractions by guest height and wait at most 25 minutes. "
     "Sort by shortest wait. Do not modify the input. Fields are name, is_open, min_height and wait_minutes.",
     State.REVIEW),
    ("missing", "Sum a list of points.", State.CLARIFY),
    ("conflict", "Sum a list. Return 0 if empty. Use pandas. Standard library only.", State.CLARIFY),
    ("dependency", "Compute the mean of a list. Return 0 if empty. No third-party packages.", State.REVIEW),
)


def _run(evidence, suite):
    cases = CASES if suite == 'original' else SUPPLEMENTARY
    failed = False
    for name, request, expected in cases[:5]:
        session = Session()
        metrics = {}
        report = {"suite": suite, "case": name, "expected": expected, "requested_model": TARGET_MODEL,
                  "max_output_tokens": OUTPUT_LIMIT, "model": None, "usage": {}}
        review = None
        start = time.perf_counter()
        try:
            session.generate(request, assisted=True, metrics=metrics)
        except ProviderError as error:
            report["error"] = str(error)
        else:
            v = session.current
            if v.source != "provider" or not metrics.get("model") or metrics["model"] != v.model:
                report["error"] = "Unverified response provenance."
            else:
                p = v.proposal
                r = p.requirements
                # Local intake can block a request even if the model missed the issue.
                if expected == State.CLARIFY:
                    issues = r.conflicts if name == "conflict" else r.missing
                    aligned = any(x.strip() for x in issues) and not (
                        p.code.strip() or p.tests.strip() or p.plan or p.acceptance)
                else:
                    aligned = bool(p.code.strip() and p.tests.strip() and p.plan and p.acceptance
                                   and r.confirmed and not r.missing and not r.conflicts)
                report.update(source=v.source, state=v.state, matched=v.state == expected,
                              response_shape_matched=aligned,
                              blocks=sum(f.level == "block" for f in v.findings))
                review = v.model_dump(mode="json")
        report.update(metrics, elapsed_ms=round((time.perf_counter()-start)*1000))
        print(json.dumps(report), flush=True)
        if evidence is not None:
            record = {"summary": report, "request": request, "review": review}
            print(json.dumps(record), file=evidence, flush=True)
        if "error" in report:
            return 1
        failed |= not report["matched"] or not report["response_shape_matched"]
    return int(failed)


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Five synthetic GPT-5.4 mini prompts. Charges may apply.")
    parser.add_argument("--live", action="store_true", required=True, help="authorize up to five API requests")
    parser.add_argument("--suite", choices=("original", "supplementary"), default="original",
                        help="send one set of five prompts only (default: original)")
    parser.add_argument("--evidence", metavar="NEW.jsonl", help="save private, unapproved review text for inspection")
    args = parser.parse_args(argv)
    if os.getenv("OPENAI_MODEL", "").strip() != TARGET_MODEL:
        parser.error(f"Set OPENAI_MODEL to {TARGET_MODEL} for this evaluation.")
    try:
        output = nullcontext(None)
        if args.evidence:
            if not args.evidence.endswith(".jsonl"):
                parser.error("Use a new .jsonl file for evidence.")
            output = open(args.evidence, "x", encoding="utf-8",
                          opener=lambda path, flags: os.open(path, flags, 0o600))
        with output as evidence:
            return _run(evidence, args.suite)
    except OSError:
        parser.error("Cannot create or write evaluation records. Use a new path in a writable directory.")


if __name__ == "__main__":
    raise SystemExit(main())
