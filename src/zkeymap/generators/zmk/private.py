# Copyright (c) 2025 Frank David Martínez Muñoz <mnesarco>
# SPDX-License-Identifier: MIT

"""
ZKeymap: ZMK Keymap Generators. Implementation details.
"""

from dataclasses import asdict
from itertools import chain, count
from pathlib import Path
from textwrap import dedent, indent

from zkeymap.api import (
    Alias,
    Behavior,
    CustomBx,
    HoldTapBx,
    HWKey,
    KeyPressBx,
    Layer,
    LayerActionBx,
    LayerTapBx,
    Layout,
    Modifiers,
    ModTapBx,
    MutedBx,
    TransparentBx,
    env,
    logger,
)
from zkeymap.generators.utils import (
    ascii_box,
    file_header_comment,
    file_tag,
    path_with_suffix,
    table_output,
)

MOD_VARIANTS = {
    "LS": "MOD_LSFT",
    "RS": "MOD_RSFT",
    "LC": "MOD_LCTL",
    "RC": "MOD_RCTL",
    "LA": "MOD_LALT",
    "RA": "MOD_RALT",
    "LG": "MOD_LGUI",
    "RG": "MOD_RGUI",
}

DEFAULT_TRANSFORM = """
    #ifndef {file_tag}
    #define {file_tag}

    #include <dt-bindings/zmk/matrix_transform.h>

    / {{
        // {description}
        {label}: {node} {{
            compatible = "zmk,matrix-transform";
            columns = <{cols}>;
            rows = <{rows}>;
            map = <{map}
            >;
        }};
    }};

    #endif /* {file_tag} */
    """

KEY_H = "//                       w    h       x       y     rot      rx      ry"
KEY = "<&key_physical_attrs {w: >4} {h: >4} {x: >7} {y: >7} {r: >7} {rx: >7} {ry: >7}>"

PHYSICAL_LAYOUT = """
    #ifndef {file_tag}
    #define {file_tag}

    #include <physical_layouts.dtsi>

    / {{
        {label}: {node} {{
            compatible = "zmk,physical-layout";
            display-name = "{display}";
            keys {keys}
                ;
        }};
    }};

    #endif /* {file_tag} */
    """


KEYMAP = """
    #ifndef {file_tag}
    #define {file_tag}

    {layer_defs}
    {macros}
    {morphs}
    {combos}
    {dances}
    {conditional_layers}

    / {{
        keymap {{
            compatible = "zmk,keymap";
            {layers}
        }};
    }};

    #endif /* {file_tag} */
    """

MACRO = """
    / {{
        macros {{
            {name}: {name} {{
                compatible = "zmk,behavior-macro";
                #binding-cells = <0>;
                bindings = {bindings};
                {wait_ms}
                {tap_ms}
            }};
        }};
    }};
    """


MORPH = """
    / {{
        behaviors {{
            {name}: {name} {{
                compatible = "zmk,behavior-mod-morph";
                #binding-cells = <0>;
                bindings = {bindings};
                mods = {mods};
                {keep}
            }};
        }};
    }};
    """


COMBO = """
    / {{
        combos {{
            compatible = "zmk,combos";
            {name} {{
                key-positions = <{positions}>;
                bindings = <{bindings}>;
                {require_prior_idle}
                {timeout}
                {slow_release}
                {layers}
            }};
        }};
    }};
    """

DANCE = """
    / {{
        behaviors {{
            {name}: {name} {{
                compatible = "zmk,behavior-tap-dance";
                #binding-cells = <0>;
                bindings = {bindings};
                {tapping_term}
            }};
        }};
    }};
    """

LAYER = """
    {header}
    {name} {{
        display-name = "{display}";
        {comment}
        bindings = <
        {bindings}
        >;
    }};
    """

COND_LAYERS = """
    / {{
        conditional_layers {{
            compatible = "zmk,conditional-layers";
            {name} {{
                if-layers = <{source}>;
                then-layer = <{target}>;
            }};
        }};
    }};
    """

def keymap(layout: Layout, filename: str | Path) -> None:
    """Generate keymap file."""
    filename = path_with_suffix(filename, "_keymap.dtsi")
    # Render before opening, so that an invalid keymap does not truncate an existing file.
    content = dedent(
        KEYMAP.format(
            file_tag=file_tag(filename),
            layer_defs=layer_defs(),
            macros=macros(),
            morphs=morphs(),
            combos=combos(),
            dances=tap_dances(),
            layers=render_layers(layout),
            conditional_layers=conditional_layers(),
        ),
    )
    with filename.open("w") as out:
        out.write(file_header_comment())
        out.write(content)


def layer_macro_id(layer: Layer) -> str:
    """Return C/C++ Macro name for the layer."""
    return f"L_{layer.name.upper()}"


