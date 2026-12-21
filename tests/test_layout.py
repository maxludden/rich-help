"""Layout regressions: text can survive while the structure is scrambled.

`test_no_text_loss` only compares token streams, so a box flattened into one
paragraph or a list collapsed into a single entry still passes it. These
tests pin the structure instead.
"""

from __future__ import annotations

import pytest

from rich_help import format_help

from .conftest import SAMPLES


def render(name: str, width: int = 100) -> list[str]:
    raw = (SAMPLES / f"{name}.txt").read_text()
    return format_help(raw, width=width, color=False).splitlines()


class TestBoxes:
    """Help a framework already drew in a box is a grid, not prose."""

    def test_rich_cli_box_is_untouched(self) -> None:
        raw = (SAMPLES / "rich.txt").read_text().splitlines()
        start = next(i for i, ln in enumerate(raw) if ln.startswith("╭"))
        end = next(i for i, ln in enumerate(raw) if ln.startswith("╰"))
        out = render("rich")
        assert out[start : end + 1] == raw[start : end + 1]

    @pytest.mark.parametrize("width", [40, 100])
    def test_box_rows_never_merge(self, width: int) -> None:
        source = (SAMPLES / "rich.txt").read_text().splitlines()
        rows = [ln for ln in render("rich", width) if ln.startswith(("╭", "│", "╰"))]
        assert len(rows) == sum(ln.startswith(("╭", "│", "╰")) for ln in source)
        assert all(ln.count("│") <= 2 for ln in rows)

    def test_prose_after_box_is_still_prose(self) -> None:
        assert render("rich")[-1].startswith("♥ https://")


class TestOptionAlignment:
    """Long-only options sit under the long half of `-n, --no-cache`."""

    def test_uv_long_only_option_keeps_its_offset(self) -> None:
        out = render("uv")
        no_cache = next(ln for ln in out if "--no-cache" in ln)
        cache_dir = next(ln for ln in out if ln.lstrip().startswith("--cache-dir"))
        assert cache_dir.index("--cache-dir") == no_cache.index("--no-cache")

    def test_uv_descriptions_share_one_column(self) -> None:
        """Every entry in a hanging list describes from the same column."""
        out = render("uv")
        start = out.index("Global options:")
        body = out[start + 1 : out.index("", start)]
        desc = [ln for ln in body if not ln.lstrip().startswith("-")]
        assert len(desc) == 14
        assert len({len(ln) - len(ln.lstrip()) for ln in desc}) == 1

    def test_uv_global_options_are_separate_entries(self) -> None:
        """`-v` must not swallow the options that follow it as description."""
        body = render("uv")
        flags = [ln.split()[0] for ln in body if ln.startswith("      --")]
        assert {"--color", "--offline", "--no-config"} <= set(flags)
        assert all(ln.startswith("      ") for ln in body if "--offline" in ln)

    def test_curl_mixed_indents_form_one_list(self) -> None:
        """Short+long and long-only options share a single description column."""
        out = render("curl-all")
        rows = [ln for ln in out if ln.startswith((" -a,", "     --anyauth"))]
        cols = {ln.index("Pick") if "Pick" in ln else ln.index("Append") for ln in rows}
        assert len(cols) == 1


class TestTailscaleStyle:
    """Go-style help: an all-caps `USAGE` heading and `--flag value` terms."""

    def test_usage_heading_is_a_header_not_a_synopsis(self) -> None:
        out = render("tailscale")
        assert out[2] == "USAGE"
        assert out[3] == "  tailscale [flags] <subcommand> [command flags]"

    def test_bare_value_is_highlighted_as_placeholder(self) -> None:
        raw = "FLAGS\n  --socket value\n    \tpath to tailscaled socket\n"
        out = format_help(raw, theme="dark", width=80)
        assert "\x1b[3;38;2;224;175;104mvalue" in out
