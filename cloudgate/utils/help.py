from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


def print_global_help(commands_info: dict, version: str = None) -> None:
    """Prints the global --help screen with all commands."""
    header_text = "[bold blue]Cloudgate CLI[/bold blue]"
    if version:
        header_text += f" [dim]v{version}[/dim]"

    console.print(
        Panel(
            (
                f"{header_text}\n"
                "Manage backups, lifecycle policies, AWS credentials, "
                "and temporary AWS credentials."
            ),
            border_style="blue",
            width=80,
        )
    )

    options_table = Table.grid(padding=(0, 1))
    options_table.add_column("Option", justify="left", style="cyan", no_wrap=True)
    options_table.add_column("Description", justify="left", style="white")
    options_table.add_row("--help", "Show this message and exit")
    options_table.add_row("--version", "Show application version")

    console.print(
        Panel(options_table, title="Options", border_style="bright_black", width=80)
    )

    commands_table = Table.grid(padding=(0, 1))
    commands_table.add_column("Command", style="green", no_wrap=True)
    commands_table.add_column("Description", style="white")

    for cmd, info in commands_info.items():
        commands_table.add_row(cmd, info["description"])

    console.print(
        Panel(commands_table, title="Commands", border_style="bright_black", width=80)
    )


def print_command_help(cmd: str, commands_info: dict) -> None:
    """Prints help for a specific command."""
    info = commands_info if isinstance(commands_info, dict) and "description" in commands_info else commands_info.get(cmd) if isinstance(commands_info, dict) else None
    
    if not info:
        console.print(f"[red]❌ No help available for unknown command '{cmd}'[/red]")
        return

    details_text = "\n".join(info.get("details", []))
    console.print(
        Panel(
            (
                f"[bold cyan]{cmd}[/bold cyan]: {info['description']}\n\n"
                f"[bold]Usage:[/bold] {info['usage']}\n\n"
                f"{details_text}"
            ),
            title=f"{cmd} Command Help",
            border_style="cyan",
            width=80,
        )
    )