def layer_defs() -> str:
    """Return macro definitions for all layers."""
    defs = []
    for _, layer in env.layers:
        defs.append(f"\n#define {layer_macro_id(layer)} {layer.num}")
    return indent("".join(defs), " " * 4)


def conditional_layers() -> str:
    """
    Return conditional layers devicetree node.

    A conditional layer is a layer that is only active when the layers
    specified in the `if-layers` field are active.
    """
    defs = []
    num = count()
    for _, layer in env.layers:
        if layer.if_layers:
            sources = [layer_macro_id(i) for i in env.layers.resolve_iter(layer.if_layers)]
            if len(sources) < 2:
                logger.warning("Layer %s has less than 2 if-layers", layer.name)
            defs.append(
                COND_LAYERS.format(
                    name=f"{layer.name}_cond{next(num)}",
                    source=" ".join(sources),
                    target=layer_macro_id(layer),
                ),
            )
    return "\n".join(defs)

def macros() -> str:
    """Return all macros devicetree."""
    from zkeymap.private.oracle import macros

    items = []
    for name, macro in macros:
        wait_ms = "" if macro.wait_ms is None else f"wait-ms = <{macro.wait_ms}>;"
        tap_ms = "" if macro.tap_ms is None else f"tap-ms = <{macro.tap_ms}>;"
        items.append(
            MACRO.format(
                name=name,
                wait_ms=wait_ms,
                tap_ms=tap_ms,
                bindings=f"<{bindings(macro.bindings)}>",
            ),
        )
    return "\n".join(items)


def morphs() -> str:
    """Return all mod-morphs devicetree."""
    from zkeymap.private.oracle import morphs

    items = []
    for name, morph in morphs:
        keep = "" if morph.keep is None else f"keep-mods = <{mod_union_expression(morph.keep)}>;"
        items.append(
            MORPH.format(
                name=name,
                keep=keep,
                bindings=f"<{bindings([morph.low])}>, <{bindings([morph.high])}>",
                mods=f"<{mod_union_expression(morph.mods)}>",
            ),
        )
    return "\n".join(items)


def combos() -> str:
    """Return all combos devicetree."""
    from zkeymap.private.oracle import combos, layers

    items = []
    for name, combo in combos:
        timeout = "" if combo.timeout_ms is None else f"timeout-ms = <{combo.timeout_ms}>;"
        slow_release = "slow-release;" if combo.slow_release else ""
        require_prior_idle = ""
        if combo.require_prior_idle_ms is not None:
            require_prior_idle = f"require-prior-idle-ms = <{combo.require_prior_idle_ms}>;"
        if_layers = ""
        if combo.layers:
            nums = [str(ly.num) for ly in layers.resolve_iter(combo.layers)]
            if_layers = "layers = <" + (" ".join(sorted(nums))) + ">;"
        positions = " ".join(map(str, sorted(combo.key_positions)))
        items.append(
            COMBO.format(
                name=name,
                positions=positions,
                timeout=timeout,
                require_prior_idle=require_prior_idle,
                bindings=bindings([combo.bindings]),
                layers=if_layers,
                slow_release=slow_release,
            ),
        )
    return "\n".join(items)


def tap_dances() -> str:
    """Return all tap dances devicetree."""
    from zkeymap.private.oracle import dances

    items = []
    for name, dance in dances:
        tapping_term = "" if dance.tapping_term_ms is None else f"tapping-term-ms = <{dance.tapping_term_ms}>;"
        bindings_ = ", ".join(f"<{bindings([b])}>" for b in dance.bindings)
        items.append(
            DANCE.format(
                name=name,
                tapping_term=tapping_term,
                bindings=bindings_,
            ),
        )
    return "\n".join(items)


def resolve(value: str | Alias) -> str:
    """Return the actual output value from an alias or literal."""
    match value:
        case str():
            return value
        case Alias():
            return value.resolved()
        case _:
            msg = "This should never happen"
            raise AssertionError(msg)


def bindings(behaviors: list[Behavior]) -> str:  # noqa: C901, PLR0912
    """Translate model bindings to actual zmk devicetree syntax."""
    data = []
    for b in behaviors:
        match b:
            case KeyPressBx():
                data.append(mod_fn(b.mods, resolve(b.value), "&sk" if b.sticky else "&kp"))
            case CustomBx():
                data.append(b.raw)
            case MutedBx():
                data.append("&none")
            case TransparentBx():
                data.append("&trans")
            case ModTapBx():
                hold = mod_fn(b.hold.mods, resolve(b.hold.value), "")
                tap = mod_fn(b.tap.mods, resolve(b.tap.value), "")
                data.append(f"&mt {hold} {tap}")
            case HoldTapBx():
                data.append(f"&ht {resolve(b.hold.value)} {resolve(b.tap.value)}")
            case LayerTapBx():
                layer = layer_macro_id(env.layers.resolve(b.layer))
                tap = mod_fn(b.tap.mods, resolve(b.tap.value), "")
                data.append(f"&lt {layer} {tap}")
            case LayerActionBx():
                layer = layer_macro_id(env.layers.resolve(b.layer))
                if b.toggle:
                    data.append(f"&tog {layer}")
                elif b.absolute:
                    data.append(f"&to {layer}")
                elif b.sticky:
                    data.append(f"&sl {layer}")
                else:
                    data.append(f"&mo {layer}")
            case _:
                msg = "This case should never happen"
                raise AssertionError(msg)
    return " ".join(data)


