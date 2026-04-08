from __future__ import annotations

import click

from claude_parallel.cli.cmd_agents import agents
from claude_parallel.cli.cmd_config import config_group
from claude_parallel.cli.cmd_envs import envs
from claude_parallel.cli.cmd_run import cmd_run
from claude_parallel.cli.cmd_setup import cmd_setup


@click.group()
@click.option("--api-key", envvar="ANTHROPIC_API_KEY", default=None, hidden=True,
              help="Anthropic API key (overrides env var and config)")
@click.option("--no-color", is_flag=True, default=False, help="Disable color output")
@click.pass_context
def cli(ctx: click.Context, api_key: str | None, no_color: bool) -> None:
    """claude-parallel — run tasks across parallel Claude Managed Agent sessions."""
    ctx.ensure_object(dict)
    ctx.obj["api_key"] = api_key
    ctx.obj["no_color"] = no_color


cli.add_command(cmd_setup, name="setup")
cli.add_command(cmd_run, name="run")
cli.add_command(agents, name="agents")
cli.add_command(envs, name="envs")
cli.add_command(config_group, name="config")


if __name__ == "__main__":
    cli()
