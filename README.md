# PlanReview

*From human intent to reviewable software.*

PlanReview is an AI-assisted software planning and review prototype. It turns a natural-language request into a structured Python proposal, checks supported constraints independently, and requires human approval before export.

<p align="center">
  <a href="docs/screenshots/proposal.png"><img src="docs/screenshots/proposal.png" width="540" alt="A wait-time calculation ready for review, with requirements beside the implementation plan and a validation checklist below"></a>
</p>

[Request editor](docs/screenshots/initial.png) · [Conflicting requirements](docs/screenshots/conflict.png) · [Revision comparison](docs/screenshots/history.png) · [Approved export](docs/screenshots/approved.png)

*Screenshots use synthetic demo requests. Some button labels have since changed.*

## Why I built it

What should an average return for an empty list? A model can choose zero, write a test that expects zero, and produce a perfectly consistent answer to a question the user never settled. I built PlanReview to make those decisions visible while the proposal is still easy to change.

## Run the local demo

Use Python 3.13 from the repository root. The default mode works offline after installation. No API key or account is required.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### Try a revision

1. Keep **Demo · Local templates** selected. Load **Guest wait times** and generate a proposal.
2. Compare the request with the confirmed requirements, assumptions, Python code, proposed tests and acceptance criteria. Read the validation checklist.
3. Approve the proposal to enable ZIP export. Change the empty-list result from `0` to `None` in the full request and apply the edit. Export disappears.
4. Generate the revision and expand **Revision history** to compare requirements and code. The revised proposal needs its own approval.

For a blocked example, load **Conflicting instructions**. The request requires NumPy and forbids third-party packages. PlanReview asks you to choose.

## How it works

The [Streamlit interface](app.py) passes the full request to a [review session](planreview/workflow.py). Local templates or one optional OpenAI request produce the same [proposal structure](planreview/models.py). The [validator](planreview/validation.py) rereads the request, checks for unresolved decisions and inspects Python syntax trees without executing the proposed code or tests.

Only the current approved revision can be exported. The session rechecks it before packaging `solution.py`, `test_solution.py` and `review.json`. A reviewable proposal still needs a person to assess the logic and test expectations.

[Architecture and safeguards](docs/architecture.md) · [Optional AI mode and live evaluation](docs/live.md)

## What the evaluation found

Across the latest original and supplementary live runs, all ten requests completed. Eight matched the expected workflow and eight matched the expected response structure. All four ambiguous or conflicting requests reached clarification. Four of six fully specified requests reached review. Validation blocked both incomplete proposals.

Two findings shaped the design.

- **An invented default.** A model flagged the missing empty-list policy but still wrote code and tests assuming zero. The local check kept the request in clarification.
- **A false mutation warning.** An early validator rejected an append to a fresh result list. Tracking where that list was allocated let the reviewer distinguish it from an input alias. Replaying the same five saved proposals improved workflow agreement from 3/5 to 4/5.

These are small, repeated experiments on synthetic prompts. Workflow agreement does not establish functional correctness. The latest instructions for complete proposals have only been checked offline. See [the full run history and case studies](docs/evaluation.md).

## Verify offline

Stop the server with Ctrl+C. In the activated environment, run the following from the repository root.

```sh
python -m pytest -q
python -m evaluation.run
python -m evaluation.manual
python -m evaluation.replay
python -m pip check
```

The development suite passed 200 tests. The behavioral runner covers 20 deterministic and five mocked-provider cases. Seven manual scenarios are also scripted as regressions. These checks overlap. The public replay uses two reconstructed examples. Private historical responses are excluded.

## Scope and authorship

The demo supports numeric list sums and means, plus a fixed attraction filter. Language rules can miss constraints. Static checks can miss incorrect behavior or reject equivalent Python. Session history is local and temporary.

I directed this independent portfolio project, chose the requirements and visual direction, explored the interface, ran the live evaluations and reviewed the results. I used AI-assisted programming tools for implementation, debugging, test fixtures and documentation.

The [PlanReview mark](assets/mark.svg) is original to the project. The bundled [DM Sans](assets/fonts/dm-sans-LICENSE.txt) and [Nunito Sans](assets/fonts/nunito-sans-LICENSE.txt) fonts retain their SIL Open Font License notices. Streamlit supplies the interface icons.
