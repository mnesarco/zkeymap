# Known issues

Found at commit `ec93361` (v0.1.12) on 2026-12-27. Remove an entry when it is fixed.

## Reproduced

### Wrong output, no error

- **Layer-tap drops modifiers.** `(nav shift a)` emits `&lt L_NAV A`. The `LayerTapBx` case of `bindings()` in `generators/zmk/private.py` ignores `b.tap.mods`.
- **Combining modifiers on an alias changes the shared constant.** After `alias / "x" / mod.LShift + mod.RShift`, `mod.LShift` also contains RShift for the rest of the run. `AliasBuilder.__add__` in `private/lang.py` uses `+=`, which mutates in place.
- **`default_transform` sizes the matrix from the drawn rows and columns**, not from the matrix indices. A one-row layout with a key at `RC(4, 0)` gets `rows = <1>`.
- **Declaring a layer twice can duplicate a layer number.** `LayerRegistry.add` uses the registry size as the number.
- **Extra keys in a layer are ignored.** `Layout.apply` stops at the last physical key.
- **`Repeat` drops `w`, `h` and rotation** of the repeated keys.

### Crashes with unhelpful errors

- `[a b]` (two non-modifier keys): `AssertionError` at generation, because `resolve_kp` returns a parser `Raw` instead of a `CustomBx`.
- Reference to an undefined layer: `AttributeError` at generation.
- Too few keys in a layer: bare `StopIteration`.
- `meta_macro(before=None, ...)` or `after=None`: `TypeError`, although the signature allows `None`.
- Combo without `layers=`: the layer lookup that `drawer.svg` makes raises `TypeError`. Reproduced on the lookup only, since keymap-drawer was not installed.

### Documentation and tests

- The README does not mention that the drawer generator needs `pip install zkeymap[drawer]`. Without it the demo exits before writing the QMK file.
- Tests cover only basic key presses and layouts, not the generators.

## Seen in the code, not confirmed

- `physical_layout` writes decimals such as `75.0` in devicetree cells, which devicetree may reject. Not compiled with ZMK.
- `keys_la.py` maps `ĸ` to `RA(k)` with a lowercase `k`; every other keycode is uppercase.
- `key_to_qmk` omits `gpio` when it is `0`.
- `generators/svg/themes.py` has invalid colors: `c0c0c0` (light, missing `#`) and `##afc6e9` (dark).
