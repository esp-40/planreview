# From request to approved export

[PlanReview](../README.md) uses one generation step. A local session owns revision history, validation, approval and export. The same session logic handles template proposals and AI responses.

```mermaid
flowchart TD
    UI["Streamlit · complete request"] --> Mode{"Generation mode"}
    Mode -->|Demo| Demo["Local templates"]
    Mode -->|AI assisted| API["One structured provider request"]
    API -->|Error or invalid response| Stop["Show error · no fallback"]
    Demo --> P["Proposal"]
    API -->|Parsed| P
    UI --> Intake["Inspect original request locally"]
    Intake --> Merge["Restore recognized constraints"]
    P --> Merge
    Merge --> Pending{"Missing information or conflict?"}
    Pending -->|Yes| Clarify["Request clarification · block approval"]
    Pending -->|No| Review["Required fields and static Python checks"]
    Review -->|Blocking finding| Failed["Validation failed"]
    Review -->|No blocks| Human["Await human review"]
    Human -->|Reject| Rejected["Rejected"]
    Failed -->|Reject| Rejected
    Human -->|Approve| Gate{"Current request and repeat checks pass?"}
    Gate -->|Yes| Snapshot["Save approved revision in session"]
    Snapshot --> Export{"Unchanged snapshot and repeat checks pass?"}
    Export -->|Yes| ZIP["Download approved ZIP"]
    Gate -->|No| Hold["Block the action"]
    Export -->|No| Hold
```

The two paths from the interface show information flow. The application processes a request synchronously. Applying an edit or generating again clears the previous approval, including when a provider request fails.

## Follow the request

| Component | Responsibility |
|---|---|
| [Interface](../app.py) and [presentation](../planreview/presentation.py) | Collect a full request, show provenance and findings, and compare revisions. |
| [Demo](../planreview/demo.py) and [record filters](../planreview/records.py) | Build proposals from templates for supported calculations and attraction records. |
| [Provider](../planreview/provider.py) and [models](../planreview/models.py) | Parse a structured response into frozen Pydantic records. The model supplies requirements and artifacts. The application assigns provenance, findings and decisions. |
| [Intent](../planreview/intent.py) and [session](../planreview/workflow.py) | Extract recognized restrictions from the original wording and merge them with model-declared constraints. Exact duplicates collapse. Different wording may remain. |
| [Validation](../planreview/validation.py) and [mutation checks](../planreview/mutation.py) | Identify clarification needs and check text, syntax trees and selected constraints. |

For example, if a user specifies “standard library only” and the response omits it, local intake can restore the restriction. An explicit third-party import in the proposed implementation or tests can then block approval. The check is independent of the model's claims. Some intake and validation rules share a vocabulary, so a missed paraphrase can affect both.

## How a proposal can stop

- **Clarification.** A supported sum or mean needs an input collection and an empty-input policy. Zero, `None` and raising `ValueError` are different decisions. Requesting a package alongside a standard-library restriction can also require clarification. A declared missing item or conflict blocks approval even if an implementation accompanies it. Premature artifacts remain visible for inspection.
- **Validation failed.** With no unresolved requirement, confirmed requirements, plan steps and acceptance criteria must contain nonblank text. Code and tests must be present. The reviewer parses each with Python's `ast` module, checks function definitions and selected imports and calls, and looks for a direct call to the target in a test function containing an assertion.
- **Awaiting human review.** Passing checks leaves a person responsible for comparing assumptions, behavior, test expectations, side effects and security with the request. Warnings and unverified properties are distinct from blocking findings.

### What the syntax tree can reveal

For arithmetic, the reviewer looks for an explicit empty guard and a narrow return pattern. For attractions it checks parameters, open status, minimum height, the wait comparison and ascending sorting. “Below 45 minutes” excludes 45. “At most 45 minutes” includes it. The demo uses records with `name`, `is_open`, `min_height` and `wait_minutes`. Missing keys are skipped by the template.

When preservation is requested, the mutation check counts bindings, including parameters, loops and reassignments. It recognizes a list literal or list comprehension assigned unconditionally to one local name in the function body. Later direct calls to `append`, `extend`, `sort` and `reverse` on that list can pass. The exception does not transfer to its elements. Assigning the input to the same name or writing through a record can trigger a block.

The analysis is conservative about aliases and unfamiliar control flow. An equivalent guard can be rejected. Dead code, indirect calls, shared nested objects and irrelevant matching expressions can conceal errors. A proposed test can contain both an assertion and a function call without checking the right result. See [the two case studies](evaluation.md).

## Revisions and the approval boundary

Each generation records the request, source, model or template, structured proposal, findings and state transitions. The editor takes a complete replacement request. The history view compares requirements and Python code. A revision without code points back to the prior available proposal.

Approval requires an eligible current revision and a clean repeat check. Export also requires the approved snapshot to match the current revision and request. The ZIP contains only that revision's code, proposed tests and review JSON. Preview text is visible before approval. The app cannot revoke a file already downloaded.

History lives in a single Streamlit session. Resetting or losing the session can discard it. There is no persistent audit log, authentication service or execution sandbox. PlanReview never imports or runs the proposed Python.

## Useful next experiments

Reserve unfamiliar paraphrases before tuning the parser. Measure false blocks separately from missed violations, and have reviewers assess boundary tests against explicit expected results. Test whether reviewers can spot a missing constraint on narrow screens and with assistive technology.
