# Fuzzing Agent

**Layer:** 4 — The Crucible
**Location:** `agents/crucible/fuzzing/fuzzing_agent/agent.py`
**Agent type:** `fuzzing`

---

## Purpose
Generates targeted fuzz test cases and Hypothesis-style property tests to expose crashes, type errors, and invariant violations in the Forge-built code.

## Task Types

| Task | Description |
|---|---|
| `fuzzing.generate` | Generate fuzz cases + property tests for built files |

## What's Generated

**Fuzz cases** — malformed inputs targeting known edge cases:
- Boundary values: `0`, `-1`, `MAX_INT`, `MAX_INT + 1`
- Unicode: null bytes `\u0000`, RTL override, 100k-char strings
- Type coercion: string where int expected, array where object expected
- Deeply nested: `{"a": {"a": {"a": ...}}}` (100 levels)
- Missing fields: all optional combinations

**Property tests** — Hypothesis invariants:
```python
@given(st.integers(min_value=1, max_value=100))
def test_order_total_always_positive(quantity):
    assert calculate_total(quantity) >= 0
```

## SGG Writes
- `FuzzResult` nodes (stores fuzz cases + property tests as JSON)

## Contract
```python
consumes: ["odin.tasks.fuzzing.>"]
produces: ["odin.results.fuzzing", "odin.events.crucible.fuzzing_done"]
sgg_reads: ["Feature"]
sgg_writes: ["FuzzResult"]
```
