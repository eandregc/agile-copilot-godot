import os
import json
import glob
import requests
from langchain_huggingface import HuggingFaceEmbeddings
from core.database_neo4j import Neo4jManager
from dotenv import load_dotenv

load_dotenv()

class DocumentIngester:
    """
    Ingests Game Design Documents (GDD) or ClickUp task JSONs into Neo4j
    and generates vectors so GraphRAG can analyze scope/requirements.
    """
    def __init__(self, embed_model="all-MiniLM-L6-v2"):
        self.db = Neo4jManager()
        # LangChain-native embedding model (replaces SentenceTransformer)
        self._embedder = HuggingFaceEmbeddings(model_name=embed_model)
        
    def ingest_markdown_file(self, filepath, requirement_id):
        """Reads a local markdown file and ingests it as a Requirement node."""
        if not os.path.exists(filepath):
            print(f"File not found: {filepath}")
            return
            
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            
        vector = self._generate_embedding(content)
        title = os.path.basename(filepath)
        
        self._insert_requirement(requirement_id, title, content, vector)
        print(f"Successfully ingested MD file: {title} as Requirement {requirement_id}")

    def ingest_json_task(self, json_data):
        """Reads a JSON dictionary (simulating a ClickUp task) and ingests it."""
        task_id = json_data.get("id", "UNKNOWN_TASK")
        title = json_data.get("name", "Untitled")
        description = json_data.get("description", "")
        
        content = f"{title}\n{description}"
        vector = self._generate_embedding(content)
        
        self._insert_ticket(task_id, title, description, vector)
        print(f"Successfully ingested JSON task: {task_id}")

    def fetch_and_ingest_clickup_list(self, list_id):
        """Fetches all tasks from a specific ClickUp list and ingests them into Neo4j."""
        api_key = os.getenv("CLICKUP_API_KEY")
        if not api_key:
            print("Error: CLICKUP_API_KEY not set in .env.")
            return

        url = f"https://api.clickup.com/api/v2/list/{list_id}/task"
        headers = {"Authorization": api_key}

        print(f"Fetching tasks from ClickUp List ID: {list_id}...")
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            print(f"Failed to fetch ClickUp tasks. Error {response.status_code}: {response.text}")
            return

        tasks = response.json().get("tasks", [])
        print(f"Discovered {len(tasks)} tasks.")
        
        for task in tasks:
            task_data = {
                "id": task.get("id"),
                "name": task.get("name"),
                # Handle None if the task lacks a description
                "description": task.get("description", "") or ""
            }
            self.ingest_json_task(task_data)

    def fetch_and_ingest_clickup_doc(self, doc_id):
        """Fetches all pages from a ClickUp Doc (as Markdown) and ingests them as Requirements."""
        api_key = os.getenv("CLICKUP_API_KEY")
        workspace_id = os.getenv("CLICKUP_WORKSPACE_ID")
        
        if not api_key or not workspace_id:
            print("Error: CLICKUP_API_KEY or CLICKUP_WORKSPACE_ID not set in .env.")
            return

        # Step 1: List all pages inside the document
        url = f"https://api.clickup.com/api/v3/workspaces/{workspace_id}/docs/{doc_id}/pages"
        headers = {"Authorization": api_key, "accept": "application/json"}
        
        print(f"Fetching pages for ClickUp Doc ID: {doc_id}...")
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            print(f"Failed to fetch ClickUp Doc. Error {response.status_code}: {response.text}")
            return
            
        pages = response.json().get("pages", [])
        print(f"Discovered {len(pages)} pages in the doc.")
        
        # Step 2: Extract Markdown content for each page
        for page in pages:
            page_id = page.get("id")
            page_name = page.get("name", "Untitled Page")
            
            page_url = f"https://api.clickup.com/api/v3/workspaces/{workspace_id}/docs/{doc_id}/pages/{page_id}?content_format=text/md"
            page_resp = requests.get(page_url, headers=headers)
            
            if page_resp.status_code == 200:
                content = page_resp.json().get("content", "")
                vector = self._generate_embedding(f"{page_name}\n{content}")
                self._insert_requirement(page_id, page_name, content, vector)
                print(f"Successfully ingested Page: {page_name} as Requirement {page_id}")
            else:
                print(f"Failed to fetch content for page: {page_id}")

    def _generate_embedding(self, text):
        """Generates an embedding using HuggingFaceEmbeddings (LangChain-native, no server required)."""
        # LangChain embeddings interface: embed_documents returns a list of vectors
        return self._embedder.embed_documents([text])[0]

    def _insert_requirement(self, req_id, title, text, vector):
        query = """
        MERGE (r:Requirement {req_id: $id})
        SET r.title = $title,
            r.text = $text,
            r.embedding = $vector
        RETURN r
        """
        self.db.query(query, {
            "id": req_id,
            "title": title,
            "text": text,
            "vector": vector
        })

    def _insert_ticket(self, task_id, title, text, vector):
        query = """
        MERGE (t:Ticket {task_id: $id})
        SET t.title = $title,
            t.description = $text
        WITH t
        CALL db.create.setNodeVectorProperty(t, 'documentation_embeddings', $vector)
        RETURN t
        """
        self.db.query(query, {
            "id": task_id,
            "title": title,
            "text": text,
            "vector": vector
        })

    def close(self):
        self.db.close()

if __name__ == "__main__":
    import sys
    print("--- Document Ingester Prototype ---")
    ingester = DocumentIngester()
    
    # Simple test mode if requested
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        print("Inserting internal test requirement...")
        ingester.ingest_json_task({
            "id": "CU-101",
            "name": "Player Movement System",
            "description": "Implement 2D character movement using the new Vector system. Do not use Legacy Input."
        })
    elif len(sys.argv) > 2 and sys.argv[1] == "--clickup":
        clickup_list = sys.argv[2]
        ingester.fetch_and_ingest_clickup_list(clickup_list)
    elif len(sys.argv) > 2 and sys.argv[1] == "--clickup-doc":
        clickup_doc = sys.argv[2]
        ingester.fetch_and_ingest_clickup_doc(clickup_doc)
    else:
        print("Usage:")
        print("  python document_ingester.py --test")
        print("  python document_ingester.py --clickup <LIST_ID>")
        print("  python document_ingester.py --clickup-doc <DOC_ID>")
        print("Or import and use natively.")
    
    ingester.close()
