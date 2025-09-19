import requests

class NotionAPI:
    def __init__(self, token: str, version: str = "2022-06-28"):
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Notion-Version": version,
        }

    def query_database(self, database_id: str, filter_payload: dict = None) -> list:
        """Query a Notion database with pagination."""
        url = f"https://api.notion.com/v1/databases/{database_id}/query"
        results = []
        payload = {"filter": filter_payload} if filter_payload else {}

        while True:
            response = requests.post(url, headers=self.headers, json=payload)
            response.raise_for_status()
            data = response.json()
            results.extend(data.get("results", []))
            if not data.get("has_more"):
                break
            payload["start_cursor"] = data["next_cursor"]

        return results

    def fetch_blocks(self, block_id: str) -> list:
        """Fetch all blocks inside a given page, with pagination."""
        url = f"https://api.notion.com/v1/blocks/{block_id}/children?page_size=100"
        blocks = []
        while url:
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()
            blocks.extend(data.get("results", []))
            url = (
                f"https://api.notion.com/v1/blocks/{block_id}/children?start_cursor={data['next_cursor']}"
                if data.get("next_cursor")
                else None
            )
        return blocks

    # Page operations (already had these)
    def create_page(self, payload: dict) -> dict:
        response = requests.post("https://api.notion.com/v1/pages", headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()

    def update_page(self, page_id: str, payload: dict) -> dict:
        url = f"https://api.notion.com/v1/pages/{page_id}"
        response = requests.patch(url, headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()

    def append_blocks(self, block_id: str, children: list, after: str = None) -> dict:
        url = f"https://api.notion.com/v1/blocks/{block_id}/children"
        payload = {"children": children}
        if after:
            payload["after"] = after
        response = requests.patch(url, headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()

    def update_block(self, block_id: str, payload: dict) -> dict:
        url = f"https://api.notion.com/v1/blocks/{block_id}"
        response = requests.patch(url, headers=self.headers, json=payload)
        response.raise_for_status()
        return response.json()

    def delete_block(self, block_id: str) -> dict:
        url = f"https://api.notion.com/v1/blocks/{block_id}"
        response = requests.delete(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
