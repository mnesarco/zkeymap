# Copyright (c) 2025 Frank David Martínez Muñoz <mnesarco>
# SPDX-License-Identifier: MIT

# ruff: noqa: S101, PLR2004

"""
ZKeymap: Generator tests.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from zkeymap import keys  # noqa: F401
from zkeymap.api import env
from zkeymap.generators import zmk
from zkeymap.generators.zmk.private import bindings
from zkeymap.lang import HWKey, Layout, Row, layer
from zkeymap.private.data import BasicRegistry, LayerRegistry
from zkeymap.private.keymap import parse_keymap


@pytest.fixture(autouse=True)
def _empty_registries() -> Iterator[None]:
    """Isolate declarations. Aliases are kept because they load only once, at import."""
    proxies = [env.layers, env.combos, env.macros, env.morphs, env.dances]
    saved = [p._wrapped for p in proxies]  # noqa: SLF001
    for p, name in zip(proxies, ("layer", "combo", "macro", "morph", "dance"), strict=True):
        p.__itruediv__(LayerRegistry() if name == "layer" else BasicRegistry(prefix=name))
    yield
    for p, wrapped in zip(proxies, saved, strict=True):
        p.__itruediv__(wrapped)


def compiled(source: str) -> str:
    """Compile a keymap string to devicetree bindings."""
    return bindings(parse_keymap(source))


def test_bindings() -> None:
    """Main syntax forms compile to the documented output."""
    layer / "nav" / "a"
    assert compiled("a [⇧ a] [lshift ~]") == "&kp A &kp LS(A) &sk LSHIFT"
    assert compiled("{⎈ ⇧ / a}") == "&mt LC(LSHIFT) A"
    assert compiled("(nav) (nav a) (nav ~) (nav !) (nav /)") == (
        "&mo L_NAV &lt L_NAV A &sl L_NAV &to L_NAV &tog L_NAV"
    )
    assert compiled("<&caps_word> _____ xxxxx") == "&caps_word &trans &none"


def test_keymap_file(tmp_path: Path) -> None:
    """A keymap file contains the layer definitions and bindings."""
    layer / "def" / "a b"
    zmk.keymap(Layout() / Row(HWKey(), HWKey(x=1)), tmp_path / "t")
    text = (tmp_path / "t_keymap.dtsi").read_text()
    assert "#define L_DEF 0" in text
    assert "&kp A" in text
