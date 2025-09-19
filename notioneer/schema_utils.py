import json
from typing import Dict, Any
from datetime import datetime
from notioneer.schemas import get_required_fields


def load_contract(path: str) -> Dict[str, Any]:
    """Load a schema contract from JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_entry(entry: Dict[str, Any], contract: Dict[str, Any], entry_type: str) -> bool:
    """
    Validate an entry (task, project, etc.) against its schema.

    - If `page_id` present → treat as update (partial validation).
    - If missing → treat as new entry (full validation).
    - Block manipulation fields are validated lightly.
    """
    is_update = "page_id" in entry

    if is_update and not isinstance(entry["page_id"], str):
        raise TypeError("page_id must be a string for updates")
    
    # Check config-level required fields (only on create)
    if not is_update and entry_type:
        required_fields = get_required_fields(entry_type)
        for field in required_fields:
            if field not in entry:
                raise ValueError(f"Missing required field from config: {field}")

    # --- Contract-based validation ---
    for key, spec in contract.items():
        if key == "content_blocks":
            if key in entry and not isinstance(entry[key], list):
                raise TypeError("content_blocks must be a list of Notion block objects")
            continue

        # Required field check (for create only)
        if not is_update and spec.get("required") and key not in entry:
            raise ValueError(f"Missing required field: {key}")

        if key not in entry:
            continue

        value = entry[key]

        # Options check
        if "options" in spec:
            if isinstance(value, list):
                for v in value:
                    if v not in spec["options"]:
                        raise ValueError(
                            f"Invalid value '{v}' for {key}. Allowed: {spec['options']}"
                        )
            else:
                if value not in spec["options"]:
                    raise ValueError(
                        f"Invalid value '{value}' for {key}. Allowed: {spec['options']}"
                    )

        # Type checks
        expected_type = spec.get("type")
        if expected_type == "string" and not isinstance(value, str):
            raise TypeError(f"{key} must be a string")
        if expected_type == "number" and not isinstance(value, (int, float)):
            raise TypeError(f"{key} must be a number")
        if expected_type == "boolean" and not isinstance(value, bool):
            raise TypeError(f"{key} must be a boolean")
        if expected_type == "date":
            try:
                datetime.fromisoformat(value)
            except Exception:
                raise ValueError(f"{key} must be an ISO date string")
        if expected_type == "relation":
            items = value if isinstance(value, list) else [value]
            for v in items:
                if isinstance(v, dict):
                    if "id" not in v or not isinstance(v["id"], str):
                        raise TypeError(f"{key} relation dicts must contain string 'id'")
                elif not isinstance(v, str):
                    raise TypeError(f"{key} relation items must be strings or dicts with 'id'")

    # --- Block manipulation validation (updates only) ---
    if is_update:
        if "append_blocks" in entry and not isinstance(entry["append_blocks"], list):
            raise TypeError("append_blocks must be a list of Notion block objects")

        if "insert_blocks" in entry:
            if not isinstance(entry["insert_blocks"], list):
                raise TypeError("insert_blocks must be a list of insert objects")
            for ins in entry["insert_blocks"]:
                if "after" not in ins or "children" not in ins:
                    raise ValueError("insert_blocks must have 'after' and 'children'")
                if not isinstance(ins["children"], list):
                    raise TypeError("'children' in insert_blocks must be a list of Notion block objects")

        if "replace_blocks" in entry and not isinstance(entry["replace_blocks"], list):
            raise TypeError("replace_blocks must be a list of Notion block objects")

        if "update_blocks" in entry:
            if not isinstance(entry["update_blocks"], list):
                raise TypeError("update_blocks must be a list of update objects")
            for ub in entry["update_blocks"]:
                if "block_id" not in ub or "block" not in ub:
                    raise ValueError("update_blocks must have 'block_id' and 'block'")

        if "delete_blocks" in entry:
            if not isinstance(entry["delete_blocks"], list):
                raise TypeError("delete_blocks must be a list of block IDs")
            for bid in entry["delete_blocks"]:
                if not isinstance(bid, str):
                    raise TypeError("delete_blocks entries must be block_id strings")

    return True


def entry_to_properties(entry: Dict[str, Any], contract: Dict[str, Any]) -> Dict[str, Any]:
    """Convert an entry into Notion API properties using schema's notion_type."""
    props = {}

    for key, value in entry.items():
        if key in [
            "type", "page_id", "temp_id", "content_blocks",
            "append_blocks", "insert_blocks",
            "replace_blocks", "update_blocks",
            "delete_blocks", "icon"
        ]:
            continue
        if value is None:
            continue

        notion_type = contract[key].get("notion_type")

        if notion_type == "title":
            props[key] = {"title": [{"text": {"content": str(value)}}]}
        elif notion_type == "rich_text":
            props[key] = {"rich_text": [{"text": {"content": str(value)}}]}
        elif notion_type == "multi_select":
            props[key] = {"multi_select": [{"name": v} for v in value]}
        elif notion_type == "select":
            props[key] = {"select": {"name": value}}
        elif notion_type == "status":
            props[key] = {"status": {"name": value}}
        elif notion_type == "date":
            props[key] = {"date": {"start": value}}
        elif notion_type == "checkbox":
            props[key] = {"checkbox": bool(value)}
        elif notion_type == "number":
            props[key] = {"number": float(value)}
        elif notion_type == "relation":
            items = value if isinstance(value, list) else [value]
            rel = []
            for v in items:
                if isinstance(v, dict) and "id" in v and isinstance(v["id"], str):
                    rel.append({"id": v["id"]})
                elif isinstance(v, str):
                    rel.append({"id": v})
                else:
                    raise TypeError(f"{key} relation items must be page_id strings or {{'id': ...}} dicts")
            props[key] = {"relation": rel}
        elif notion_type == "url":
            props[key] = {"url": str(value)}
        elif notion_type == "email":
            props[key] = {"email": str(value)}
        elif notion_type == "phone_number":
            props[key] = {"phone_number": str(value)}
        else:
            raise ValueError(f"Unsupported notion_type '{notion_type}' for field '{key}'")

    return props
