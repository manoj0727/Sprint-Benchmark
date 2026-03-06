## Task 04 — Implement Version Conflict Resolution

Add version awareness to the plugin registry. When multiple versions of a plugin are discovered, the registry must resolve conflicts using semantic versioning.

**Files to focus on:**
- `mlflow/plugins/registry.py`
- `mlflow/plugins/versioning.py` (create this file)
- `tests/test_plugin_versioning.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_versioning.py` must pass with no regressions.

**Expected behavior:**
- `registry.register("name", PluginClass, version="1.2.0")` registers with version
- When two plugins with the same name but different versions are registered, the higher version wins
- `registry.get("name")` returns the highest version
- `registry.get("name", version="1.0.0")` returns a specific version
- Invalid version strings raise `ValueError`
- Version comparison follows semantic versioning rules

**Do not modify:**
- `mlflow/plugins/base.py`
