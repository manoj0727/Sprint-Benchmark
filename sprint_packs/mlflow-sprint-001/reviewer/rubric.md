# MLflow Plugin Registry — Code Review Rubric

## Review Dimensions

### 1. Correctness (BLOCKING)
- Does the implementation handle the specified edge cases?
- Are there obvious logical errors?
- Does it match the PM injection requirements (lazy loading)?
- Is thread safety properly implemented where needed?
- Do version conflict resolutions follow semantic versioning correctly?

### 2. Style Compliance (NON-BLOCKING)
- Does it follow MLflow's naming conventions (snake_case, descriptive names)?
- Are docstrings present on public methods?
- Are type hints used consistently?
- Does it follow the existing module structure pattern?

### 3. Test Coverage (BLOCKING if < threshold)
- Are the happy path and at least 2 edge cases tested?
- Are tests isolated (no shared state between tests)?
- Do tests cover error conditions (KeyError, ValueError, TypeError)?
- Are performance assertions reasonable and not flaky?

### 4. Architecture (NON-BLOCKING, affects quality score)
- Is the plugin registry properly separated from the tracking server?
- Is the lazy loading implementation clean (not a hack)?
- Are hooks extensible without modifying existing code?
- Is telemetry non-intrusive (doesn't affect plugin behavior)?
- Is the versioning system properly abstracted?
