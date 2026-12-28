# Copyright (c) 2025 Frank David Martínez Muñoz <mnesarco>
# SPDX-License-Identifier: MIT

# ruff: noqa: S101

"""
ZKeymap: Generator tests.
"""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from zkeymap import keys  # noqa: F401
from zkeymap.api import ParseError, env
from zkeymap.generators import zmk
from zkeymap.generators.qmk.private import key_to_qmk
from zkeymap.generators.svg.private import KeyCap, Options, display
from zkeymap.generators.zmk.private import bindings, combos, conditional_layers
from zkeymap.lang import (
    HWKey,
    Layout,
    Mirror,
    Repeat,
    Row,
    alias,
    combo,
    if_layers,
    layer,
    meta_macro,
    mod,
)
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


def test_layer_tap_keeps_modifiers() -> None:
    """Modifiers of the tapped key are not lost."""
    layer / "nav" / "a"
    assert compiled("(nav ⇧ a)") == "&lt L_NAV LS(A)"
    assert display(parse_keymap("(nav ⇧ a)")[0]).mods


def test_alias_modifiers_do_not_change_constants() -> None:
    """Combining modifiers on an alias leaves the shared constants alone."""
    alias / "test_both" / mod.LShift + mod.RShift
    alias / "test_plus" / "A" + mod.LShift
    assert list(mod.LShift) == ["lshift"]
    assert list(env.aliases.resolve("test_both").modifiers) == ["lshift", "rshift"]


def test_redeclared_layer_keeps_number() -> None:
    """Layer numbers stay unique when a layer is declared again."""
    layer / "one" / "a"
    layer / "two" / "a"
    layer / "one" / "b"
    layer / "three" / "a"
    assert [(name, ly.num) for name, ly in env.layers] == [("one", 0), ("two", 1), ("three", 2)]
    assert bindings(env.layers.resolve("one").behaviors) == "&kp B"


@pytest.mark.parametrize(("value", "expected"), [(True, True), (False, False), (None, False)])
def test_combo_slow_release(value: bool | None, expected: bool) -> None:  # noqa: FBT001
    """slow-release is written only when requested."""
    combo("a", key_positions=[0], slow_release=value)
    assert ("slow-release;" in combos()) is expected


@pytest.mark.parametrize("source", ["[a b]", "[⇧ a b]", "{a}", "{⇧ / a b}", "(nav a b)"])
def test_invalid_keys(source: str) -> None:
    """Anything but modifiers and one key is rejected."""
    with pytest.raises(ParseError, match="single key"):
        parse_keymap(source)


def test_undefined_layers() -> None:
    """Unknown layer names are reported wherever they are used."""
    layer / "nav" / "a"
    with pytest.raises(ValueError, match="'nope' is not defined"):
        compiled("(nope)")
    combo("a", key_positions=[0], layers=["nav", "nope"])
    with pytest.raises(ValueError, match="'nope' is not defined"):
        combos()
    layer / "cond" / if_layers("nav", "nope") / "a"
    with pytest.raises(ValueError, match="'nope' is not defined"):
        conditional_layers()


@pytest.mark.parametrize("source", ["a", "a b c", None])
def test_wrong_number_of_keys(source: str | None, tmp_path: Path) -> None:
    """A layer must match the layout, and the previous file survives the error."""
    declared = layer / "bad"
    if source:
        declared / source
    target = tmp_path / "t_keymap.dtsi"
    target.write_text("previous")
    with pytest.raises(ValueError, match=r"Layer 'bad': .* has 2 keys"):
        zmk.keymap(Layout() / Row(HWKey(), HWKey(x=1)), target)
    assert target.read_text() == "previous"


def test_meta_macro_without_before_after() -> None:
    """Both wrappers are optional."""
    macro = meta_macro(before=None, after=None)("a", name="plain")
    assert bindings(macro.bindings) == "&kp A"


def test_drawer_combo_without_layers(tmp_path: Path) -> None:
    """A combo that applies to all layers can be drawn."""
    pytest.importorskip("keymap_drawer")
    from zkeymap.generators import drawer  # noqa: PLC0415

    layer / "def" / "a b"
    combo("c", key_positions=[0, 1])
    drawer.svg(Layout() / Row(HWKey(), HWKey(x=1)), tmp_path / "t")
    assert (tmp_path / "t_drawer.svg").exists()


@pytest.mark.parametrize("pocket", [True, False])
def test_switch_hole_is_centered(pocket: bool) -> None:  # noqa: FBT001
    """The hole and its clearance share the center of the key."""
    layer / "def" / "a"
    ly = env.layers.resolve("def")
    key = (Layout() / Row(HWKey(w=1.5))).keys[0]
    cap = KeyCap(ly, ly.behaviors[0], key, Options(cherry_pocket=pocket, switch_clearance=True))
    svg = cap.switch_hole()
    rects = re.findall(r'\sx="(.+?)"\s+y="(.+?)"\s+width="(.+?)"\s+height="(.+?)"', svg)
    centers = [(float(x) + float(w) / 2, float(y) + float(h) / 2) for x, y, w, h in rects]
    if pocket:
        x, y = re.search(r"translate\((.+?), (.+?)\)", svg).groups()
        centers.append((float(x) + 7, float(y) + 7))  # the pocket path has a 14 mm body
    assert centers == [pytest.approx((cap.w / 2, cap.h / 2))] * 2


def test_transform_size_from_matrix(tmp_path: Path) -> None:
    """Rows and columns come from the matrix, not from the drawn rows."""
    row = Row(HWKey(matrix=(0, 0)), HWKey(x=1, matrix=(0, 1)), Mirror(x=6, row_offset=4))
    zmk.default_transform(Layout() / row, tmp_path / "t")
    text = (tmp_path / "t_transform.dtsi").read_text()
    assert "rows = <5>;" in text
    assert "columns = <2>;" in text


def test_transform_size_without_matrix(tmp_path: Path) -> None:
    """The drawn size is used when keys have no matrix position."""
    zmk.default_transform(Layout() / Row(HWKey(), HWKey(x=1)), tmp_path / "t")
    text = (tmp_path / "t_transform.dtsi").read_text()
    assert "rows = <1>;" in text
    assert "columns = <2>;" in text


def test_physical_layout_uses_integers(tmp_path: Path) -> None:
    """Devicetree cells are integers."""
    zmk.physical_layout(Layout() / Row(HWKey(x=-0.25, y=0.75, r=-10.5)), tmp_path / "t")
    cells = (tmp_path / "t_layout.dtsi").read_text().split("key_physical_attrs")[1].split(">")[0]
    assert cells.split() == ["100", "100", "(-25)", "75", "(-1050)", "0", "0"]


def test_repeat_keeps_size_and_rotation() -> None:
    """Repeated keys keep their shape, and rotate around their own center."""
    key = HWKey(x=1, w=2, h=1.5, r=10, rx=1, ry=0, matrix=(0, 0), gpio=3)
    copy = (Layout() / (Row(key), Repeat(n=1))).keys[1]
    assert (copy.x, copy.y, copy.w, copy.h) == (1, 1, 2, 1.5)
    assert (copy.r, copy.rx, copy.ry) == (10, 1, 1)
    assert copy.matrix == (1, 0)
    assert copy.gpio is None


def test_qmk_gpio_zero() -> None:
    """GPIO 0 is a valid pin."""
    assert key_to_qmk(HWKey(gpio=0))["gpio"] == 0
    assert "gpio" not in key_to_qmk(HWKey())
