import sys
from notioneer.schemas import generate_schemas

def main():
    args = sys.argv[1:]
    update_config = True
    if "--no-config-update" in args:
        update_config = False
        args.remove("--no-config-update")

    generate_schemas(entry_types=args or None, update_config=update_config)

if __name__ == "__main__":
    main()
