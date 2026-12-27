Keep simulation memory-only. Never evaluate Kotlin as Python evidence. Run pytest, demo and a clean wheel smoke test after changes. Record limitations and evidence in HANDOFF.md and TEST_RESULTS.md.

Test source in a regular virtual environment. Embedded Python isolates imports and can accidentally test a stale wheel. Run browser_check.py after wheel installation. Never transmit SQL diffs.
