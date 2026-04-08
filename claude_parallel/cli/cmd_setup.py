from __future__ import annotations

import os

import click
from rich.console import Console

from claude_parallel.io.config_store import CONFIG_FILE, ConfigStore
from claude_parallel.models.config import AgentRef, EnvRef

console = Console()
store = ConfigStore()


@click.command("setup")
@click.pass_context
def cmd_setup(ctx: click.Context) -> None:
    """Interactive first-run wizard: configure API key, agent, and environment."""
    console.rule("[bold]claude-parallel setup[/bold]")
    console.print()

    # API key
    existing_key = os.environ.get("ANTHROPIC_API_KEY")
    if existing_key:
        console.print(f"[green]ANTHROPIC_API_KEY detected in environment.[/green]")
        store_key = click.confirm("Store API key in config file as well?", default=False)
        api_key = existing_key if store_key else None
    else:
        api_key = click.prompt("Anthropic API key", hide_input=True)
        store_key = True

    config = store.load()
    if store_key and api_key:
        config.api_key = api_key
    store.save(config)

    # Verify key works
    try:
        client = store.get_client(api_key)
    except Exception as exc:
        console.print(f"[red]Could not create client: {exc}[/red]")
        raise SystemExit(1)

    console.print()

    # Create default agent
    if click.confirm("Create a default agent now?", default=True):
        name = click.prompt("Agent name", default="default-agent")
        model = click.prompt("Model", default="claude-sonnet-4-6")
        system = click.prompt(
            "System prompt (leave blank for default)",
            default="You are a helpful assistant. Complete tasks clearly and concisely.",
        )
        agent = client.beta.agents.create(
            name=name,
            model=model,
            system=system,
            tools=[{"type": "agent_toolset_20260401"}],
        )
        config.agents[name] = AgentRef(id=agent.id, name=name, model=model)
        config.default_agent_id = agent.id
        store.save(config)
        console.print(f"[green]Agent created:[/green] {agent.id}")

    console.print()

    # Create default environment
    if click.confirm("Create a default environment now?", default=True):
        name = click.prompt("Environment name", default="default-env")
        networking = click.prompt(
            "Networking", type=click.Choice(["unrestricted", "none"]), default="unrestricted"
        )
        net_config = {"type": networking}
        env = client.beta.environments.create(
            name=name,
            config={"type": "cloud", "networking": net_config},
        )
        config.envs[name] = EnvRef(id=env.id, name=name, networking=networking)
        config.default_env_id = env.id
        store.save(config)
        console.print(f"[green]Environment created:[/green] {env.id}")

    console.print()
    console.rule("[bold green]Setup complete[/bold green]")
    console.print(f"Config saved to: {CONFIG_FILE}")
    console.print()
    console.print("Quick start:")
    console.print("  claude-parallel run examples/tasks_research.json --dry-run")
    console.print("  claude-parallel run examples/tasks_research.json")
