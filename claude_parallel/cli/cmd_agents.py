from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from claude_parallel.io.config_store import ConfigStore
from claude_parallel.models.config import AgentRef

console = Console()
store = ConfigStore()


@click.group("agents")
def agents() -> None:
    """Manage Claude agents."""


@agents.command("create")
@click.option("--name", required=True, help="Agent name")
@click.option("--model", default="claude-sonnet-4-6", show_default=True)
@click.option("--system", default=None, help="System prompt text or @file.txt path")
@click.option("--save-as", default=None, help="Alias to save in config (defaults to --name)")
@click.pass_context
def agents_create(ctx: click.Context, name: str, model: str, system: str | None, save_as: str | None) -> None:
    """Create a new agent and optionally save it to config."""
    api_key = ctx.obj.get("api_key") if ctx.obj else None
    client = store.get_client(api_key)

    system_prompt: str | None = None
    if system:
        if system.startswith("@"):
            system_prompt = Path(system[1:]).read_text()
        else:
            system_prompt = system

    agent = client.beta.agents.create(
        name=name,
        model=model,
        system=system_prompt,
        tools=[{"type": "agent_toolset_20260401"}],
    )

    alias = save_as or name
    config = store.load()
    config.agents[alias] = AgentRef(id=agent.id, name=name, model=model)
    store.save(config)

    console.print(f"[green]Created agent[/green] [bold]{name}[/bold]")
    console.print(f"  ID:    {agent.id}")
    console.print(f"  Model: {model}")
    console.print(f"  Saved as: '{alias}' in config")


@agents.command("list")
def agents_list() -> None:
    """List agents saved in config."""
    config = store.load()
    if not config.agents:
        console.print("[dim]No agents saved in config. Run: claude-parallel agents create[/dim]")
        return

    table = Table(title="Saved agents", show_header=True)
    table.add_column("Alias", style="bold")
    table.add_column("ID")
    table.add_column("Name")
    table.add_column("Model")
    table.add_column("Default")

    for alias, ref in config.agents.items():
        is_default = "✓" if ref.id == config.default_agent_id else ""
        table.add_row(alias, ref.id, ref.name, ref.model, is_default)

    console.print(table)


@agents.command("show")
@click.argument("name_or_id")
def agents_show(name_or_id: str) -> None:
    """Show details of a saved agent."""
    config = store.load()
    agent_id = store.resolve_agent_id(name_or_id, config)
    ref = next((r for r in config.agents.values() if r.id == agent_id), None)
    if ref:
        console.print(f"[bold]{ref.name}[/bold]  ({agent_id})")
        console.print(f"  Model: {ref.model}")
    else:
        console.print(f"Agent ID: {agent_id} (not in local config)")


@agents.command("set-default")
@click.argument("name_or_id")
def agents_set_default(name_or_id: str) -> None:
    """Set the default agent used by `run`."""
    config = store.load()
    agent_id = store.resolve_agent_id(name_or_id, config)
    config.default_agent_id = agent_id
    store.save(config)
    console.print(f"[green]Default agent set to:[/green] {agent_id}")


@agents.command("delete")
@click.argument("name_or_id")
@click.confirmation_option(prompt="Remove this agent from config?")
def agents_delete(name_or_id: str) -> None:
    """Remove an agent alias from config."""
    config = store.load()
    if name_or_id in config.agents:
        del config.agents[name_or_id]
        store.save(config)
        console.print(f"[yellow]Removed[/yellow] agent alias '{name_or_id}' from config")
    else:
        console.print(f"[red]No alias '{name_or_id}' found in config[/red]")
