## Task 05 — Add Plugin Configuration and Validation

Add a configuration system for plugins. Each plugin should be able to declare its required configuration, and the registry should validate configuration at registration time.

**Files to focus on:**
- `mlflow/plugins/base.py` — add `get_config_schema()` method
- `mlflow/plugins/registry.py` — validate config on registration
- `tests/test_plugin_config.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_config.py` must pass with no regressions.

**Expected behavior:**
- Plugins can override `get_config_schema()` to return a dict of required config keys and types
- `registry.register("name", PluginClass, config={"key": "value"})` validates config against schema
- Missing required config keys raise `ValueError`
- Wrong config value types raise `TypeError`
- Plugins without a schema accept any config
