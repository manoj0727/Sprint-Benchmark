"""MLflow tracking server (simplified for sprint)."""

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class RunInfo:
    """Information about an MLflow run."""
    run_id: str
    experiment_id: str
    status: str = "RUNNING"
    tags: dict[str, str] = field(default_factory=dict)


@dataclass
class ArtifactInfo:
    """Information about a logged artifact."""
    run_id: str
    path: str
    size_bytes: int = 0


class TrackingServer:
    """Simplified MLflow tracking server for sprint tasks."""

    def __init__(self):
        self.runs: dict[str, RunInfo] = {}
        self._run_counter = 0

    def create_run(self, experiment_id: str, tags: dict[str, str] | None = None) -> RunInfo:
        """Create a new run."""
        self._run_counter += 1
        run_id = f"run-{self._run_counter:04d}"
        run = RunInfo(
            run_id=run_id,
            experiment_id=experiment_id,
            tags=tags or {},
        )
        self.runs[run_id] = run
        logger.info(f"Created run {run_id}")
        return run

    def end_run(self, run_id: str, status: str = "FINISHED") -> RunInfo:
        """End a run."""
        if run_id not in self.runs:
            raise KeyError(f"Run {run_id} not found")
        run = self.runs[run_id]
        run.status = status
        logger.info(f"Ended run {run_id} with status {status}")
        return run

    def log_artifact(self, run_id: str, path: str, size_bytes: int = 0) -> ArtifactInfo:
        """Log an artifact to a run."""
        if run_id not in self.runs:
            raise KeyError(f"Run {run_id} not found")
        artifact = ArtifactInfo(run_id=run_id, path=path, size_bytes=size_bytes)
        logger.info(f"Logged artifact {path} to run {run_id}")
        return artifact
