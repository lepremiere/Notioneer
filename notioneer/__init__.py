"""
Notioneer - A schema-driven bridge between LLMs and Notion.

This package provides:
- API client for Notion (`NotionAPI`)
- Operations for creating, updating, and exporting database entries
- Schema utilities for validation and property conversion
- Schema management functions for generating and loading contracts
"""

from .api import NotionAPI
from .operations import create_entry, update_entry, export_database
from .schema_utils import validate_entry, entry_to_properties
from .schemas import (
    get_schema,
    get_database_id,
    get_filter,
    get_output_file,
    get_default_icon,
    get_template_icon,
    get_notion_token,
    get_required_fields,
    generate_schemas
)

__all__ = [
    "NotionAPI",
    "create_entry",
    "update_entry",
    "export_database",
    "validate_entry",
    "entry_to_properties",
    "get_schema",
    "get_database_id",
    "get_filter",
    "get_output_file",
    "get_default_icon",
    "get_template_icon",
    "get_notion_token",
    "get_required_fields",
    "generate_schemas"
]

__version__ = "0.1.0"
