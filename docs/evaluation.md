# Evaluation and engineering findings

[PlanReview](../README.md) asks two separate questions. Did the application route the request correctly? Did the response contain the right kinds of artifacts? Neither measure answers whether the proposed program would work.

## Reproducible offline checks

Use the [local setup](../README.md) and run these commands from the repository root. No credentials or saved provider outputs are required.

| Command | Observed result | What it exercises |
|---|---|---|
| `python -m pytest -q` | 200 passed | Request parsing, static analysis, provider handling, approval, export and Streamlit interactions |
| `python -m evaluation.run` | 20/20 deterministic and 5/5 mocked | Workflow states, selected artifact text, restrictions, findings and export access |
| `python -m evaluation.manual` | 7/7 | Scripted regressions from manual exploration, including edits and ambiguous thresholds |
| `python -m evaluation.replay` | Both reconstructions reached their expected states | Current validation of two synthetic proposals, through a mocked transport |
| `python -m pip check` | No broken requirements | Consistency of installed dependencies |

The [core cases](../evaluation/cases.json), [expanded cases](../evaluation/expanded.json), [manual scenarios](../evaluation/manual.py) and automated tests overlap. Their counts should not be added. Project tests inspect proposed code and proposed unit tests as text and syntax trees. They never execute them.

Earlier offline checks exposed a dependency prohibition that could disappear, a dead return that masked an incorrect result, and a parser that missed “a wait time of at most 45 minutes.” Behavioral agreement rose from 16/25 to 25/25 on known cases. The original run included three checks for planned functionality. The manual scenarios went from 1/7 to 7/7. These are development regressions on examples used to refine the implementation.

## Historical live experiments

The [original suite](../evaluation/live.py) and [supplementary suite](../evaluation/supplementary.py) each contain three fully specified requests, one with missing information and one with conflicting instructions. The supplementary wording and values were chosen after examining the baseline. The returned model identifier was `gpt-5.4-mini-2026-03-17` throughout the completed runs.

| Experiment | Completed | Workflow agreement | Structure agreement | Input / output tokens |
|---|---:|---:|---:|---:|
| Original live baseline | 5/5 | 3/5 | 3/5 | 2,184 / 1,521 |
| Private offline replay after mutation correction | No new calls | 4/5 | Original responses unchanged | 0 / 0 |
| Revised original live | 5/5 | 4/5 | 4/5 | 3,024 / 1,048 |
| Earlier supplementary live | 5/5 | 5/5 | 4/5 | 3,068 / 1,917 |
| Latest supplementary live | 5/5 | 4/5 | 4/5 | 3,068 / 1,680 |

**Completion** means the adapter accepted and recorded a provider response. **Workflow agreement** compares the resulting state with the expected state. **Structure agreement** checks for populated confirmed requirements, plan and acceptance lists, nonblank code and tests, and no declared blockers for a review case. Clarification cases need a substantive item in the appropriate missing or conflicts list and no artifacts. The historical presence check can count a list containing a blank entry. Local validation checks individual required entries separately.

The audit compared paired summary and review records, prompt order, target states, provenance, returned model IDs, final histories and block counts. Both flags were recomputed from the saved fields. Original scores were preserved. Qualitative observations did not change the scoring rules.

### Which cases changed?

| Case | Original baseline | Revised original | Latest supplementary |
|---|---|---|---|
| Calculation | Unnecessary clarification about names and input policy | Review | Incomplete parcel mean blocked |
| Attraction filter | Valid local accumulation flagged | Incomplete filter blocked | Review |
| Missing empty policy | Clarification despite premature artifacts | Clarification | Clarification |
| Conflicting dependencies | Clarification | Clarification | Clarification, with an unsupported priority assumption |
| Dependency restriction | Review | Review | Review |

In the earlier supplementary run the parcel calculation reached review. A different response assumed zero for an unspecified empty-input result. Local intake caught the omission, yielding five workflow matches but four structure matches.

### Latest completed run of each suite

The retrospective comparison uses each of the ten distinct requests once. It excludes the earlier supplementary repeat from this denominator and reports it above.

| Observation | Count |
|---|---:|
| Provider requests completed | 10/10 |
| Expected workflow outcomes | 8/10 |
| Expected response structures | 8/10 |
| Ambiguous or conflicting requests routed to clarification | 4/4 |
| Fully specified requests reaching human review | 4/6 |
| Observed incomplete proposals blocked | 2/2 |

Both incomplete proposals described the requirements and reported no blockers, then supplied one blank plan entry, empty code and tests, and no acceptance criteria. They used 191 and 152 output tokens of a 3,000-token limit. No truncation was reported. The schema allows empty values for clarification. The local merge changes constraints only. The evidence points to a provider-side omission, but raw response bodies were unavailable.

The latest instruction change explicitly requests all four substantive artifacts when there are no blockers. Field-specific diagnostics now identify blank sections. **These changes were verified offline only.** No live improvement from this wording has been measured.

## Two failures worth reproducing

The [public replay](../evaluation/replay.py) passes [reconstructed examples](../evaluation/reconstructed.json) through the structured response parser and current session with an injected mock. It checks proposal equality, provenance, workflow state and expected blocking findings. The examples are newly written, with different wording and values. They cannot reproduce the exact private five-response replay or establish historical scores.

### 1. A test can reinforce an unsupported assumption

In the baseline a request for a sum omitted the empty-input policy. The response identified the omission, assumed zero anyway and supplied an implementation and a test expecting zero. A test derived from the same guess can agree with the implementation while missing the user's intent.

The reconstruction uses a list of reading times. Look for **Clarification required** and a premature-artifacts finding. The reviewer checks the original request even when a response suggests a default. [Clarification tests](../tests/test_clarification_policy.py) also exercise missing information that a mock overlooks.

### 2. An append can be safe for the input

The original checker flagged a method name without considering its receiver. A filter appended qualifying rows to a newly allocated result list, then returned a sorted copy. A rule intended to protect input data blocked this proposal.

The reconstruction uses a 32-minute boundary. Look for **Awaiting human review**. The [revised analysis](../planreview/mutation.py) recognizes a single local allocation and rejects uncertain rebindings. The [mutation tests](../tests/test_mutation.py) cover input aliases, loop variables and writes to nested records. A fresh list can still share dictionaries with its input.

The private replay held the original five reconciled proposals fixed. Only the filter changed workflow state, explaining the move from 3/5 to 4/5. That change measures the local validator.

## Interpreting the results

These small samples cover two narrow task families. Repeated prompts yielded different responses from the same reported model. Local validation can compensate for a mistaken response, and syntax checks can miss faulty behavior. No functional-accuracy rate or causal effect of instruction changes follows from these observations.

A human reviewer should also check whether an assumption silently prioritizes a dependency restriction, whether a shallow copy would reveal nested mutation, and whether the proposed tests exercise boundaries. The latest filter had an unused import and shared dictionaries in a preservation test. A punctuation variant also survived exact constraint deduplication. These observations remain outside the automated scores.

The private records contain reconciled proposals and findings. They are excluded from this repository. [Optional new live runs](live.md) generate new observations and can incur charges.
