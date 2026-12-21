"""OpenAI Responses API. One structured extraction and proposal per request."""
import http.client
import json
import os
import re

from pydantic import ValidationError

from .models import Proposal

OUTPUT_LIMIT = 3000
TARGET_MODEL = "gpt-5.4-mini"
TOKEN_FIELDS = ("input_tokens", "output_tokens", "total_tokens")


class ProviderError(Exception):
    """Only fixed, safe messages may be displayed or written to an evaluation."""


def send(payload, key):
    conn = http.client.HTTPSConnection("api.openai.com", timeout=30)
    try:
        conn.request("POST", "/v1/responses", json.dumps(payload).encode(),
                     {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        response = conn.getresponse()
        if response.status != 200:
            hints = {400: "Check request parameters and schema.", 401: "Authentication failed.",
                     403: "Check project permissions.", 404: "Check model access.",
                     429: "Check quota or rate limits."}
            hint = hints.get(response.status, "Check provider availability.")
            raise ProviderError(f"Provider error (HTTP {response.status}). {hint}")
        return json.loads(response.read())
    finally:
        conn.close()


def payload_for(request, model):
    return {
        "model": model, "max_output_tokens": OUTPUT_LIMIT, "store": False, "input": request,
        "service_tier": "default",
        "instructions": (
            "Separate explicit requirements from assumptions. Preserve identifiers and constraints. "
            "Do not invent restrictions. Use 'Standard library only' or 'Preserve original data' "
            "only when instructed. Decide whether clarification is required BEFORE drafting artifacts. "
            "Block only on missing information that materially changes behavior or incompatible instructions. "
            "For numeric list sums and means require a numeric list input and explicit empty-input behavior. "
            "Never infer an empty result, even for sum. With both specified, proceed without asking for a "
            "function name, parameter name, return annotation or non-numeric input policy. Use a descriptive "
            "name and values by default, assume finite numeric elements, and document defaults in assumptions. "
            "Do not add coercion, filtering or invalid-input handling unless requested. "
            "For attraction filters require list, open status, guest height eligibility, one wait threshold "
            "with comparator and shortest-wait sorting. Preserve equality boundaries. "
            "Put unresolved decisions in requirements.missing and contradictions in requirements.conflicts. "
            "Assign no precedence to conflicting requests. Retain both and ask the user to choose. "
            "Never put a resolution of a blocker in assumptions or confirmed requirements. "
            "If missing or conflicts is nonempty, return code and tests as empty strings "
            "and plan and acceptance as empty arrays. Do not include provisional solutions. "
            "If both are empty, supply ALL four artifacts. Give a concrete implementation plan with "
            "nonblank steps, complete Python code for one pure function in solution.py, meaningful unit "
            "tests asserting expected results including boundaries, and explicit, checkable acceptance criteria. "
            "No blank fields, blank entries or placeholders in these artifacts. Use test_ functions with "
            "assert and from solution import. No markdown fences, tools, side effects or execution. "
            "For list averages and sums use values unless named. Under if not values: return 0, "
            "return None or raise a descriptive ValueError as requested. Then return sum(values) or "
            "return sum(values) / len(values). For eligible attractions use "
            "eligible_attractions(attractions, guest_height), row['is_open'], guest_height >= row['min_height'], "
            "row['wait_minutes'] with the requested comparison, skip incomplete records, use sorted with "
            "a wait_minutes key and preserve input. Test the exact boundary."
        ),
        "text": {"format": {"type": "json_schema", "name": "proposal", "strict": True,
                            "schema": Proposal.model_json_schema()}},
    }


def _proposal_text(data):
    if data["status"] == "incomplete":
        reason = (data.get("incomplete_details") or {}).get("reason")
        if reason == "max_output_tokens":
            raise ProviderError("Incomplete response. Output token limit reached.")
        if reason == "content_filter":
            raise ProviderError("Incomplete response. Content filtered.")
    if data["status"] != "completed" or data.get("error") or data.get("incomplete_details"):
        raise ProviderError("Model response incomplete or failed. No proposal accepted.")
    if not isinstance(data["output"], list):
        raise ValueError()
    parts = []
    for item in data["output"]:
        if item["type"] == "reasoning":
            continue
        if (item["type"] != "message" or item.get("role", "assistant") != "assistant"
                or item.get("status", "completed") != "completed" or not isinstance(item["content"], list)):
            raise ValueError()
        for part in item["content"]:
            if part["type"] == "refusal":
                raise ProviderError("Model refused the request. No proposal accepted.")
            if part["type"] != "output_text" or not isinstance(part["text"], str):
                raise ValueError()
            parts.append(part["text"])
    if len(parts) != 1:
        raise ProviderError("Expected exactly one structured proposal.")
    return parts[0]


def _sensitive(text, key):
    return key in text or re.search(r"sk-[A-Za-z0-9_-]{12,}|Bearer\s+\S+", text, re.I)


def propose(request, transport=None, *, metrics=None):
    mocked = transport is not None
    model = "mock" if mocked else os.getenv("OPENAI_MODEL", "").strip()
    key = "mock" if mocked else os.getenv("OPENAI_API_KEY", "").strip()
    if not key or not model:
        raise ProviderError("No live model configured. Set OPENAI_API_KEY and OPENAI_MODEL on the server.")
    if not mocked and (not key.isascii() or not key.isprintable() or _sensitive(model, key)
                       or model.startswith("sk-") or _sensitive(request, key)):
        raise ProviderError("Check configuration and remove credential-like text from the request.")
    payload = payload_for(request, model)
    try:
        data = (transport if mocked else send)(payload, key)
        if not isinstance(data, dict):
            raise ValueError()
        actual = "mock" if mocked else data.get("model")
        if actual is not None and (not isinstance(actual, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]+", actual)
                                   or actual.startswith("sk-") or (not mocked and _sensitive(actual, key))):
            raise ValueError()
        if model == TARGET_MODEL and actual and not re.fullmatch(r"gpt-5\.4-mini(?:-\d{4}-\d{2}-\d{2})?", actual):
            raise ProviderError("Unexpected response model. Check model configuration.")
        if metrics is not None:
            usage = data.get("usage")
            metrics.update(model=actual, usage={k: usage[k] for k in TOKEN_FIELDS
                           if isinstance(usage, dict) and type(usage.get(k)) is int and usage[k] >= 0})
        text = _proposal_text(data)
        if not actual:
            raise ProviderError("Provider did not return a model identifier.")
        proposal = Proposal.model_validate_json(text, strict=True)
        # Inspect decoded values too, including JSON unicode escapes.
        if not mocked and _sensitive(proposal.model_dump_json(), key):
            raise ProviderError("Credential-like content detected. Response discarded.")
        return proposal, actual
    except TimeoutError:
        raise ProviderError("Model request timed out. Retry later.") from None
    except (OSError, http.client.HTTPException):
        raise ProviderError("Cannot reach the provider. Check connectivity and retry.") from None
    except (ValidationError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
        raise ProviderError("Invalid provider response. Expected JSON matching the proposal schema.") from None
