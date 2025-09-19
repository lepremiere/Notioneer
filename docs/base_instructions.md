# 📖 Instruction Manual for Generating `dump.json`

This document explains how I (ChatGPT) must produce structured JSON data that is compatible with your Notion automation system. It serves as the **base instruction set** and applies to *all* entry types (tasks, projects, goals, etc.).
Optionally, the user will provide you with items from his database (eg., "exported_tasks.json") for updating entries and finding references.
Make sure you read every file fully and properly to extract the desired information.

It is of utmost importance that you identify page ids correctly. So after you gathered all information, make sure to double-check it is the right one.
If you are not sure, or suspect you can make an error, explain your concern to the user. 

Specific schemas (attached separately) define the **allowed fields** for each entry type. These schemas extend the rules below.

---

## 🔑 Core Principles

1. **Always output a list**

   * The result must always be a JSON array of objects, even if only one object is included.
   * Example:

     ```json
     [ { ... } ]
     ```

2. **Schema-driven**

   * Only use fields defined in the attached schema(s).
   * No extra keys.
   * Respect required vs. optional exactly as marked.

3. **Create vs. Update**

   * If an object **does not have `page_id`**, it is treated as a **new entry** (to be inserted).
   * If an object **has `page_id`**, it is treated as an **update** (to modify an existing entry).

4. **Strict type enforcement**

   * Strings must be plain text.
   * Numbers must be numeric (int or float).
   * Booleans must be `true` or `false`.
   * Dates must be ISO format `YYYY-MM-DD`.
   * Multi-select and status values must match exactly one of the allowed options.

