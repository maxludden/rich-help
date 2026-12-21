"""Rendering: blocks and man pages to a Rich console."""

from __future__ import annotations

import io
import re
import textwrap

from rich.console import Console, Group
from rich.text import Text

from .normalize import NLine, normalize
from .parse import ALLCAPS_RE, Block, Para, paragraphs, parse
from .theme import THEMES
from .tokens import styled

# `--socket value`: Go's flag package names the argument with a bare lowercase
# word, which the token regexes can't tell from prose.
BARE_VALUE_RE = re.compile(r"--[\w-]+ ([a-z][\w-]*)$")
BOX_CHARS_RE = re.compile("[\u2500-\u257f]+")


def wrap(text: str, width: int) -> list[str]:
    if width < 12:
        return [text]
    return textwrap.wrap(
        text,
        width=width,
        break_long_words=False,
        break_on_hyphens=False,  # never split `--dry-run`
    ) or [""]


class _Lines:
    """A stand-in for a console that collects each printed line as ``Text``.

    The renderers only ever print one ``Text`` per call (or nothing, for a
    blank line), so collecting those calls yields the document as a list of
    lines that can be printed later or embedded in another renderable.
    """

    def __init__(self) -> None:
        self.lines: list[Text] = []

    def print(self, text: Text | None = None) -> None:
        """Record one line; no argument records a blank line."""
        self.lines.append(text if text is not None else Text(""))


