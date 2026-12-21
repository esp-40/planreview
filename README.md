# PlanReview

*From human intent to reviewable software.*

PlanReview is an AI-assisted software planning and review prototype that translates natural-language requests into structured requirements, implementation plans, Python code, and proposed unit tests. It independently checks supported constraints and requires human approval before a proposal can be exported.

![A wait-time proposal showing the requirements, implementation plan, acceptance criteria, validation findings, and approval controls](docs/screenshots/proposal.png)

[Request editor](docs/screenshots/initial.png) · [Conflicting requirements](docs/screenshots/conflict.png) · [Revision comparison](docs/screenshots/history.png) · [Approved export](docs/screenshots/approved.png)

## Why I built it

During my undergraduate research in computational materials science, I worked on developing an AI-assisted system that could translate natural-language requests into structured simulation workflows. One of the aspects of that project that I found particularly interesting was figuring out how to make a complex computational process more accessible to users while ensuring that the resulting workflow accounted for the specific requirements and constraints of their request.

I wanted to explore how I could apply those same principles to software development. When someone describes what they would like a program to do, they may have a clear understanding of their desired outcome without necessarily knowing all of the technical decisions involved in getting there.

I built PlanReview to help users navigate that process. I wanted users to be able to see how their requests were interpreted, understand the assumptions being made, and receive meaningful guidance when something needed clarification or revision. It was equally important to me that users retain control over the final implementation and have the opportunity to evaluate whether the proposed solution actually accomplishes what they originally set out to do.

## Run the local demo

The default demonstration mode works offline after installation. No API key or account is required.

Using Python 3.13 and a shell such as zsh or Bash, run the following commands from the repository root.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### Try a revision

1. Keep **Demo · Local templates** selected. Load **Guest wait times** and generate a proposal.
2. Compare the original request with the interpreted requirements, assumptions, implementation plan, Python code, and proposed tests.
3. Review the validation checklist and approve the proposal to enable ZIP export.
4. Change the empty-list result from `0` to `None` in the full request and click outside the text box to apply the edit. The previous approval is invalidated.
5. Generate the revised proposal and expand the latest version under **Revision history** to compare the requirements and code. The new version requires its own approval.

To explore how PlanReview handles incompatible requirements, load **Conflicting instructions** and generate a proposal. The request requires NumPy while prohibiting third-party packages. PlanReview identifies the conflict and asks the user to resolve it before proceeding.

## How it works

PlanReview follows a five-stage workflow.

| Stage | Function |
| --- | --- |
| 01 — Request | The user describes the desired functionality and any relevant constraints. |
| 02 — Requirements | The application organizes explicit requirements, constraints, assumptions, and unresolved decisions. |
| 03 — Validation | Independent checks compare the proposal against the original request and inspect the generated Python structure. |
| 04 — Review | The user evaluates the implementation, proposed tests, acceptance criteria, and validation findings. |
| 05 — Export | An approved proposal is rechecked and packaged for download. |

The application supports two generation modes.

- **Local demonstration mode** uses deterministic templates to provide a reproducible experience without external services.
- **AI-assisted mode** uses an optional OpenAI API request to generate a structured proposal.

Both modes share the same proposal structure and independent validation workflow.

The validator inspects Python abstract syntax trees (ASTs) without executing generated code or tests. Only the current approved revision can be exported.

Each exported ZIP contains `solution.py`, `test_solution.py`, and `review.json`.

[Architecture and safeguards](docs/architecture.md) · [Optional AI mode and live evaluation](docs/live.md)

## Evaluation and findings

I evaluated PlanReview using synthetic software development requests covering numerical calculations, structured filtering, missing requirements, conflicting instructions, and dependency restrictions.

The latest original and supplementary live evaluations produced the following combined results.

| Evaluation metric | Result |
| --- | ---: |
| Completed AI requests | 10/10 |
| Expected workflow outcomes | 8/10 |
| Expected response structures | 8/10 |
| Ambiguous or conflicting requests routed to clarification | 4/4 |
| Fully specified requests reaching human review | 4/6 |
| Observed incomplete proposals blocked | 2/2 |

Two findings were particularly influential in the development of the application.

### When generated tests reinforce an unsupported assumption

During one evaluation, the model correctly identified that a request to sum a list of values did not specify what should happen when the list was empty. Despite recognizing the missing information, it assumed the result should be zero and generated both an implementation and unit tests based on that assumption.

The implementation and proposed tests were internally consistent, but the user had never specified that behavior.

PlanReview independently identified the unresolved requirement and prevented the proposal from progressing to approval. This reinforced the importance of evaluating generated artifacts against the original request.

### When the validator itself was wrong

Another evaluation revealed a limitation in the original static validation logic. A generated function created a separate list of eligible attractions without writing to the input. However, the validator rejected the implementation because it detected an `append()` operation.

Investigating the failure revealed that the validator was identifying potentially mutating methods without considering which object was being modified.

I refined the validation approach to distinguish clearly independent local lists from input collections and potentially shared references. Replaying the same five captured proposals through the revised validator improved workflow agreement from 3/5 to 4/5 without generating new model responses.

### Interpreting the results

These evaluations cover a small set of synthetic requests. Workflow agreement does not establish functional correctness, and repeated model requests can produce different results. The latest improvements to provider instructions have been verified offline only.

[Full evaluation methodology, run history, and case studies](docs/evaluation.md)

## Verify offline

All 200 automated tests passed in both the development project and this repository. Additional evaluation coverage includes 20 deterministic behavioral cases, five mocked-provider cases, and seven scripted regression scenarios. These categories overlap.

Stop the demo with Ctrl+C. With the virtual environment activated, run the following from the repository root.

```sh
python -m pytest -q
python -m evaluation.run
python -m evaluation.manual
python -m evaluation.replay
python -m pip check
```

The public replay uses two reconstructed examples. Private historical provider responses are excluded.

## Scope and limitations

PlanReview currently supports sums and averages of numeric lists and a defined attraction-filtering workflow. I intentionally kept the scope of the prototype relatively small so that I could focus on requirement interpretation, independent validation, and the interaction between the user and the generated proposal.

The language-processing rules may overlook constraints, and static analysis can reject valid implementations or fail to identify incorrect behavior. Session history is local and temporary.

Generated code and proposed tests are never executed within the application. Human review remains an essential part of the process.

## Development and authorship

I developed PlanReview as an independent project inspired by my undergraduate research experience. I determined the project's objectives, functional requirements, evaluation priorities, and visual direction. Throughout development, I tested the application, identified limitations through exploratory testing, designed additional evaluation scenarios, and reviewed generated proposals to determine where improvements were needed.

I used OpenAI Codex to assist with software implementation, debugging, automated testing, and documentation. My work included directing those development iterations, evaluating the resulting behavior, and making decisions about how the application should respond to incomplete requirements, conflicting instructions, and unsuccessful validation.

The project uses independently developed software and synthetic examples. It contains no source code or private research materials from my undergraduate research laboratory.

## Credits

The [PlanReview mark](assets/mark.svg) is original to the project. The bundled [DM Sans](assets/fonts/dm-sans-LICENSE.txt) and [Nunito Sans](assets/fonts/nunito-sans-LICENSE.txt) fonts retain their SIL Open Font License notices. Streamlit supplies the interface icons.
