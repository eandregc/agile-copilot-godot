import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
import warnings
from agents.code_mapper import CodeMapperAgent
from agents.risk_validator import RiskValidatorAgent
from agents.artifact_updater import ArtifactUpdaterAgent
from core.database_neo4j import Neo4jManager
from dotenv import load_dotenv

# Suppress Neo4j warnings (GqlStatusObject) in the console output
logging.getLogger("neo4j").setLevel(logging.ERROR)
logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

# Load environment variables from .env file
load_dotenv()


def clean_database(db: Neo4jManager):
    """Cleans the Neo4j database to ensure a fresh state for testing."""
    print("--- [Pre-Setup] Cleaning Neo4j Database ---")
    db.query("MATCH (n) DETACH DELETE n")
    print(" Database cleaned successfully.\n")

def inject_mock_context(db: Neo4jManager, ticket_id: str, commit_hash: str):
    """Injects dummy Requirement and Ticket directly into Neo4j."""
    from sentence_transformers import SentenceTransformer
    print("--- [Pre-Setup] Injecting Mock Context into Neo4j ---")
    content = "The player needs to move with 2D physics using 'extends CharacterBody2D'. Do not use global signals."
    
    # Generate a real embedding for the mock requirement (no server required)
    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    real_vector = embedder.encode(content).tolist()
    
    setup_query = """
    MERGE (r:Requirement {req_id: 'REQ-001'})
    SET r.title = 'Refactor Movement', r.text = $content, r.embedding = $vector
    
    MERGE (t:Ticket {id: $ticket_id})
    MERGE (t)-[:IMPLEMENTS]->(r)
    
    MERGE (c:Commit {hash: $commit_hash})
    MERGE (c)-[:ASSOCIATED_WITH]->(t)
    """
    
    db.query(setup_query, {"content": content, "vector": real_vector, "ticket_id": ticket_id, "commit_hash": commit_hash})
    print(" Successfully injected mock documentation and relationships into Neo4j.\n")

def main():
    # Pre-setup: Initialize DB and clean it immediately before starting the test pipeline
    db = Neo4jManager()
    clean_database(db)

    print("==================================================")
    print(" STARTING LOCAL AGILE CO-PILOT PIPELINE TEST")
    print("==================================================\n")



    try:
        ticket_id = "86d2cjhk8"  # Real ClickUp ticket: "Use Abilities"
        commit_hash = "test-commit-001"
        
        # Inject initial state
        inject_mock_context(db, ticket_id, commit_hash)

        # Step 1: Simulate commit data representing changes pulled from GitHub
        commit_message = f"Implementing new player movement for #{ticket_id}" 

        # Simulate the file changes that the commit would contain
        files_data = {
            "player.gd": "extends CharacterBody2D\n\nvar speed = 300\n\nfunc _physics_process(delta):\n    pass"
        }
        
        print(f" Simulating commit: {commit_hash}")
        print(f" Message: {commit_message}")
        print(f" Modified files: {list(files_data.keys())}\n")

        # --- AGENT 1: Code Mapper ---
        print("--- [Agent 1] Code Mapper (Extraction & Indexing) ---")
        mapper = CodeMapperAgent()
        
        # Optimize: Override DB connection to avoid multiple connection pools
        mapper.db.close()
        mapper.db = db

        # Optimize: Mock Godot MCP npx subprocess for faster tests
        mapper._call_godot_mcp = lambda tool_name, args: {"signals": ["moved"]} if tool_name == "parse_script" else {"nodes": [], "connections": []}

        mapper.process_commit(commit_hash, files_data)
        print(" Code Mapper successfully updated the Neo4j Knowledge Graph.\n")
        
        # --- AGENT 2: Risk Validator ---
        print("--- [Agent 2] Risk Validator (GraphRAG Analysis) ---")
        validator = RiskValidatorAgent()

        # Optimize: Override DB connection to avoid multiple connection pools
        validator.db.close()
        validator.db = db

        risk_report = validator.validate_risk(commit_hash, commit_message)
        print(" Risk Report generated via Groq (LangChain):")
        print(risk_report)
        print(" Risk Validator completed.\n")

        # --- AGENT 3: Artifact Updater ---
        print("--- [Agent 3] Artifact Updater (ClickUp Synchronization) ---")
        updater = ArtifactUpdaterAgent()
        
        # REAL ClickUp Synchronization (no mocks - full API integration)
        updater.sync_with_clickup(ticket_id, risk_report, commit_hash)
        print(" Artifact Updater successfully synchronized with ClickUp.\n")
        
        print(" Full pipeline test (Agent 1 -> Agent 2 -> Agent 3) finished successfully!")
        
        # Verification: Check the new relationships in Neo4j
        print("\n--- [Verification] Final Graph Relationships ---")
        verify_query = """
        MATCH (c:Commit {hash: $hash})
        OPTIONAL MATCH (c)-[:MODIFIED]->(f)
        OPTIONAL MATCH (f)<-[:DETECTED_IN]-(rf:RiskFlag)
        OPTIONAL MATCH (rf)-[:VIOLATES]->(r:Requirement)
        RETURN f.path as file, labels(f) as type, rf.category as risk, r.req_id as violated_req
        """
        results = db.query(verify_query, {"hash": commit_hash})
        for res in results:
            print(f" File: {res['file']} ({res['type'][0]}) | Risk: {res['risk']} | Violated: {res['violated_req']}")

    except Exception as e:
        print(f"\n An error occurred during the test: {e}")
        print("Please ensure Neo4j is running, your GROQ_API_KEY is set in .env, and the network is available.")
        
    finally:
        # Step 4: Gracefully clean up the shared DB driver connection
        if db:
            db.close()

if __name__ == "__main__":
    main()
