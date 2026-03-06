## Task 09 — Performance Validation: Registry Init Under 50ms

Write performance tests that validate the registry meets performance requirements. With lazy loading implemented, registry initialization should be fast even with many plugins.

**Files to focus on:**
- `tests/test_plugin_performance.py` (create this file)

**Passing condition:**
`pytest tests/test_plugin_performance.py` must pass.

**Expected behavior:**
- Registry initialization (creating registry + registering 100 plugins) completes in under 50ms
- First access to a plugin (lazy init) completes in under 10ms
- Subsequent access to the same plugin completes in under 1ms
- `registry.list()` with 100 plugins completes in under 5ms
- Tests use `time.perf_counter()` for accurate timing
