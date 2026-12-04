"""Address normalization: street suffixes + unit designators.

The root README's exact examples: `St` -> `Street`, `Ave` -> `Avenue`,
`Ct` -> `Court`, `Apt` -> `Unit`. Whole-word, case-insensitive
replacement -- so "Main St" becomes "Main Street" without mangling a
street that happens to be named something else containing those letters.
"""

from __future__ import annotations

import re

_STREET_SUFFIXES = {
    "st": "Street",
    "ave": "Avenue",
    "ct": "Court",
    "rd": "Road",
    "dr": "Drive",
    "ln": "Lane",
    "blvd": "Boulevard",
}

_UNIT_DESIGNATORS = {
    "apt": "Unit",
}

_WORD_RE = re.compile(r"[A-Za-z]+")


def normalize_address(address: str) -> str:
    def replace(match: re.Match[str]) -> str:
        word = match.group(0)
        key = word.lower()
        return _STREET_SUFFIXES.get(key) or _UNIT_DESIGNATORS.get(key) or word

    return _WORD_RE.sub(replace, address)
