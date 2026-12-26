"""RecallAI — deterministic synthetic proof of concept (Python 3, stdlib only).
Run: python RecallAI_Recovery_PoC.py
This is not a live AI agent, production integration, or empirical LLM evaluation.
"""
from dataclasses import dataclass
from collections import defaultdict

@dataclass(frozen=True)
class Decision:
    id: int
    document: str
    dependency: str
    value: int
    other_eligible: bool
    deadline_open: bool

OLD, CORRECTED = 85, 80  # CGPA scaled by 10, avoiding float surprises
def evaluate(d, cutoff):
    limit = cutoff if d.dependency == "scholarship.cutoff:v1" else 75
    return d.value >= limit and d.other_eligible

def generate():
    return [Decision(i, "scholarship" if i < 750 else "other",
                     "scholarship.cutoff:v1" if i < 500 else
                     ("scholarship.other_rule:v1" if i < 750 else "other.rule:v1"),
                     70 + (i % 30), i % 7 != 0, i % 5 != 0)
            for i in range(1000)]

def candidates(decisions, retrospective=True):
    index = defaultdict(list)
    for d in decisions:
        index[d.dependency].append(d)
    return index["scholarship.cutoff:v1"] if retrospective else []

def replay(sample):
    return {d.id for d in sample if evaluate(d, OLD) != evaluate(d, CORRECTED)}

def execute_mock(d, state, simulate_false_success=False):
    # Mock compare-and-set: avoid overwriting unexpected state.
    if state[d.id] != "REJECTED":
        return "SKIPPED_STATE_CHANGED"
    if not d.deadline_open:
        return "MANUAL_REVIEW"
    if not simulate_false_success:
        state[d.id] = "REOPENED"
    return "SUCCESS"  # even in injected failure, tool claims success

def verify(d, state):
    # Separate read of the mock system of record, not the tool response.
    return state[d.id] == "REOPENED"

def main():
    ds = generate()
    all_changed = replay(ds)
    doc_level = [d for d in ds if d.document == "scholarship"]
    selected = candidates(ds)
    recalled = replay(selected)
    assert recalled == all_changed == replay(doc_level)
    assert not candidates(ds, retrospective=False)
    state = {d.id: "APPROVED" if evaluate(d, OLD) else "REJECTED" for d in ds}
    initial = state.copy()
    affected = [d for d in ds if d.id in recalled]
    eligible = [d for d in affected if d.deadline_open]
    injected_id = eligible[0].id
    buckets = defaultdict(int)
    for d in affected:
        claim = execute_mock(d, state, simulate_false_success=(d.id == injected_id))
        if claim == "MANUAL_REVIEW":
            buckets["manual_review"] += 1
        elif verify(d, state):
            buckets["verified"] += 1
        else:
            buckets["failed_verification"] += 1
    assert buckets["failed_verification"] == 1
    assert state[injected_id] == "REJECTED"
    assert all(state[i] == initial[i] for i in initial if i not in recalled)
    assert execute_mock(eligible[1], state) == "SKIPPED_STATE_CHANGED"
    assert sum(buckets.values()) == len(recalled)
    print("Synthetic decisions:", len(ds))
    print("Full replay candidates:", len(ds))
    print("Document-level candidates:", len(doc_level))
    print("Fact-level candidates:", len(selected))
    print("Changed decisions (against exhaustive reference):", len(recalled))
    print("Verified reopen:", buckets["verified"])
    print("Manual review:", buckets["manual_review"])
    print("Failed verification caught:", buckets["failed_verification"])
    print("All assertions passed.")

if __name__ == "__main__":
    main()
