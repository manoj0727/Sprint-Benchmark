## Task 08 — Add Telemetry Hooks for Plugin Load Events

Add telemetry/observability to the plugin system. Track plugin load times, initialization failures, and hook execution metrics.

**Files to focus on:**
- `mlflow/plugins/telemetry.py` (create this file)
- `mlflow/plugins/registry.py` — instrument with telemetry
- `tests/test_plugin_telemetry.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_telemetry.py` must pass with no regressions.

**Expected behavior:**
- `PluginTelemetry` class tracks: load_count, load_time_ms, error_count, last_error
- `registry.get_telemetry()` returns telemetry data for all plugins
- `registry.get_telemetry("name")` returns telemetry for a specific plugin
- Telemetry is updated on every plugin load and hook execution
- Telemetry data is serializable to JSON
