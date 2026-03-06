"""Docker-based sprint environment management.

Per guide section 2.2: Sprint Environment is a Docker container with
real OSS repo checked out at a specific commit.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from sprintbench.models import SprintPackConfig


DOCKERFILE_TEMPLATE = """\
FROM python:3.11-slim

RUN apt-get update && apt-get install -y git curl build-essential && \\
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

{repo_clone}
{setup_commands}

ENV REPO_ROOT=/workspace
"""


class DockerSprintEnvironment:
    """Manages Docker containers for isolated sprint execution."""

    def __init__(self, config: SprintPackConfig, pack_dir: Path):
        self.config = config
        self.pack_dir = pack_dir
        self.container_id: str | None = None
        self.image_tag = f"sprintbench:{config.id or config.name}"

    def build_image(self) -> str:
        """Build or use existing Docker image for the sprint."""
        if self.config.docker_image:
            return self.config.docker_image

        # Check for custom Dockerfile
        if self.config.dockerfile:
            dockerfile_path = self.pack_dir / self.config.dockerfile
            if dockerfile_path.exists():
                subprocess.run(
                    ["docker", "build", "-t", self.image_tag,
                     "-f", str(dockerfile_path), str(self.pack_dir)],
                    check=True, capture_output=True, text=True,
                )
                return self.image_tag

        # Generate Dockerfile from config
        repo_clone = ""
        if self.config.repo and self.config.base_commit:
            repo_clone = (
                f"RUN git clone https://github.com/{self.config.repo}.git . && \\\n"
                f"    git checkout {self.config.base_commit}"
            )
        else:
            repo_clone = "COPY codebase/ /workspace/"

        setup_cmds = ""
        if self.config.setup_commands:
            cmds = " && \\\n    ".join(self.config.setup_commands)
            setup_cmds = f"RUN {cmds}"

        dockerfile_content = DOCKERFILE_TEMPLATE.format(
            repo_clone=repo_clone,
            setup_commands=setup_cmds,
        )

        # Write temp Dockerfile and build
        tmp_dockerfile = self.pack_dir / ".Dockerfile.sprintbench"
        tmp_dockerfile.write_text(dockerfile_content)
        try:
            subprocess.run(
                ["docker", "build", "-t", self.image_tag,
                 "-f", str(tmp_dockerfile), str(self.pack_dir)],
                check=True, capture_output=True, text=True,
            )
        finally:
            tmp_dockerfile.unlink(missing_ok=True)

        return self.image_tag

    def start_container(self) -> str:
        """Start a sprint container and return container ID."""
        image = self.build_image()
        result = subprocess.run(
            ["docker", "run", "-d", "--name", f"sprintbench-{self.config.id or self.config.name}",
             "-w", "/workspace", image, "sleep", "infinity"],
            check=True, capture_output=True, text=True,
        )
        self.container_id = result.stdout.strip()
        return self.container_id

    def exec_in_container(self, command: str, timeout: int = 120) -> tuple[int, str]:
        """Execute a command inside the running container."""
        if not self.container_id:
            raise RuntimeError("Container not started")
        result = subprocess.run(
            ["docker", "exec", self.container_id, "bash", "-c", command],
            capture_output=True, text=True, timeout=timeout,
        )
        return result.returncode, result.stdout + result.stderr

    def copy_to_container(self, local_path: Path, container_path: str) -> None:
        if not self.container_id:
            raise RuntimeError("Container not started")
        subprocess.run(
            ["docker", "cp", str(local_path), f"{self.container_id}:{container_path}"],
            check=True, capture_output=True,
        )

    def copy_from_container(self, container_path: str, local_path: Path) -> None:
        if not self.container_id:
            raise RuntimeError("Container not started")
        subprocess.run(
            ["docker", "cp", f"{self.container_id}:{container_path}", str(local_path)],
            check=True, capture_output=True,
        )

    def stop_and_remove(self) -> None:
        """Clean up the container."""
        if self.container_id:
            subprocess.run(
                ["docker", "rm", "-f", self.container_id],
                capture_output=True, text=True,
            )
            self.container_id = None

    def is_docker_available(self) -> bool:
        """Check if Docker is available on the system."""
        try:
            result = subprocess.run(
                ["docker", "info"], capture_output=True, text=True, timeout=10,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
