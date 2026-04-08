from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from claude_parallel.io.config_store import ConfigStore
from claude_parallel.models.config import EnvRef

console = Console()
store = ConfigStore()


@click.group("envs")
def envs() -> None:
    """Manage Claude environments."""


@envs.command("create")
@click.option("--name", required=True, help="Environment name")
@click.option("--networking", default="unrestricted",
              type=click.Choice(["unrestricted", "none"]), show_default=True)
@click.option("--save-as", default=None, help="Alias to save in config (defaults to --name)")
@click.pass_context
def envs_create(ctx: click.Context, name: str, networking: str, save_as: str | None) -> None:
    """Create a cloud environment and save it to config."""
    api_key = ctx.obj.get("api_key") if ctx.obj else None
    client = store.get_client(api_key)

    net_config: dict
    if networking == "unrestricted":
        net_config = {"type": "unrestricted"}
    else:
        net_config = {"type": "none"}

    env = client.beta.environments.create(
        name=name,
        config={"type": "cloud", "networking": net_config},
    )

    alias = save_as or name
    config = store.load()
    config.envs[alias] = EnvRef(id=env.id, name=name, networking=networking)
    store.save(config)

    console.print(f"[green]Created environment[/green] [bold]{name}[/bold]")
    console.print(f"  ID:         {env.id}")
    console.print(f"  Networking: {networking}")
    console.print(f"  Saved as: '{alias}' in config")


@envs.command("list")
def envs_list() -> None:
    """List environments saved in config."""
    config = store.load()
    if not config.envs:
        console.print("[dim]No environments saved. Run: claude-parallel envs create[/dim]")
        return

    table = Table(title="Saved environments", show_header=True)
    table.add_column("Alias", style="bold")
    table.add_column("ID")
    table.add_column("Name")
    table.add_column("Networking")
    table.add_column("Default")

    for alias, ref in config.envs.items():
        is_default = "✓" if ref.id == config.default_env_id else ""
        table.add_row(alias, ref.id, ref.name, ref.networking, is_default)

    console.print(table)


@envs.command("show")
@click.argument("name_or_id")
def envs_show(name_or_id: str) -> None:
    """Show details of a saved environment."""
    config = store.load()
    env_id = store.resolve_env_id(name_or_id, config)
    ref = next((r for r in config.envs.values() if r.id == env_id), None)
    if ref:
        console.print(f"[bold]{ref.name}[/bold]  ({env_id})")
        console.print(f"  Networking: {ref.networking}")
    else:
        console.print(f"Environment ID: {env_id} (not in local config)")


@envs.command("set-default")
@click.argument("name_or_id")
def envs_set_default(name_or_id: str) -> None:
    """Set the default environment used by `run`."""
    config = store.load()
    env_id = store.resolve_env_id(name_or_id, config)
    config.default_env_id = env_id
    store.save(config)
    console.print(f"[green]Default environment set to:[/green] {env_id}")


@envs.command("delete")
@click.argument("name_or_id")
@click.confirmation_option(prompt="Remove this environment from config?")
def envs_delete(name_or_id: str) -> None:
    """Remove an environment alias from config."""
    config = store.load()
    if name_or_id in config.envs:
        del config.envs[name_or_id]
        store.save(config)
        console.print(f"[yellow]Removed[/yellow] environment alias '{name_or_id}' from config")
    else:
        console.print(f"[red]No alias '{name_or_id}' found in config[/red]")
