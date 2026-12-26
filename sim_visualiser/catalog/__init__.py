"""Catalog and option extraction utilities for OSTEP homework scripts."""

from sim_visualiser.catalog.option_parser import extract_script_options, inspect_script_structure
from sim_visualiser.catalog.registry import (
    CATEGORIES,
    SCRIPTS,
    get_all_catalog_entries,
    get_catalog_entry,
)

__all__ = [
    "CATEGORIES",
    "SCRIPTS",
    "extract_script_options",
    "get_all_catalog_entries",
    "get_catalog_entry",
    "inspect_script_structure",
]
