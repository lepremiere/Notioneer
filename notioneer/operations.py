import requests
from typing import Any, Dict, List
from notioneer.api import NotionAPI
from notioneer.schema_utils import validate_entry, entry_to_properties
from notioneer.schemas import (
    get_database_id,
    get_default_icon,
    get_template_icon,
    get_filter,
    get_output_file,
)


def export_database(api: NotionAPI, entry_type: str, save: bool = True) -> list:
    """Fetch entries from a Notion database with full properties + blocks."""
    database_id = get_database_id(entry_type)
    filter_payload = get_filter(entry_type)
    output_file = get_output_file(entry_type)

    results = api.query_database(database_id, filter_payload)
    full_dump = []
    for r in results:
        page_id = r["id"]
        blocks = api.fetch_blocks(page_id)
        entry = {
            "page_id": page_id,
            "properties": r["properties"],
            "icon": r.get("icon"),
            "cover": r.get("cover"),
            "created_time": r.get("created_time"),
            "last_edited_time": r.get("last_edited_time"),
            "archived": r.get("archived"),
            "content_blocks": blocks,
        }
        full_dump.append(entry)

    if save:
        import os, json
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(full_dump, f, indent=2, ensure_ascii=False)
        print(f"✅ Exported {len(full_dump)} {entry_type}s to {output_file}")

    return full_dump


def create_entry(api: NotionAPI, entry_type: str, entry: Dict[str, Any], contract: Dict[str, Any]) -> str | None:
    """Insert a new entry into Notion (task, project, etc.).

    Returns:
        str: The created page_id if successful
        None: If creation failed
    """
    validate_entry(entry, contract, entry_type)
    properties = entry_to_properties(entry, contract)
    content_blocks: List[Dict[str, Any]] = entry.get("content_blocks", None)

    payload = {
        "parent": {"database_id": get_database_id(entry_type)},
        "properties": properties,
    }

    # Prioritize explicit icon, then template, then DB default
    if "icon" in entry:
        payload["icon"] = entry["icon"]
    else:
        template_icon = get_template_icon(entry_type)
        if template_icon:
            payload["icon"] = template_icon
        else:
            default_icon = get_default_icon(entry_type)
            if default_icon:
                payload["icon"] = default_icon

    if content_blocks:
        payload["children"] = content_blocks

    url = "https://api.notion.com/v1/pages"
    response = requests.post(url, headers=api.headers, json=payload)

    if response.ok:
        data = response.json()
        page_id = data["id"]
        print(f"✅ Created {entry_type} '{entry.get('Name', 'Untitled')}' → {page_id}")
        return page_id
    else:
        print(f"❌ Failed to create {entry_type} '{entry.get('Name', 'Untitled')}': {response.text}")
        return None


def update_entry(api: NotionAPI, entry: Dict[str, Any], contract: Dict[str, Any]) -> bool:
    """Update an existing entry in Notion (properties + block manipulations)."""
    page_id = entry.get("page_id")
    if not page_id:
        raise ValueError("Updates require a 'page_id' field")

    # validate provided properties (skip block manipulation keys)
    for k in entry.keys():
        if k in contract and k not in [
            "content_blocks", "append_blocks", "insert_blocks",
            "replace_blocks", "update_blocks", "delete_blocks"
        ]:
            validate_entry({k: entry[k]}, {k: contract[k]}, entry_type=None)

    # --- Relation resolution for temp_id support ---
    def _resolve_relations(val, spec):
        if spec.get("type") != "relation":
            return val
        items = val if isinstance(val, list) else [val]
        resolved = []
        for v in items:
            if isinstance(v, dict) and "id" in v:
                resolved.append({"id": v["id"]})
            elif isinstance(v, str):
                if len(v) > 30:  # looks like a Notion page_id
                    resolved.append({"id": v})
                else:
                    # keep temp_id string, resolved later in dump_entries Phase 2
                    resolved.append(v)
            else:
                raise TypeError("Relation items must be page_id strings, temp_id strings, or {id: ...} dicts")
        return resolved

    entry_resolved = {}
    for k, v in entry.items():
        if k in contract and contract[k].get("type") == "relation":
            entry_resolved[k] = _resolve_relations(v, contract[k])
        else:
            entry_resolved[k] = v

    properties = entry_to_properties(entry_resolved, contract)

    success = True

    # --- Property updates ---
    if properties:
        url = f"https://api.notion.com/v1/pages/{page_id}"
        payload = {"properties": properties}
        response = requests.patch(url, headers=api.headers, json=payload)
        if response.ok:
            print(f"✅ Updated properties for {page_id}")
        else:
            print(f"❌ Failed property update for {page_id}: {response.text}")
            success = False

    # --- Block manipulations ---
    if "append_blocks" in entry:
        block_url = f"https://api.notion.com/v1/blocks/{page_id}/children"
        res = requests.patch(block_url, headers=api.headers, json={"children": entry["append_blocks"]})
        if res.ok:
            print("✅ Appended blocks")
        else:
            print(f"❌ Append failed: {res.text}")
            success = False

    if "insert_blocks" in entry:
        for ins in entry["insert_blocks"]:
            after_id = ins["after"]
            children = ins["children"]
            block_url = f"https://api.notion.com/v1/blocks/{page_id}/children"
            res = requests.patch(block_url, headers=api.headers, json={"children": children, "after": after_id})
            if res.ok:
                print("✅ Inserted blocks")
            else:
                print(f"❌ Insert failed: {res.text}")
                success = False

    if "replace_blocks" in entry:
        fetch_url = f"https://api.notion.com/v1/blocks/{page_id}/children?page_size=100"
        current = requests.get(fetch_url, headers=api.headers).json().get("results", [])
        for b in current:
            requests.delete(f"https://api.notion.com/v1/blocks/{b['id']}", headers=api.headers)
        block_url = f"https://api.notion.com/v1/blocks/{page_id}/children"
        res = requests.patch(block_url, headers=api.headers, json={"children": entry["replace_blocks"]})
        if res.ok:
            print("✅ Replaced blocks")
        else:
            print(f"❌ Replace failed: {res.text}")
            success = False

    if "update_blocks" in entry:
        for ub in entry["update_blocks"]:
            bid = ub["block_id"]
            block = ub["block"]
            res = requests.patch(f"https://api.notion.com/v1/blocks/{bid}", headers=api.headers, json=block)
            if res.ok:
                print("✅ Updated block")
            else:
                print(f"❌ Block update failed: {res.text}")
                success = False

    if "delete_blocks" in entry:
        for bid in entry["delete_blocks"]:
            res = requests.delete(f"https://api.notion.com/v1/blocks/{bid}", headers=api.headers)
            if res.ok:
                print("✅ Deleted block")
            else:
                print(f"❌ Block delete failed: {res.text}")
                success = False

    return success