class Renderer:
    """Lay out parsed help blocks, one ``Text`` per output line."""

    def __init__(
        self, console: Console | _Lines, theme: dict[str, str], width: int, reflow: bool
    ):
        self.c = console
        self.t = theme
        self.w = width
        self.reflow = reflow

    def emit(self, blocks: list[Block]) -> None:
        prev_blank = True
        for b in blocks:
            if b.kind == "blank":
                if not prev_blank:
                    self.c.print()
                    prev_blank = True
                continue
            getattr(self, f"_{b.kind}")(b)
            prev_blank = False

    def _header(self, b: Block) -> None:
        text = b.lines[0].text.strip()
        self.c.print(Text(text, style=self.t.get("heading", "")))

    def _synopsis(self, b: Block) -> None:
        for ln in b.lines:
            self.c.print(styled(ln.text, self.t, spec=True))

    def _box(self, b: Block) -> None:
        """Pre-drawn boxes are grids: emit each row as-is, colour the contents."""
        for ln in b.lines:
            t = styled(ln.text, self.t, spec=True)
            for m in BOX_CHARS_RE.finditer(ln.text):
                t.stylize(self.t.get("punct", ""), m.start(), m.end())
            self.c.print(t)

    def _prose(self, b: Block) -> None:
        paras = paragraphs(b.lines, self.reflow)
        base = min((ln.indent for ln in b.lines if not ln.blank), default=0)
        pad = " " * base
        for p in paras:
            if p.verbatim:
                self.c.print(Text(pad + p.text, style=self.t.get("literal", "")))
                continue
            for row in wrap(p.text, self.w - base):
                self.c.print(styled(pad + row, self.t, spec=False))

    def _deflist(self, b: Block) -> None:
        indent = min(b.term_indent, 6) or 2
        longest = max(e.extra_indent + len(e.term) for e in b.entries)
        desc_col = indent + longest + 2

        # Fall back to hanging layout when the term column would squeeze
        # descriptions into a sliver, or when the source was already hanging.
        use_inline = b.inline and desc_col <= max(28, self.w * 3 // 5) and self.w - desc_col >= 28
        # One description column for the whole block, clear of the deepest
        # term, so flag and description never end up flush with each other.
        hang_col = indent + max(e.extra_indent for e in b.entries) + 4

        for e in b.entries:
            paras = paragraphs(e.desc, self.reflow)
            styled_term = styled(e.term, self.t, spec=True)
            if m := BARE_VALUE_RE.search(e.term):
                styled_term.stylize(self.t.get("placeholder", ""), m.start(1), m.end(1))
            term = Text(" " * (indent + e.extra_indent)) + styled_term

            if use_inline:
                rows = self._para_rows(paras, self.w - desc_col)
                if not rows:
                    self.c.print(term)
                    continue
                first, *rest = rows
                head = term.copy()
                head.append(" " * (desc_col - indent - e.extra_indent - len(e.term)))
                head.append_text(first)
                self.c.print(head)
                for r in rest:
                    if not r.plain:
                        self.c.print()
                        continue
                    line = Text(" " * desc_col)
                    line.append_text(r)
                    self.c.print(line)
            else:
                self.c.print(term)
                for r in self._para_rows(paras, self.w - hang_col):
                    if not r.plain:
                        self.c.print()
                        continue
                    line = Text(" " * hang_col)
                    line.append_text(r)
                    self.c.print(line)

    def _para_rows(self, paras: list[Para], width: int) -> list[Text]:
        rows: list[Text] = []
        for p in paras:
            if p.break_before:
                rows.append(Text(""))
            if p.verbatim:
                rows.append(Text(p.text, style=self.t.get("literal", "")))
                continue
            for row in wrap(p.text, width):
                rows.append(styled(row, self.t, spec=False))
        return rows


def render_man(lines: list[NLine], console: Console | _Lines, theme: dict[str, str]) -> None:
    """Man pages are already well laid out; preserve columns, add color.

    The overstrike spans decoded from nroff are authoritative, so they take
    priority and our token highlighting layers underneath them.
    """
    for ln in lines:
        if not ln.text.strip():
            console.print()
            continue
        if ALLCAPS_RE.match(ln.text) and ln.indent == 0:
            console.print(Text(ln.text, style=theme.get("heading", "")))
            continue
        t = styled(ln.text, theme, spec=True)
        # Overstrike carries structure only. Applying a themed *color* here
        # would override the token hues underneath (a bolded `--interactive`
        # would stop looking like a flag), so layer weight, not color.
        for start, end in ln.under:
            t.stylize("italic", start, end)
        for start, end in ln.bold:
            t.stylize("bold", start, end)
        console.print(t)


def help_lines(
    raw: str,
    *,
    theme: dict[str, str],
    width: int,
    reflow: bool = True,
) -> list[Text]:
    """Format help text into styled lines, one ``Text`` per output line.

    The single dispatch point between the two document types, shared by the
    CLI and the library API so they can never drift apart.
    """
    out = _Lines()
    lines, is_man = normalize(raw)
    if is_man:
        render_man(lines, out, theme)
    else:
        Renderer(out, theme, width, reflow).emit(parse(lines))
    return out.lines


def render_help(
    raw: str,
    *,
    theme: dict[str, str],
    width: int,
    reflow: bool = True,
) -> Group:
    """Format help text as a Rich renderable, for embedding in other output.

    ``theme`` maps token kinds to Rich style strings (see ``THEMES`` for the
    keys). Lines are laid out for ``width`` columns; print the group to a
    console at least that wide (with ``soft_wrap=True`` or ``crop=False`` if
    a synopsis or pre-drawn box may be wider) to keep every character.
    """
    return Group(*help_lines(raw, theme=theme, width=width, reflow=reflow))


def render_to(
    console: Console,
    raw: str,
    *,
    theme: dict[str, str],
    width: int,
    reflow: bool = True,
) -> None:
    """Render help text to an existing console."""
    for line in help_lines(raw, theme=theme, width=width, reflow=reflow):
        console.print(line)


def format_help(
    raw: str,
    *,
    theme: str = "dark",
    width: int = 100,
    reflow: bool = True,
    color: bool = True,
) -> str:
    """Format help text and return it as a string.

    The library entry point, and what the tests drive so they exercise the
    real render path in-process rather than shelling out to a script.
    """
    buf = io.StringIO()
    console = Console(
        file=buf,
        markup=False,
        highlight=False,
        soft_wrap=True,
        force_terminal=color or None,
        no_color=not color,
        color_system="truecolor" if color else None,
        width=width,
    )
    render_to(
        console,
        raw,
        theme=THEMES[theme] if color else {},
        width=width,
        reflow=reflow,
    )
    return buf.getvalue()
