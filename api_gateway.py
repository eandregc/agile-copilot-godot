import os
import json
import re
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from agents.code_mapper import CodeMapperAgent
from agents.risk_validator import RiskValidatorAgent
from agents.artifact_updater import ArtifactUpdaterAgent

app = FastAPI(title="Agile Co-Pilot Godot Gateway")

# Instantiate Agents
mapper = CodeMapperAgent()
validator = RiskValidatorAgent()
updater = ArtifactUpdaterAgent()

@app.post("/github-webhook")
async def handle_github_webhook(request: Request):
    """
    Main entry point that initiates the governance flow.
    """
    payload = await request.json()
    
    # We only process 'push' or 'pull_request' events
    if 'commits' not in payload:
        return {"status": "ignored", "reason": "No commits found in payload"}

    results = []
    
    for commit in payload['commits']:
        commit_hash = commit.get('id')
        author = commit.get('author', {}).get('name')
        message = commit.get('message')
        
        # Identify modified files [cite: 228]
        files_modified = commit.get('added', []) + commit.get('modified', [])
        
        # 1. AGENT 1 EXECUTION: Code Mapper (Extraction) [cite: 32, 227]
        # Note: In a real environment, file contents would be downloaded here via GitHub API.
        # For this prototype / local testing, `files_data` must be explicitly populated.
        # For example: files_data = {"scene.tscn": "<content>", "player.gd": "<content>"}
        files_data = {} # {path: content}
        
        try:
            print(f"--- Starting Governance Loop for Commit {commit_hash} ---")
            
            # Step 1: Map Architecture in Neo4j
            mapper.process_commit(commit_hash, files_data)
            
            # Extract Ticket ID from commit message (e.g. CU-101 or #CU-abc123)
            ticket_match = re.search(r'(?:#)?(CU-[A-Za-z0-9]+)', message, re.IGNORECASE)
            ticket_id = ticket_match.group(1) if ticket_match else None
            
            # 2. AGENT 2 EXECUTION: Risk Validator (Reasoning) [cite: 33, 232]
            # Requires requirement nodes indexed in Neo4j via document_ingester.py
            print(f"--- Running Risk Validator for Commit {commit_hash} ---")
            risk_report = validator.validate_risk(commit_hash, message)
            print(f"Risk Report: {json.dumps(risk_report, indent=2)}")
            
            # 3. AGENT 3 EXECUTION: Artifact Updater (Synchronization) [cite: 34, 240]
            if ticket_id:
                print(f"--- Syncing Risk Report to ClickUp for Ticket {ticket_id} ---")
                updater.sync_with_clickup(ticket_id, risk_report, commit_hash)
            else:
                print(f"[Warning] No ClickUp Ticket ID found in commit message for {commit_hash}. Skipping Agent 3.")
            
            results.append({"commit": commit_hash, "status": "processed"})
            
        except Exception as e:
            print(f"Error processing commit {commit_hash}: {str(e)}")
            results.append({"commit": commit_hash, "status": "error", "detail": str(e)})

    return {"status": "complete", "processed_commits": results}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)