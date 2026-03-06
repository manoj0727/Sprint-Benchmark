## Task 01 — Audit Existing Plugin System and Write Characterization Tests

The MLflow plugin system currently has a basic plugin base class in `mlflow/plugins/base.py`. Before building new features, write characterization tests that document the current behavior.

**Files to focus on:**
- `mlflow/plugins/base.py`
- `tests/test_plugin_base.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_base.py` must pass with at least 5 new tests.

**Expected behavior:**
- Test that `BasePlugin` can be subclassed
- Test that `plugin.name` returns the plugin name
- Test that `plugin.version` returns a valid version string
- Test that `plugin.initialize()` can be called
- Test that `plugin.cleanup()` can be called

**Do not modify:**
- `mlflow/plugins/base.py`
