import os
import sys
from notioneer.api import NotionAPI
from notioneer.schemas import get_notion_token, DATABASES
from notioneer.operations import export_database

if __name__ == "__main__":
    token = get_notion_token()
    api = NotionAPI(token)

    # Run for all known types if none specified
    targets = sys.argv[1:]
    if not targets:
        targets = list(DATABASES.keys())

    for entry_type in targets:
        print(f"🔄 Exporting {entry_type}...")
        export_database(api, entry_type, save=True)
