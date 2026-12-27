# Known issues

Remove an entry when it is fixed.

- The keymap-drawer generator does not show modifiers: `[⎈ home]` is drawn as `home`. The built-in SVG generator shows them.
- The SVG and drawer generators do not check the number of keys in a layer. `zmk.keymap` does.
- A `HoldTapBx` built through `zkeymap.api` compiles to `&ht`, which the user must define, and drops modifiers. The DSL never creates one.