def mod_fn(mods: Modifiers, kp: str, behavior: str) -> str:
    """Apply modifiers as functions to the `kp` and prefix the behavior if required."""
    stack = []
    if mods:
        stack = [mod[0:2].upper() + "(" for mod in mods]
    data = ("".join(stack) + kp + (")" * len(stack))).strip()

    if data.startswith("&") or not behavior:
        return data

    return f"{behavior} {data}"


def mod_union_expression(mods: Modifiers) -> str:
    """
    Combine modifier names into a single string expression.

    This function takes a `Modifiers` object and translates each modifier into
    its corresponding variant name using the `MOD_VARIANTS` dictionary. It then
    combines these variant names into a single string expression separated by
    the '|' character, enclosed in parentheses.

    :param mods: A `Modifiers` instance containing the modifiers to be combined.
    :return: A string expression representing the combined modifier variants.
    """
    names = (MOD_VARIANTS.get(m[0:2].upper()) for m in mods)
    return f"({'|'.join(names)})"


def render_layers(layout: Layout) -> str:
    """Render all defined layers to devicetree."""
    all_layers = []
    for _name, layer in env.layers:
        try:
            table = layout.apply(layer.behaviors or [])
        except ValueError as e:
            msg = f"Layer '{layer.name}': {e}"
            raise ValueError(msg) from e
        table_str = table_output(
            table,
            render=lambda b, *_: bindings([b]),
            just=str.ljust,
            indent=12,
            sep="  ",
        )
        all_layers.append(
            dedent(
                LAYER.format(
                    name=layer.name,
                    display=layer.display,
                    bindings=table_str.content,
                    comment=ascii_box(layer.source, 8),
                    header=ascii_box(f"Layer: {layer.name}: num={layer.num}, display={layer.display}", 4),
                ),
            ),
        )
    return indent("\n\n".join(all_layers), " " * 12)


def to_centi_units(d: dict) -> dict:
    """Transform values to centi-units."""
    for k, v in d.items():
        match v:
            case None:
                d[k] = 0
            case int() | float():
                if v >= 0:
                    d[k] = round(v * 100)
                else:
                    d[k] = f"({round(v * 100)})"
            case _:
                pass
    return d


def physical_layout(layout: Layout, filename: str | Path) -> None:
    """Generate physical layout file in devicetree."""
    filename = path_with_suffix(filename, "_layout.dtsi")
    with filename.open("w") as out:
        out.write(file_header_comment())
        keys = (KEY.format(**to_centi_units(asdict(k))) for k in chain.from_iterable(layout.rows))
        keys_fmt = "\n= " + ("\n, ".join(keys))
        out.write(
            dedent(
                PHYSICAL_LAYOUT.format(
                    file_tag=file_tag(filename),
                    label=layout.name,
                    node=layout.name,
                    display=layout.display,
                    keys=KEY_H + indent(keys_fmt, " " * 16),
                ),
            ),
        )


def rc(key: HWKey, row: int, col: int) -> str:
    """Return RC macro cell for the key."""
    if key.matrix:
        return f"RC({key.matrix[0]}, {key.matrix[1]})"
    return f"RC({row},{col})"


def default_transform(
    layout: Layout,
    filename: str | Path,
    *,
    name: str | None = None,
) -> None:
    """Generate default transform for the layout in devicetree."""
    filename = path_with_suffix(filename, "_transform.dtsi")
    with filename.open("w") as out:
        out.write(file_header_comment())
        table = table_output(layout.rows, render=rc, indent=12)
        rows, cols = table.rows, table.columns
        matrix = [k.matrix for k in layout.keys]
        if matrix and all(matrix):
            rows = max(r for r, _ in matrix) + 1
            cols = max(c for _, c in matrix) + 1
        out.write(
            dedent(
                DEFAULT_TRANSFORM.format(
                    file_tag=file_tag(filename),
                    label= name or f"{layout.name}_transform",
                    node= name or f"{layout.name}_transform",
                    description=layout.display,
                    cols=cols,
                    rows=rows,
                    map=table.content,
                ),
            ),
        )
