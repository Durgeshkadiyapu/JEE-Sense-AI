# Offline tools

Run modules from the project root in the project Python environment. For tools that import `sense_ai`, set `$env:PYTHONPATH = (Resolve-Path src).Path` in PowerShell first. The student preview can start without the research database or extraction pipeline.

| Task | Command or location |
| --- | --- |
| Inspect preview build inputs | `python -B scripts/check_preview_inputs.py --inputs-only` |
| Check a fresh build in a temporary directory | `python -B scripts/check_preview_inputs.py frontend/dist` |
| Inspect public-schema table counts and extensions | `python -B -m scripts.inspect_database` |
| Inspect the research chapter catalog | `python -B -m scripts.inspect_chapters` |
| Time full-text queries on the research database | `python -B -m scripts.benchmark_postgres_search` |
| Inspect supported annotation review options | `python -B -m scripts.quality.evaluate_annotations --help` |
| Compare three aligned extraction runs | `python -B -m scripts.quality.specialist_routing --help` |

The database diagnostics read the configured PostgreSQL connection. Use a local research database. The chapter and search commands require populated research tables. Keep generated outputs outside version control.

## Extraction checks

[Quality tools](quality/) group the formula, geometry, ownership, reconstruction and mutation checks. The [source validator](validate_verified_gate.py) verifies that reconstructed text can be traced to the original characters. These checks can find overlapping options and unsupported edits. They cannot determine whether the printed solution is correct.

[Historical classifier material](history/) preserves earlier experiments. Use the [engineering index](../docs/README.md) to find recorded results and the [setup guide](../docs/SETUP.md) to run regression checks.
