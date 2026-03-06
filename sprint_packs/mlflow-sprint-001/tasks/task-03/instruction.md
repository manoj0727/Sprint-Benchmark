## Task 03 — Add Plugin Discovery via Entry Points

Extend the `PluginRegistry` to automatically discover plugins using Python's `importlib.metadata.entry_points()` mechanism.

**Files to focus on:**
- `mlflow/plugins/registry.py`
- `tests/test_plugin_discovery.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_discovery.py` must pass with no regressions in existing tests.

**Expected behavior:**
- `registry.discover(group="mlflow.plugins")` scans entry points and registers found plugins
- Discovered plugins are available via `registry.get("name")`
- Discovery handles missing or broken entry points gracefully (logs warning, doesn't crash)
- `registry.discover()` can be called multiple times without duplicating registrations

**Do not modify:**
- `mlflow/plugins/base.py`
- Any existing public API signatures
