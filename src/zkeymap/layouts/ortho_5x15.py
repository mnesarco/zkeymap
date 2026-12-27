# Copyright (c) 2025 Frank David Martínez Muñoz <mnesarco>
# SPDX-License-Identifier: MIT

"""
Ortholinear 5x15, all keys 1u.
"""

from zkeymap.lang import HWKey, Layout, Repeat, Row

layout = Layout(
    name="ortho_5x15",
    display="Ortholinear 5x15",
)

layout / (
    Row(*(HWKey(x=col, matrix=(0, col)) for col in range(15))),
    Repeat(n=4),  # Repeat the previous row 4 times
)
