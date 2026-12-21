![rich-help logo](https://raw.githubusercontent.com/maxludden/rich-help/v0.1.0/assets/svg/rich-help.svg)

# `rich-help`

Format and colorize command help pages.

```bash
rich-help curl                 # wrapper: runs `curl --help`
rich-help git commit           # runs `git commit --help`
mytool --help | rich-help      # filter mode
```

Install it as a tool with [`uv`](https://docs.astral.sh/uv/) and it is on your
`PATH` everywhere:

```bash
uv tool install rich-help      # or, from a checkout: uv tool install .
```

Without installing, `uv run rich-help curl` works from a checkout.

## What it actually does

Colorizing is the easy half. The useful half is **repairing layout**: most
tools hard-wrap their help at whatever width the author had, so on a wide
terminal you read an 80-column column, and on a narrow one you get output
like this (real `pip --help`):

```shell
  check    Verify installed packages have compatible dependencies.
```

`rich-help` rejoins those wrapped continuations into paragraphs and re-wraps
them to *your* width.

## Design: two tiers

1. Classify each **block** — synopsis, section header, definition list,
   prose, indented example. Only blocks classified with confidence get
   re-laid-out.
2. Anything unclassified is emitted **verbatim** with token-level recolor.

Worst case is therefore "plain help with some color", never lost text.

Blocks deliberately left alone:

- **Synopsis** (`usage: ssh [-46Aa...]`) — the continuation alignment is
  meaningful, so it is reproduced byte-identically.
- **Indented examples** inside descriptions.
- **Man pages.** `git commit --help` renders through `man`, which marks bold
  as `X\bX` and italic as `_\bX` overstrike. That is an authoritative style
  signal, so man-style input takes a separate path: columns preserved,
  overstrike decoded to real bold/italic, color layered underneath.

## Options

| flag | effect |
| :--- | :--- |
| `--theme dark\|ansi\|mono` | `dark` = truecolor<br>`ansi` = named colors, inherits your terminal palette (works on light backgrounds)<br>`mono` = bold/dim only |
| `--width N` | output width (default: terminal, capped at 100) |
| `--no-reflow` | keep the original line breaks |
| `--plain` / `NO_COLOR=1` | no color |
| `--force-color` | colorize even when piped |
| `--pager` | page the output |

## Library use

`format_help()` returns the formatted page as a string. To embed it in other
Rich output (a panel, a gradient, an export), `render_help()` returns a Rich
`Group`, one `Text` per line, styled with whatever theme dict you pass:

```python
from rich.console import Console
from rich_help import THEMES, render_help

console = Console(soft_wrap=True)
console.print(render_help(raw_help_text, theme=THEMES["ansi"], width=console.width))
```

A theme maps token kinds (`heading`, `term`, `longflag`, `shortflag`,
`placeholder`, `metavar`, `literal`, `punct`, `desc`, `default`, `env`,
`url`, `prose`) to Rich style strings. `help_lines()` gives the same lines as
a plain `list[Text]`.

## Verifying changes

Two test modules are the guard rails:

- `tests/test_no_text_loss.py` strips ANSI from the output of every sample and
  compares the whitespace-normalized **token stream** against the input — they
  must be identical modulo re-wrapping. It runs the whole corpus across a flag
  matrix (widths 200/40/20, `--no-reflow`, all three themes, `--plain`),
  because the escape hatches and extreme widths take different code paths than
  the happy path.
- `tests/test_layout.py` pins *structure*, which a token check cannot see: a
  pre-drawn box must come out byte-identical, and long-only options must keep
  their offset and share one description column.

```bash
uv run pytest
```

The token check catches the failure mode that really hurts: silently eaten
text. It found several genuine bugs, including Rich cropping at the console
width despite `crop=False` (only `soft_wrap=True` disables that), and
description continuations being mistaken for indented examples and
overflowing. The layout check exists because that guard passes when a box is
flattened into a paragraph.

Add samples freely — any `tests/samples/*.txt` is picked up. Collect one with:

```bash
sometool --help > tests/samples/sometool.txt 2>&1
```

To see how real, installed tools render, `uv run scripts/export_help.py`
exports `tailscale`, `uv`, `rich` and `rich-gradient` to SVG and plain text
under `assets/help/`.

## Known limits

- A line containing **both** tabs and overstrike drops its overstrike spans
  (expanding tabs would invalidate the offsets). These do not co-occur in
  practice; token highlighting still applies.
- Text already drawn in a box (`╭─ Options ─╮`, as Rich and Typer print) is
  passed through untouched rather than re-wrapped.
- Definition lists are detected by consistent term indentation. Help text
  that indents inconsistently falls back to verbatim prose.
- `--theme dark` assumes a dark background; use `--theme ansi` otherwise.
- Wrapper mode runs the real executable, so **shell aliases and functions are
  not visible to it**. If `grep` is aliased to `ugrep` in your shell,
  `rich-help grep` documents `/usr/bin/grep`. Pipe instead when that matters:
  `grep --help 2>&1 | rich-help`.
