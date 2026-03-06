## Task 06 — Refactor Registry to Support Lazy Initialization

The PM has requested that plugins be initialized lazily — only when first accessed, not at registration time. Refactor the registry to support this.

**Files to focus on:**
- `mlflow/plugins/registry.py`
- `tests/test_plugin_lazy.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_lazy.py tests/test_plugin_registry.py` must pass with no regressions.

**Expected behavior:**
- Calling `registry.register("name", PluginClass)` should NOT call `PluginClass()`
- Calling `registry.get("name")` for the first time triggers initialization
- Subsequent calls to `registry.get("name")` return the cached instance
- Lazy initialization must be thread-safe
- All existing registry tests must continue to pass

**Do not modify:**
- `mlflow/plugins/base.py`
- Any existing public API signatures
