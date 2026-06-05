'''
Agent 3 (Artifact Updater)
Receives the risk report from Agent 2. 
It executes write commands to ClickUp, updating ticket statuses, 
logging technical debt, and posting change requests.
'''

# Cloud (Groq via LangChain)

import os
import json
import requests
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv

load_dotenv()

class ArtifactUpdaterAgent:
    """
    Agent 3 (Artifact Updater)
    Acts as the execution agent responsible for translating validation outputs 
    into actionable project-management events in ClickUp.
    """

    def __init__(self):
        # ClickUp Configuration
        self.clickup_api_key = os.getenv("CLICKUP_API_KEY")
        self.clickup_list_id = os.getenv("CLICKUP_LIST_ID") # Where new sub-tasks go
        self.clickup_base_url = "https://api.clickup.com/api/v2"
        self.headers = {
            "Authorization": self.clickup_api_key,
            "Content-Type": "application/json"
        }
        
        # LangChain-Groq Configuration for Human-Readable Formatting
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.3,
            api_key=os.getenv("GROQ_API_KEY")
        )
        self.prompt = ChatPromptTemplate.from_messages([
            ("user", "{input}")
        ])
        self.chain = self.prompt | self.llm | StrOutputParser()

    def sync_with_clickup(self, ticket_id, risk_report, commit_hash):
        """
        Synchronizes project state:
        1. Moves main ticket to 'Review' (if found).
        2. Creates a dedicated 'AI Audit' sub-task ONLY if a flag is raised or ticket is missing.
        """
        score = int(risk_report.get('risk_score', 0))
        is_aligned = (score < 5 and risk_report.get('category', '').lower() == 'aligned')
        
        if ticket_id:
            # 1. Move Main Ticket to "in review"
            self._update_ticket_status(ticket_id, "in review")
            print(f"[Agent 3] Main ticket {ticket_id} moved to 'in review'.")
            
            if is_aligned:
                print(f"[Agent 3] Ticket {ticket_id} is aligned (Score: {score}). Skipping AI Audit sub-task creation.")
                return
        else:
            print(f"[Agent 3] No Origin Ticket found for commit {commit_hash}. Generating Orphan AI Audit task.")

        print(f"[Agent 3] Processing AI Audit (Flag Raised or Orphan Commit)...")

        # 2. Generate Audit Content
        human_readable_note = self._generate_audit_note(risk_report, commit_hash)

        # 3. Create the "AI Audit Notes" sub-task (or parentless task if ticket_id is missing)
        self._create_audit_task(ticket_id, risk_report, human_readable_note, commit_hash)
        print(f"[Agent 3] AI Audit task created in status 'AI Notes'.")

    def _create_audit_task(self, parent_ticket_id, risk_report, audit_note, commit_hash):
        """Creates a dedicated ticket/sub-task for the AI Audit results."""
        url = f"{self.clickup_base_url}/list/{self.clickup_list_id}/task"
        
        task_name = f"AI Audit: {risk_report.get('category')} | {parent_ticket_id if parent_ticket_id else 'ORPHAN COMMIT'}"
        
        # Build description with architectural correlation following strict user-requested template
        evidence = ", ".join(risk_report.get('evidence_paths', [])) if risk_report.get('evidence_paths') else "N/A"
        
        # Clean description with no duplication
        description = f"COMMIT REFERENCE: {commit_hash}\n\n{audit_note}"
        
        payload = {
            "name": task_name,
            "description": description,
            "status": "ai notes" # Matched to your ClickUp exactly
        }
        
        if parent_ticket_id:
            payload["parent"] = parent_ticket_id
        
        response = requests.post(url, json=payload, headers=self.headers)
        if response.status_code != 200:
            # Fallback if status name still fails for some reason
            print(f"[Warning] 'ai notes' status failed. Error: {response.text}")
            print(f"[Warning] Retrying with default status...")
            payload["status"] = "backlog"
            requests.post(url, json=payload, headers=self.headers)

    def _generate_audit_note(self, risk_report, commit_hash):
        """
        Generates a clean, plain-text audit note with the requirement at the bottom.
        """
        evidence_str = ", ".join(risk_report.get('evidence_paths', [])) if risk_report.get('evidence_paths') else "N/A"
        req_id = risk_report.get('violated_req_id') or "N/A"
        
        audit_prompt = f"""
        Act as a Technical Lead. Generate a detailed, plain-text audit note.
        
        REPORT DATA:
        {json.dumps(risk_report)}
        
        INSTRUCTIONS:
        - PLAIN TEXT ONLY.
        - NO symbols like **, ###, or -.
        - Use UPPERCASE for section headers.
        - Use DOUBLE NEWLINES between sections.
        - Place REQUIREMENT REFERENCE at the very bottom.
        
        STRICT OUTPUT STRUCTURE:
        AUDIT NOTE: COMMIT {commit_hash}

        RISK ASSESSMENT REPORT
        
        RISK SCORE: {risk_report.get('risk_score')}/10
        CATEGORY: {risk_report.get('category')}

        FINDINGS:
        {risk_report.get('findings')}

        ACTION REQUIRED:
        {risk_report.get('action_required')}

        EVIDENCE:
        {evidence_str}

        REQUIREMENT REFERENCE:
        {req_id}
        """
        
        return self.chain.invoke({"input": audit_prompt})

    def _post_comment(self, ticket_id, comment_text):
        """Appends the technical audit report directly to the ticket."""
        url = f"{self.clickup_base_url}/task/{ticket_id}/comment"
        payload = {"comment_text": comment_text}
        
        response = requests.post(url, json=payload, headers=self.headers)
        if response.status_code != 200:
            print(f"[Error] Failed to post comment: {response.text}")

    def _update_ticket_status(self, ticket_id, new_status):
        """Transitions the ticket state based on validation."""
        url = f"{self.clickup_base_url}/task/{ticket_id}"
        payload = {"status": new_status}
        
        response = requests.put(url, json=payload, headers=self.headers)
        if response.status_code != 200:
            print(f"[Error] Failed to update status: {response.text}")

    def _create_remediation_task(self, parent_ticket_id, risk_report, role):
        """Generates dependent subtasks outlining refactoring work."""
        url = f"{self.clickup_base_url}/list/{self.clickup_list_id}/task"
        
        task_name = f"[Audit] Resolve {risk_report.get('category')} from {parent_ticket_id}"
        description = f"Attention {role}:\n\nThe Agile Co-Pilot detected an issue requiring your review.\n\nFindings: {risk_report.get('findings')}\nEvidence: {', '.join(risk_report.get('evidence', []))}\n\nPlease review and align the implementation with the GDD."
        
        payload = {
            "name": task_name,
            "description": description,
            "parent": parent_ticket_id, # Links it as a subtask
            "status": "backlog"
        }
        
        response = requests.post(url, json=payload, headers=self.headers)
        if response.status_code != 200:
            print(f"[Error] Failed to create sub-task: {response.text}")