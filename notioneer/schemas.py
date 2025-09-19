import json
import os
import requests

CONFIG_PATH = os.getenv("NOTION_CONFIG_PATH", "config.json")
SCHEMA_DIR = os.getenv("NOTION_SCHEMA_DIR", "schemas")
EXPORT_DIR = os.getenv("NOTION_EXPORT_DIR", "exports")

# Ensure directories exist
os.makedirs(SCHEMA_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

DATABASES = CONFIG.get("databases", {})

TYPE_MAP = {
    "title": ("string", "title"),
    "rich_text": ("string", "rich_text"),
    "multi_select": ("multi_select", "multi_select"),
    "select": ("select", "select"),
    "status": ("status", "status"),
    "date": ("date", "date"),
    "number": ("number", "number"),
    "checkbox": ("boolean", "checkbox"),
    "relation": ("relation", "relation"),
}


def get_schema(entry_type: str) -> dict:
    """Load and return the schema for the given entry type."""
    filename = DATABASES[entry_type]["schema"]
    path = os.path.join(SCHEMA_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_database_id(entry_type: str) -> str:
    return DATABASES[entry_type]["database_id"]


def get_filter(entry_type: str) -> dict:
    return DATABASES[entry_type].get("filter", {})


def get_output_file(entry_type: str) -> str:
    """Return the resolved output file path for exports."""
    filename = DATABASES[entry_type]["output"]
    return os.path.join(EXPORT_DIR, filename)


def get_default_icon(entry_type: str) -> dict:
    return DATABASES[entry_type].get("icon", {})


def get_notion_token() -> str:
    return CONFIG["notion_token"]


def get_template_icon(entry_type: str) -> dict:
    return DATABASES[entry_type].get("template_icon", {})


def get_required_fields(entry_type: str) -> list[str]:
    return DATABASES[entry_type].get("required", [])


def fetch_db_metadata(database_id: str, token: str) -> dict:
    """Fetch full Notion DB metadata (title, icon, properties)."""
    url = f"https://api.notion.com/v1/databases/{database_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }
    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    return resp.json()


def fetch_schema(database_id: str, token: str) -> dict:
    """Fetch only the properties part of a DB schema."""
    return fetch_db_metadata(database_id, token)["properties"]


def convert_schema(raw_schema: dict, token: str, known_dbs: dict, update_config: bool):
    """Convert Notion DB schema → internal schema, collect new related DBs."""
    schema = {}
    new_dbs = []

    for name, prop in raw_schema.items():
        notion_type = prop["type"]

        # Exclude read-only
        if notion_type in ["rollup", "formula", "created_time", "last_edited_time"]:
            print(f"⏭️ Excluding read-only property: {name} ({notion_type})")
            continue

        if notion_type not in TYPE_MAP:
            print(f"⚠️ Skipping unsupported property: {name} ({notion_type})")
            continue

        our_type, our_notion_type = TYPE_MAP[notion_type]
        field = {
            "type": our_type,
            "required": False,
            "description": f"{notion_type} property from Notion",
            "notion_type": our_notion_type,
        }

        if notion_type in ["multi_select", "select", "status"]:
            field["options"] = [o["name"] for o in prop[notion_type]["options"]]

        if notion_type == "relation":
            rel_info = prop["relation"]
            dbid = rel_info["database_id"]

            # Fetch related DB metadata
            related_db = fetch_db_metadata(dbid, token)

            # Resolve title property
            title_props = [k for k, v in related_db["properties"].items() if v["type"] == "title"]
            title_name = title_props[0] if title_props else None

            # Resolve DB name + safe_name
            db_name = "".join([r["plain_text"] for r in related_db.get("title", [])]) or dbid
            safe_name = db_name.lower().replace(" ", "_")

            # Resolve DB icon
            db_icon = related_db.get("icon")

            field["database_id"] = dbid
            field["synced_property"] = rel_info.get("synced_property_name")
            field["target_title"] = title_name
            field["target_database"] = db_name

            if update_config and not any(dbid == info["database_id"] for info in known_dbs.values()):
                new_dbs.append((safe_name, dbid, db_icon))

        schema[name] = field

    schema["content_blocks"] = {
        "type": "list",
        "required": False,
        "description": "Optional list of Notion block objects for free content",
    }

    return schema, new_dbs


def save_schema(schema: dict, filename: str):
    """Save schema JSON into schemas directory."""
    os.makedirs(SCHEMA_DIR, exist_ok=True)
    path = os.path.join(SCHEMA_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
    print(f"✅ Saved schema to {path}")


def generate_schemas(entry_types: list[str] = None, update_config: bool = True):
    """Generate schema contracts for the given entry types."""
    token = get_notion_token()

    # bootstrap mode if no databases in config
    if not CONFIG.get("databases"):
        if not entry_types or len(entry_types) != 1:
            raise RuntimeError(
                "❌ No databases found in config.json. "
                "Please provide a root database_id as the only argument."
            )
        root_id = entry_types[0]
        print(f"🚀 Bootstrapping from root database: {root_id}")

        db_meta = fetch_db_metadata(root_id, token)
        db_name = "".join([r["plain_text"] for r in db_meta.get("title", [])]) or root_id
        safe_name = db_name.lower().replace(" ", "_")
        db_icon = db_meta.get("icon")

        CONFIG["databases"] = {
            safe_name: {
                "database_id": root_id,
                "schema": f"{safe_name}_schema.json",   # ⬅️ only filename
                "output": f"exported_{safe_name}.json",
                "filter": {},
                "required": []
            }
        }
        if db_icon:
            CONFIG["databases"][safe_name]["icon"] = db_icon

        initial_targets = [safe_name]
    else:
        initial_targets = entry_types or list(CONFIG["databases"].keys())

    processed = set()
    queue = list(initial_targets)

    while queue:
        entry_type = queue.pop(0)
        if entry_type in processed:
            continue
        processed.add(entry_type)

        if entry_type not in CONFIG["databases"]:
            print(f"❌ Unknown entry type: {entry_type}")
            continue

        info = CONFIG["databases"][entry_type]
        print(f"🔄 Generating schema for {entry_type}...")

        raw = fetch_schema(info["database_id"], token)
        schema, new_dbs = convert_schema(raw, token, CONFIG["databases"], update_config)
        save_schema(schema, info["schema"])

        if update_config:
            for safe_name, dbid, db_icon in new_dbs:
                entry = {
                    "database_id": dbid,
                    "schema": f"{safe_name}_schema.json",   # ⬅️ only filename
                    "output": f"exported_{safe_name}.json",
                    "filter": {},
                    "required": []
                }
                if db_icon:
                    entry["icon"] = db_icon

                CONFIG["databases"][safe_name] = entry

                # 🔥 Immediately generate schema for the related DB
                print(f"➕ Added {safe_name} ({dbid}) to config.json, generating schema...")
                raw_rel = fetch_schema(dbid, token)
                rel_schema, _ = convert_schema(raw_rel, token, CONFIG["databases"], update_config=False)
                save_schema(rel_schema, entry["schema"])

                queue.append(safe_name)

    if update_config:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(CONFIG, f, indent=2, ensure_ascii=False)
        print("💾 Updated config.json with all related DBs")
