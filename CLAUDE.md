# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

zkeymap is a Python DSL (published on PyPI) that generates ZMK keyboard firmware files: devicetree keymaps, matrix transforms and physical layouts, plus SVG and QMK `info.json`. The README documents the DSL syntax and what each form compiles to. Known defects are listed in `docs/known-issues.md`; check it before working on parsing, layouts or generators.

Design intent: text-based keymaps instead of graphical editors, with less syntax than devicetree. Unicode aliases are optional, and users can override every alias.

## Commands

```bash
uv sync                          # dev environment; add --extra drawer for keymap-drawer
uv run pytest                    # all tests
uv run pytest src/zkeymap/tests/test_layout.py::test_mirror   # single test
ruff check src                   # select = ALL, line length 100; existing code already has findings
uv build                         # wheel and sdist into dist/
uv run python -m zkeymap.demo.splitkb   # end-to-end demo, exercises every generator
```

The demo writes `splitkb_*` files to the current directory (gitignored at the repo root). Without the `drawer` extra it exits at the keymap-drawer step, before writing the QMK file. The tests cover the devicetree generators only in part and the SVG ones barely, so compare the demo output before and after changing a generator.

## Architecture

```
layer string -> private/parser.py -> private/keymap.py -> Behavior objects -> registries -> generators/*
                (Lark, Expr)         (alias lookup)       (private/behavior.py) (private/oracle.py)
```

- **Two-stage parsing**: the `keymap` rule in `private/grammars.py` only finds bracketed blocks. `KeymapParser` then re-parses each block's content with its own start rule (`kp_content`, `ht_content`, `lt_content`).
- **DSL keywords** (`private/lang.py`): `alias / name / value` and `layer / name / ...` are `__truediv__` chains that dispatch on the type of the right operand. Each declaration registers itself as a side effect; importing `zkeymap.keys` or `zkeymap.keys_la` is what loads the aliases.
- **Global state**: the registries in `private/oracle.py` are `Proxy` objects. Replace one in place, e.g. in a test, with `aliases /= AliasRegistry()`.
- **Binding times differ**: aliases are resolved when a layer, macro or combo string is parsed, so they must be declared or overridden before use; re-declaring one does not affect strings already parsed. Layer names are resolved when a generator runs, so forward references work.
- **Unknown names are not errors**: they log a warning and pass through as firmware literals.
- **Layouts** (`private/layout.py`): a layer maps to physical keys purely by order. Line breaks and spacing in layer strings are cosmetic.

## Conventions

- `zkeymap.private` is implementation detail. User keymaps import from `zkeymap.lang`; extensions use `zkeymap.api`, `zkeymap.generators` and `zkeymap.layouts`. New public names must be re-exported there.
- Each generator package exposes its public functions from `__init__.py` and implements them in `private.py`.
- A new behavior type needs changes in: `grammars.py`, `parser.py`, `behavior.py`, the `dispatcher` in `keymap.py`, the exports in `api/__init__.py`, `bindings()` in `generators/zmk/private.py`, and `display()` in `generators/svg/private.py` (also used by the drawer generator).
