try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich import box

    console = Console()
    USE_RICH = True
except ImportError:
    USE_RICH = False
    console = None

STEP_COLORS = {
    1: "bold cyan",
    2: "bold green",
    3: "bold yellow",
    4: "bold blue",
    5: "bold magenta",
    6: "bold red",
    7: "bold white",
}


def print_step(step: int, agent_name: str, description: str):
    if USE_RICH:
        color = STEP_COLORS.get(step, "bold white")
        title = Text(f"  STEP {step} | {agent_name}  ", style=color)
        console.print()
        console.print(Panel(title, subtitle=f"[dim]{description}[/dim]", box=box.DOUBLE_EDGE, expand=False))
        console.print()
    else:
        print(f"\n=== STEP {step}: {agent_name} ===")
        print(f"{description}\n")


def print_info(label: str, value: str, indent: int = 2):
    pad = " " * indent
    if USE_RICH:
        console.print(f"{pad}[bold]{label}:[/bold] {value}")
    else:
        print(f"{pad}{label}: {value}")


def print_success(message: str):
    msg = f"✅ {message}"
    console.print(f"\n[bold green]{msg}[/bold green]\n") if USE_RICH else print(msg)


def print_warning(message: str):
    msg = f"⚠️ {message}"
    console.print(f"\n[bold yellow]{msg}[/bold yellow]\n") if USE_RICH else print(msg)


def print_error(message: str):
    msg = f"❌ {message}"
    console.print(f"\n[bold red]{msg}[/bold red]\n") if USE_RICH else print(msg)


def clean_text(text: str) -> str:
    if not text:
        return ""
    return " ".join(str(text).split())


def truncate(text: str, max_chars: int = 1500) -> str:
    if not text:
        return ""
    text = str(text)
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "..."


def print_divider(char: str = "─", width: int = 60):
    line = char * width
    console.print(f"[dim]{line}[/dim]") if USE_RICH else print(line)