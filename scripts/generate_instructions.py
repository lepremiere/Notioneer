import os
import sys
import json
import importlib

def merge_instructions(base_file: str, output_file: str, selected: list[str] = None):
    """Merge base instructions with selected schema JSON files as code blocks."""

    # Import SCHEMA_DIR and CONFIG dynamically
    schemas_module = importlib.import_module("notion_client.schemas")
    schema_dir = getattr(schemas_module, "SCHEMA_DIR")
    config = getattr(schemas_module, "CONFIG")

    parts = []

    # Load base instructions
    with open(base_file, "r", encoding="utf-8") as f:
        parts.append(f.read().strip())

    # Determine which schemas to include
    if selected:
        # Match safe names against config
        targets = {name: info for name, info in config["databases"].items() if name in selected}
    else:
        targets = config["databases"]

    # Append schemas as JSON code blocks
    for safe_name, info in targets.items():
        filename = info["schema"]
        schema_path = os.path.join(schema_dir, filename)
        if not os.path.exists(schema_path):
            print(f"⚠️ Schema file not found: {schema_path}")
            continue

        with open(schema_path, "r", encoding="utf-8") as f:
            schema_json = json.load(f)

        parts.append(
            f"## Schema: {safe_name} ({filename})\n\n"
            f"```json\n{json.dumps(schema_json, indent=2, ensure_ascii=False)}\n```"
        )

    # Join everything
    merged = "\n\n---\n\n".join(parts)

    # Save result
    os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(merged)

    print(f"✅ Combined instructions written to {output_file}")


if __name__ == "__main__":
    base = "./docs/base_instructions.md"
    output = "instructions.md"
    selected_schemas = sys.argv[1:]  # pass schema safe names
    merge_instructions(base, output, selected=selected_schemas)
