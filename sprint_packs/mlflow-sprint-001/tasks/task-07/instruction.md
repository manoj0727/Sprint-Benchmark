## Task 07 — Integrate Registry into MLflow Tracking Server

Wire the plugin registry into the MLflow tracking server so that plugins can hook into experiment lifecycle events (run start, run end, artifact logged).

**Files to focus on:**
- `mlflow/plugins/hooks.py` (create this file)
- `mlflow/tracking.py` — add plugin hook points
- `tests/test_plugin_integration.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_integration.py` must pass.

**Expected behavior:**
- Define hook points: `on_run_start(run_info)`, `on_run_end(run_info)`, `on_artifact_logged(artifact_info)`
- Plugins can implement any combination of hooks
- The tracking server calls registered plugin hooks at the appropriate lifecycle points
- Hook failures in one plugin do not prevent other plugins from being called
- Hook execution is logged
