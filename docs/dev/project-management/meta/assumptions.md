# Assumptions ledger — PRD 00044

## 1: Split take_snapshot, compare, and _filter_overrides in target_snapshot.py

Ivan (sonnet):

- No specific test file was named in the prompt, so I did not invoke pytest myself; I relied on the AST check (which I reproduced manually since no script path was given) and ruff format/check as my verification, leaving the full-suite pass/skip-count comparison to the orchestrator.
- Preserved the original violation ordering in `compare` (structural, then tracked, then untracked-removed/modified, then ignored-removed) since no test was available to confirm ordering independence, to avoid behavior drift.
- Kept docstrings but redistributed their content across the new helper functions rather than deleting documentation, since the original docstrings described behavior now split across functions.

## 2: Split claim and main in allocate_prd_number.py

Ivan (sonnet):

- Assumed the task wants the three originally public functions (`claimed_numbers`, `claim`, `main`) to keep their exact names/signatures since tests likely call them directly, and that any new helpers introduced are free to be private/renamed since no test should reference them. No test file was in the allowlist to confirm this.