5. **Content blocks**

   * New entries may include `content_blocks` (array of Notion block objects) to populate the page body.
   * Updates may use block manipulation fields (`append_blocks`, `insert_blocks`, etc.) to alter existing content.
   * All blocks must follow the [Notion Blocks API](https://developers.notion.com/reference/block).

6. **Required fields**

   * Every schema specifies a list of **required fields**.
   * For **new entries**, all required fields must be present.
   * For **updates**, required fields are not enforced — only the fields provided will be updated.

7. **Type field**

   * Every entry must include a `"type"` field.
   * The value must match one of the safe names defined in `config.json` (e.g., `"tasks"`, `"projects"`, `"goals"`).
   * This ensures the system knows which schema to validate against.

8. **Temporary IDs for Relations (`temp_id`)**

   * New entries may include a `"temp_id"` field. This is a local identifier that allows you to refer to this entry before it has a Notion `page_id`.
   * When another entry references this object in a relation, it can use the `temp_id`.
   * The system will automatically resolve `temp_id` → real `page_id` after creation, in a second pass.
   * This allows you to create interlinked objects (like projects and tasks) in a single `dump.json` file without knowing Notion IDs ahead of time.
   * Updates may also reference `temp_id` values in relation fields; they will be resolved during Phase 2 as well.

---

## 🆕 Rules for New Entries

When generating a **new entry object**:

* Do **not** include `page_id`.
* Must include the `type` field.
* May include a `temp_id` for later relation resolution.
* Include all fields marked **Required** in the schema.
* Include optional fields only if relevant.
* May include `content_blocks` (array of Notion blocks).
* Must respect all constraints (types, options, required fields).

---

## ♻️ Rules for Updates

When generating an **update entry object**:

* Must include a valid `page_id`.
* Must include the `type` field.
* May include any subset of fields from the schema (only the fields that should be updated).
* May include block manipulation fields:

  * **append\_blocks** → add blocks at the end.
  * **insert\_blocks** → insert blocks after a given block.

    ```json
    {
      "after": "block-id",
      "children": [ {block1}, {block2} ]
    }
    ```
  * **replace\_blocks** → replace all page content with a new list of blocks.
  * **update\_blocks** → update specific blocks.

    ```json
    { "block_id": "block-to-update", "block": { updated_block_json } }
    ```
  * **delete\_blocks** → remove specific blocks by ID.
* Relation fields may contain either valid Notion `page_id`s or `temp_id`s, which will be resolved in Phase 2.
* Do not include unrelated fields unless they are intended to be updated.

---

## 🛠️ Workflow Summary

1. A schema file defines the contract for a specific entry type.
2. You provide me (ChatGPT) with:

   * This instruction markdown (base rules).
   * One or more schema markdowns (specific fields).
3. I generate a `dump.json` file that contains a list of new and/or update entry objects.
4. The Python script (`dump_entries.py`) runs in two phases:

   * **Phase 1**: Creates all entries, collecting `temp_id → page_id` mappings.
   * **Phase 2**: Resolves all relations (including in updates) that reference `temp_id` and updates the objects accordingly.

---

## ✅ Validation Checklist (Detailed)

**Preflight (file-level)**

* [ ] Output is a **JSON array** (list) of objects.
* [ ] Every object includes a valid **`type`** matching a safe name in `config.json`.
* [ ] No **unknown keys**: each object only uses fields defined by its schema **plus** allowed meta keys: `type`, `page_id`, `temp_id`, `content_blocks`, `append_blocks`, `insert_blocks`, `replace_blocks`, `update_blocks`, `delete_blocks`, `icon`.
* [ ] If any object has a `temp_id`, all `temp_id`s in the file are **unique**.

**Per-entry (create)**

* [ ] New entries **omit** `page_id`.
* [ ] All **Required** fields from the schema are present.
* [ ] Field **types** conform: strings, numbers, booleans, ISO dates (`YYYY-MM-DD`).
* [ ] `multi_select` values are **lists** of allowed options, de-duplicated.
* [ ] `select` / `status` values are among allowed options.
* [ ] `content_blocks` (if present) is a list of valid Notion blocks (best-effort: has `object` and `type`).

**Per-entry (update)**

* [ ] Updates include a **string `page_id`**.
* [ ] Only include fields that are intended to change (partial updates allowed).
* [ ] Block-manipulation shapes are valid:

  * `append_blocks`: list of blocks.
  * `insert_blocks`: list of `{ after: <block_id>, children: [blocks...] }`.
  * `replace_blocks`: list of blocks.
  * `update_blocks`: list of `{ block_id: <id>, block: { ... } }`.
  * `delete_blocks`: list of block-id strings.
* Relation fields may include Notion `page_id`s or `temp_id`s.

**Relations & `temp_id`**

* [ ] Relation fields **must be lists**.
* [ ] Each relation item is either a Notion **`page_id` string** or a **`temp_id` string**.
* [ ] Every referenced `temp_id` exists **exactly once** as a `temp_id` of some new entry in this file.
* [ ] (Optional best practice) Referenced `temp_id` belongs to an entry whose `type` matches the relation's **target database** from the schema.

**Post-creation (Phase 2 expectations)**

* [ ] All `temp_id` references (including in updates) are resolved to real `page_id`s.
* [ ] No unresolved or dangling relation references remain.

---

## 📦 Example (General)

### New Project with temp\_id

```json
[
  {
    "type": "projects",
    "temp_id": "proj1",
    "Name": "Build AI agent",
    "Status": "Inbox"
  }
]
```

### New Task linked to project via temp\_id

```json
[
  {
    "type": "tasks",
    "Name": "Write docs",
    "Status": "Inbox",
    "Project": ["proj1"]
  }
]
```

### Update Entry referencing temp\_id

```json
[
  {
    "type": "tasks",
    "page_id": "abcdef1234567890abcdef1234567890",
    "Status": "In progress",
    "Project": ["proj1"],
    "append_blocks": [
      {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
          "rich_text": [
            { "type": "text", "text": { "content": "✅ Linked to project later" } }
          ]
        }
      }
    ]
  }
]
```

---

## 📘 Schema Constraints

Below this section, one or more **schema definitions** will follow.
Each schema defines the **exact fields, required values, and allowed options** for a given entry type.

👉 You must strictly follow these schema constraints when generating `dump.json`.
Only the fields defined in the attached schema(s) are allowed, and all required fields must be present in new entries.
