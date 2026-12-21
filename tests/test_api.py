"""Library API: `render_help` must match what the CLI prints."""

from __future__ import annotations

import io

import pytest
from rich.console import Console, Group
from rich.text import Text

from rich_help import THEMES, format_help, help_lines, render_help


def _print(renderable: Group, width: int) -> str:
    """Print with exactly the console settings `format_help` uses."""
    buf = io.StringIO()
    console = Console(
        file=buf,
        markup=False,
        highlight=False,
        soft_wrap=True,
        force_terminal=True,
        color_system="truecolor",
        width=width,
    )
    console.print(renderable)
    return buf.getvalue()


@pytest.mark.parametrize("theme", sorted(THEMES))
@pytest.mark.parametrize("width", [40, 100])
def test_render_help_matches_format_help(sample: str, theme: str, width: int) -> None:
    """Embedding the renderable gives byte-identical output to the CLI path."""
    group = render_help(sample, theme=THEMES[theme], width=width)
    assert _print(group, width) == format_help(sample, theme=theme, width=width)


def test_help_lines_are_text() -> None:
    lines = help_lines("usage: tool [-v]\n\n  -v   Be loud.\n", theme=THEMES["dark"], width=80)
    assert lines and all(isinstance(line, Text) for line in lines)
    assert lines[0].plain == "usage: tool [-v]"


def test_theme_styles_reach_the_spans() -> None:
    """Callers pass their own theme dict, and its styles are what get applied."""
    theme = {"longflag": "bold red"}
    lines = help_lines("  --verbose   Be loud.\n", theme=theme, width=80)
    styles = {str(span.style) for line in lines for span in line.spans}
    assert "bold red" in styles
