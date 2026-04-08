from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from claude_parallel.io.config_store import ConfigStore

console = Console()
store = ConfigStore()

_SETTABLE_KEYS = {
    "default_agent_id",
    "default_env_id",
    "default_concurrency",
    "default_output_dir",
    "api_key",
}


@click.group("config")
def config_group() -> None:
    """View and edit claude-parallel configuration."""


@config_group.command("show")
def config_show() -> None:
    """Print current configuration."""
    config = store.load()
    table = Table(title="Configuration", show_header=True)
    table.add_column("Key", style="bold")
    table.add_column("Value")

    table.add_row("default_agent_id", config.default_agent_id or "[dim]-[/dim]")
    table.add_row("default_env_id", config.default_env_id or "[dim]-[/dim]")
    table.add_row("default_concurrency", str(config.default_concurrency))
    table.add_row("default_output_dir", config.default_output_dir)
    table.add_row("api_key", "****" if config.api_key else "[dim](from env)[/dim]")

    console.print(table)


@config_group.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """Set a configuration value."""
    if key not in _SETTABLE_KEYS:
        raise click.BadParameter(
            f"Unknown key '{key}'. Valid keys: {', '.join(sorted(_SETTABLE_KEYS))}"
        )
    config = store.load()
    if key == "default_concurrency":
        setattr(config, key, int(value))
    else:
        setattr(config, key, value)
    store.save(config)
    display_val = "****" if key == "api_key" else value
    console.print(f"[green]Set[/green] {key} = {display_val}")


@config_group.command("unset")
@click.argument("key")
def config_unset(key: str) -> None:
    """Clear a configuration value."""
    if key not in _SETTABLE_KEYS:
        raise click.BadParameter(
            f"Unknown key '{key}'. Valid keys: {', '.join(sorted(_SETTABLE_KEYS))}"
        )
    config = store.load()
    if key == "default_concurrency":
        config.default_concurrency = 5
    elif key == "default_output_dir":
        config.default_output_dir = "./results"
    else:
        setattr(config, key, None)
    store.save(config)
    console.print(f"[yellow]Unset[/yellow] {key}")
