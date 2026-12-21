# Changelog

## 0.1.0 - 2026-12-21

First release.

- `rich-help CMD` runs `CMD --help` and formats it; `... | rich-help` formats piped help.
- Re-wraps hard-wrapped definition lists and prose to the terminal width; keeps
  synopses, indented examples, pre-drawn boxes and man pages laid out as they were.
- `dark`, `ansi` and `mono` themes; `--width`, `--no-reflow`, `--plain`,
  `--force-color`, `--pager`.
- Library API: `format_help()` returns a string; `render_help()` returns a Rich
  renderable and `help_lines()` a `list[Text]`, for embedding in other output.
