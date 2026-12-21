"""Export the live `--help` of real CLIs as SVG and plain text via rich-help.

    uv run scripts/export_help.py                     # tailscale, uv, rich, rich-gradient
    uv run scripts/export_help.py uv "uv run" git     # any command, quoted if it has a subcommand
    uv run scripts/export_help.py "gradient=uv run --project ../rich-gradient-cli gradient"
    uv run scripts/export_help.py --theme ansi --width 90 --out build/help

`NAME=COMMAND` sets the output name explicitly; useful when the command line
contains paths, or when the tool isn't on PATH (the pipx `rich-gradient` shim
points at a `rich_gradient.cli` that now lives in the separate
rich-gradient-cli project, whose script is `gradient`).

For each command this writes, into `--out/<name>/`:

    <name>.svg        rich-help rendering, exported with Rich's SVG exporter
    <name>.txt        the same rendering as plain text (no ANSI)
    <name>.raw.txt    the help exactly as the tool printed it, for comparison

Unlike generate_svgs.py (which renders frozen samples so README images stay
reproducible), this shells out to whatever is installed, so the output
reflects the local tool versions. A command that can't produce help is
reported and skipped rather than aborting the batch.
"""

from __future__ import annotations

import argparse
import io
import pathlib
import re
import sys

from generate_svgs import TOKYO_NIGHT  # sibling script; run from scripts/ or via path
from rich.console import Console

from rich_help.acquire import acquire
from rich_help.render import render_to
from rich_help.theme import THEMES

REPO_ROOT = pathlib.Path(__file__).parent.parent
DEFAULT_TARGETS = ["tailscale", "uv", "rich", "rich-gradient=gradient"]


def make_console(width: int, *, color: bool) -> Console:
    return Console(
        file=io.StringIO(),
        record=True,
        markup=False,
        highlight=False,
        soft_wrap=True,
        force_terminal=True,
        color_system="truecolor" if color else None,
        width=width,
    )


def export(raw: str, *, theme_name: str, width: int, title: str) -> tuple[str, str]:
    """Render `raw` once per output format; returns (svg, plain_text)."""
    theme = THEMES[theme_name]

    svg_console = make_console(width, color=True)
    render_to(svg_console, raw, theme=theme, width=width, reflow=True)
    svg = svg_console.export_svg(title=title, theme=TOKYO_NIGHT)

    # Plain text is rendered with an empty theme rather than stripped after
    # the fact, so it exercises the same path as `rich-help --plain`.
    txt_console = make_console(width, color=False)
    render_to(txt_console, raw, theme={}, width=width, reflow=True)
    return svg, txt_console.export_text(styles=False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "commands",
        nargs="*",
        help=f"commands to export, quote ones with subcommands (default: {' '.join(DEFAULT_TARGETS)})",
    )
    ap.add_argument("--theme", choices=sorted(THEMES), default="dark")
    ap.add_argument("--width", type=int, default=100, help="render width (default: 100)")
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=REPO_ROOT / "assets" / "help",
        help="output directory (default: assets/help)",
    )
    args = ap.parse_args()

    failures: list[str] = []
    for target in args.commands or DEFAULT_TARGETS:
        name, _, cmd = target.partition("=")
        if not cmd:
            name, cmd = "", name
        argv = cmd.split()
        # Paths and flags in argv can't be used as directory names, so an
        # explicit NAME= wins and the fallback is a sanitized join.
        name = re.sub(r"[^\w.-]+", "-", name or "-".join(argv)).strip("-")
        raw, found = acquire(argv)
        if not found:
            hint = raw.strip().splitlines()[-1] if raw.strip() else "no output"
            print(f"FAIL {name}: no usable help ({hint})", file=sys.stderr)
            failures.append(name)
            continue

        svg, text = export(raw, theme_name=args.theme, width=args.width, title=" ".join(argv))
        dest = args.out / name
        dest.mkdir(parents=True, exist_ok=True)
        (dest / f"{name}.svg").write_text(svg)
        (dest / f"{name}.txt").write_text(text)
        (dest / f"{name}.raw.txt").write_text(raw)
        print(f"ok   {name}: {len(raw.splitlines())} lines -> {dest}")

    if failures:
        print(f"\n{len(failures)} failed: {', '.join(failures)}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
