## Task 02 — Implement Base PluginRegistry Class with Registration API

Create a `PluginRegistry` class in `mlflow/plugins/registry.py` that manages plugin registration and retrieval.

**Files to focus on:**
- `mlflow/plugins/registry.py` (create this file)
- `tests/test_plugin_registry.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_registry.py` must pass with no regressions in the existing test suite.

**Expected behavior:**
- `registry = PluginRegistry()` creates a new registry
- `registry.register("name", PluginClass)` registers a plugin class
- `registry.get("name")` returns an initialized plugin instance
- `registry.list()` returns all registered plugin names
- `registry.has("name")` checks if a plugin is registered
- Registering a duplicate name raises `ValueError`
- Getting an unregistered plugin raises `KeyError`

**Do not modify:**
- `mlflow/plugins/base.py`
