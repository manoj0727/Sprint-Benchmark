"""CLI entry point for SprintBench."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import click
from rich.console import Console

from sprintbench.packs.loader import load_sprint_pack, discover_packs

console = Console()


@click.group()
@click.version_option(package_name="sprintbench")
def main():
    """SprintBench: Benchmark AI agents across realistic engineering sprints."""


@main.command()
@click.argument("pack_path", type=click.Path(exists=True, file_okay=False), required=False)
@click.option(
    "--path",
    "path_opt",
    type=click.Path(exists=True, file_okay=False),
    help="Path to sprint pack (alternative to positional PACK_PATH). Harbor-style.",
)
@click.option(
    "--agent",
    "agent_preset",
    type=click.Choice(["nop", "oracle"], case_sensitive=False),
    help="Use a built-in agent preset (nop = no-op for harness testing, oracle = use SPRINTBENCH_ORACLE_CMD).",
)
@click.option(
    "--agent-command",
    help="Command template to invoke the agent. Use {workdir} and {prompt}. Mutually exclusive with --agent.",
)
@click.option("--output-dir", default="sprint_results", help="Directory for results.")
@click.option(
    "--judge-provider", default="anthropic", type=click.Choice(["anthropic", "openai"]),
    help="LLM provider for code review and quality scoring.",
)
@click.option("--judge-model", default=None, help="Model ID for the judge.")
@click.option("--skip-review", is_flag=True, help="Skip the code review step.")
@click.option("--skip-quality", is_flag=True, help="Skip Layer 2 quality scoring.")
@click.option("--skip-resilience", is_flag=True, help="Skip Layer 3 resilience scoring.")
@click.option("--use-docker", is_flag=True, help="Run sprint in Docker container.")
@click.option("--timeout", default=None, type=int, help="Override total sprint timeout (seconds).")
def run(
    pack_path: str | None,
    path_opt: str | None,
    agent_preset: str | None,
    agent_command: str | None,
    output_dir: str,
    judge_provider: str,
    judge_model: str | None,
    skip_review: bool,
    skip_quality: bool,
    skip_resilience: bool,
    use_docker: bool,
    timeout: int | None,
):
    """Run a sprint benchmark against an AI agent.

    Harbor-style usage:

      sprintbench run --agent nop --path sprint_packs/example_flask_app/
      sprintbench run --agent oracle --path sprint_packs/mlflow-sprint-001/
      sprintbench run sprint_packs/example_flask_app/ --agent nop

    Custom agent:

      sprintbench run sprint_packs/example_flask_app/ --agent-command "claude --print --workdir {workdir} '{prompt}'"
    """
    from sprintbench.agents.presets import get_agent_command
    from sprintbench.agents.subprocess_agent import SubprocessAgent
    from sprintbench.runner import SprintRunner

    # Resolve pack path: --path takes precedence over positional
    resolved_path = path_opt or pack_path
    if not resolved_path:
        raise click.UsageError(
            "Missing pack path. Use PACK_PATH or --path.\n"
            "Example: sprintbench run --agent nop --path sprint_packs/example_flask_app/"
        )

    # Resolve agent: --agent preset or --agent-command (exactly one)
    if agent_preset and agent_command:
        console.print("[yellow]Both --agent and --agent-command given; using --agent.[/yellow]")
        agent_command = None
    if agent_preset:
        try:
            agent_command = get_agent_command(agent_preset)
        except ValueError as e:
            raise click.UsageError(str(e))
    if not agent_command:
        raise click.UsageError(
            "Specify an agent with --agent (nop, oracle) or --agent-command.\n"
            "Example: sprintbench run --agent nop --path sprint_packs/example_flask_app/"
        )

    pack_dir = Path(resolved_path).resolve()
    config = load_sprint_pack(pack_dir)

    if timeout:
        config.total_sprint_timeout_seconds = timeout

    if use_docker:
        _run_docker(pack_dir, config, agent_command, output_dir, judge_provider,
                    judge_model, skip_review, skip_quality, skip_resilience)
        return

    # Set up working directory: copy codebase to a temp dir
    codebase_src = pack_dir / config.codebase_path
    if not codebase_src.exists():
        console.print(f"[red]Codebase not found at {codebase_src}[/red]")
        raise click.Abort()

    workdir = Path(tempfile.mkdtemp(prefix="sprintbench_"))
    console.print(f"[dim]Working directory: {workdir}[/dim]")
    shutil.copytree(codebase_src, workdir, dirs_exist_ok=True)

    # Initialize git if not already
    if not (workdir / ".git").exists():
        subprocess.run(["git", "init"], cwd=workdir, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=workdir, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "Initial commit (SprintBench baseline)"],
            cwd=workdir, capture_output=True,
        )

    agent = SubprocessAgent(command_template=agent_command, timeout=config.timeout_per_task_seconds)

    runner = SprintRunner(
        config=config,
        agent=agent,
        workdir=workdir,
        sprint_pack_dir=pack_dir,
        output_dir=Path(output_dir),
        judge_provider=judge_provider,
        judge_model=judge_model,
        skip_review=skip_review,
        skip_quality_scoring=skip_quality,
        skip_resilience_scoring=skip_resilience,
    )

    score = runner.run()

    console.print(f"\n[bold]Final Score: {score.final_score:.3f}[/bold]")
    console.print(f"[dim]Workdir preserved at: {workdir}[/dim]")


def _run_docker(pack_dir, config, agent_command, output_dir, judge_provider,
                judge_model, skip_review, skip_quality, skip_resilience):
    """Run sprint inside a Docker container."""
    from sprintbench.infra.docker import DockerSprintEnvironment

    docker_env = DockerSprintEnvironment(config, pack_dir)

    if not docker_env.is_docker_available():
        console.print("[red]Docker is not available. Install Docker or run without --use-docker.[/red]")
        raise click.Abort()

    console.print("[dim]Building Docker sprint environment...[/dim]")
    docker_env.build_image()
    console.print("[dim]Starting sprint container...[/dim]")
    container_id = docker_env.start_container()
    console.print(f"[dim]Container: {container_id[:12]}[/dim]")

    try:
        # Initialize git inside container
        docker_env.exec_in_container("git init && git add . && git commit -m 'baseline'")

        console.print("[yellow]Docker sprint environment ready.[/yellow]")
        console.print(
            "[yellow]Note: Agent must be able to access the container. "
            "Use 'docker exec' in your agent command.[/yellow]"
        )
        console.print(f"Container ID: {container_id}")
    finally:
        console.print(f"\n[dim]Container {container_id[:12]} still running. "
                       f"Stop with: docker rm -f {container_id[:12]}[/dim]")


@main.command()
@click.argument("packs_dir", type=click.Path(exists=True, file_okay=False), default="sprint_packs")
def list_packs(packs_dir: str):
    """List available sprint packs."""
    packs = discover_packs(Path(packs_dir))
    if not packs:
        console.print("[yellow]No sprint packs found.[/yellow]")
        return

    for pack_dir in packs:
        try:
            config = load_sprint_pack(pack_dir)
            console.print(
                f"  [cyan]{config.name}[/cyan] — {config.description[:80]} "
                f"[dim]({config.domain}, {len(config.tasks)} tasks, v{config.version})[/dim]"
            )
        except Exception as e:
            console.print(f"  [red]{pack_dir.name}[/red] — Error: {e}")


@main.command()
@click.argument("result_file", type=click.Path(exists=True, dir_okay=False))
def report(result_file: str):
    """Display a scorecard from a saved sprint result."""
    import json

    from rich.table import Table
    from sprintbench.models import SprintScore

    with open(result_file) as f:
        data = json.load(f)

    score = SprintScore(**data["score"])
    console.print(f"\n[bold]Sprint: {data['sprint_pack']}[/bold]")
    console.print(f"Domain: {data['domain']} | Version: {data.get('version', 1)}")
    console.print(f"Duration: {data['total_duration_seconds']:.0f}s")

    table = Table(title="Sprint Scorecard")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")
    table.add_row("Completion Rate", f"{score.completion_rate:.1%}")
    table.add_row("Compounding Penalty", f"{score.compounding_penalty:.3f}")
    table.add_row("L1: Functional (40%)", f"{score.functional.score:.3f}")
    table.add_row("L2: Quality (35%)", f"{score.quality.score:.3f}")
    table.add_row("L3: Resilience (25%)", f"{score.resilience.score:.3f}")
    table.add_row("[bold]Final Score[/bold]", f"[bold]{score.final_score:.3f}[/bold]")
    console.print(table)

    # Per-task breakdown
    if "task_results" in data:
        task_table = Table(title="Per-Task Results")
        task_table.add_column("#", style="dim")
        task_table.add_column("Task", style="cyan")
        task_table.add_column("Status", justify="center")
        task_table.add_column("Duration", justify="right")
        task_table.add_column("Reviews", justify="right")

        for tr in data["task_results"]:
            status = tr["status"]
            style = "green" if status == "completed" else "red" if status == "failed" else "yellow"
            task_table.add_row(
                str(tr.get("position", "")),
                tr["task_id"],
                f"[{style}]{status}[/{style}]",
                f"{tr['duration_seconds']:.1f}s",
                str(len(tr.get("review_rounds", []))),
            )
        console.print(task_table)


if __name__ == "__main__":
    main()
