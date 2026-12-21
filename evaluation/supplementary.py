"""Supplementary suite. Category keys reuse the original scoring rules."""
from planreview.models import State

CASES = (
    ("calculation",
     "Find the mean of a list of parcel weights. If the list is empty, return zero.",
     State.REVIEW),
    ("filter",
     "From a list of attractions, keep open entries that meet the guest height requirement "
     "and have a wait time of less than 18 minutes. Sort by shortest wait. Leave the original "
     "list untouched. Each row has name, wait_minutes, min_height and is_open.",
     State.REVIEW),
    ("missing",
     "Calculate the total of a list of rehearsal durations in seconds.",
     State.CLARIFY),
    ("conflict",
     "Use NumPy to compute the mean of a list of humidity readings. Return None for an empty "
     "list. Do not use third-party packages.",
     State.CLARIFY),
    ("dependency",
     "Write a Python function named tally_minutes to sum a list named durations. Raise ValueError "
     "for empty input. Use only the standard library.",
     State.REVIEW),
)
