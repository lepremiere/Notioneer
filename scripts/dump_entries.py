import json
import sys
import os

from notioneer.api import NotionAPI
from notioneer.schemas import get_schema, get_notion_token, DATABASES, SCHEMA_DIR
from notioneer.operations import create_entry, update_entry
from notioneer.schema_utils import validate_entry


def resolve_relations(entry, contract, temp_map):
    """Replace temp_id references in relation fields with actual Notion page_ids."""
    updated = {}
    for key, spec in contract.items():
        if spec.get("type") != "relation":
            continue
        if key not in entry:
            continue

        values = entry[key]
        if not isinstance(values, list):
            values = [values]

        resolved_values = []
        changed = False
        for v in values:
            if isinstance(v, str) and v in temp_map:  # replace temp_id
                resolved_values.append({"id": temp_map[v]})
                changed = True
            elif isinstance(v, str) and len(v) > 30:  # looks like a Notion ID
                resolved_values.append({"id": v})
            else:
                resolved_values.append(v)

        if changed:
            updated[key] = resolved_values

    return updated


if __name__ == "__main__":
    # Usage: python dump_entries.py [dump_file]
    dump_file = sys.argv[1] if len(sys.argv) >= 2 else "dump.json"

    if not os.path.exists(dump_file):
        print(f"❌ Dump file not found: {dump_file}")
        sys.exit(1)

    os.makedirs(SCHEMA_DIR, exist_ok=True)

    token = get_notion_token()
    api = NotionAPI(token)

    with open(dump_file, "r", encoding="utf-8") as f:
        entries = json.load(f)

    if not isinstance(entries, list):
        raise ValueError(f"{dump_file} must contain a list of entry objects.")

    # --- Preflight checks ---
    temp_ids = [e["temp_id"] for e in entries if isinstance(e, dict) and "temp_id" in e]
    dups = {t for t in temp_ids if temp_ids.count(t) > 1}
    if dups:
        raise ValueError(f"Duplicate temp_id(s) found: {sorted(dups)}")

    from notioneer.schemas import get_schema
    temp_set = set(temp_ids)
    for e in entries:
        et = e.get("type")
        if not et:
            continue
        schema = get_schema(et)
        for k, spec in schema.items():
            if spec.get("type") != "relation" or k not in e:
                continue
            vals = e[k] if isinstance(e[k], list) else [e[k]]
            for v in vals:
                if isinstance(v, str) and v not in temp_set:
                    if len(v) < 30:  # Notion IDs are UUID-like
                        raise ValueError(f"Unknown temp_id '{v}' referenced in relation '{k}' of type '{et}'")

    created, updated, failed = 0, 0, 0
    temp_map = {}  # maps temp_id -> page_id
    pending_relations = []  # entries needing relation resolution (new + update)

    # --- Phase 1: create/update entries ---
    for idx, entry in enumerate(entries, start=1):
        try:
            entry_type = entry.get("type")
            if not entry_type:
                raise ValueError("Missing required field: 'type'")
            if entry_type not in DATABASES:
                raise ValueError(f"Unknown type '{entry_type}'. Must be one of: {list(DATABASES.keys())}")

            contract = get_schema(entry_type)
            temp_id = entry.get("temp_id")

            if "page_id" in entry:
                ok = update_entry(api, entry, contract)
                if ok:
                    updated += 1
                else:
                    failed += 1
            else:
                stripped_entry = {
                    k: v for k, v in entry.items()
                    if k not in contract or contract[k].get("type") != "relation"
                }
                page_id = create_entry(api, entry_type, stripped_entry, contract)
                if page_id:
                    created += 1
                    entry["page_id"] = page_id
                    if temp_id:
                        temp_map[temp_id] = page_id
                else:
                    failed += 1

            # Keep for Phase 2 if it has any relations (including updates with temp_id refs)
            if any(contract.get(k, {}).get("type") == "relation" for k in entry):
                pending_relations.append((entry_type, entry))

        except Exception as e:
            print(f"⚠️ Entry #{idx} skipped: {e}")
            failed += 1

    # --- Phase 2: resolve relations ---
    for entry_type, entry in pending_relations:
        try:
            contract = get_schema(entry_type)
            updates = resolve_relations(entry, contract, temp_map)
            if updates:
                update_payload = {"page_id": entry["page_id"], **updates}
                ok = update_entry(api, update_payload, contract)
                if ok:
                    print(f"🔗 Relations resolved for {entry.get('Name', entry['page_id'])}")
                else:
                    failed += 1
        except Exception as e:
            print(f"⚠️ Failed relation resolution: {e}")
            failed += 1

    print("\n--- SUMMARY ---")
    print(f"✅ Created: {created}")
    print(f"🔄 Updated: {updated}")
    print(f"❌ Failed: {failed}")
