"""Source modules for scripts/law_import.py: one module per official publisher.

Each module defines  fetch_parse(m: dict) -> (tree, src, raw, effects)  and may use the
helpers in law_import (fetch, clean, node, slug). See scripts/law_import.py.
"""
