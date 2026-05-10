# **Agile Co-Pilot: Multi-Agent Governance for Godot Production**

**Agile Co-Pilot** is a localized, multi-agent framework that uses Graph Retrieval-Augmented Generation (GraphRAG) as an autonomous governance layer for game development. By representing the Godot codebase, Game Design Documents (GDD), and ClickUp task tickets as a unified Knowledge Graph, the system flags **scope creep**, **architectural drift**, and **technical debt** in real-time within a CI/CD pipeline.

-----

## **System Architecture**

The system operates as a linear triad of agents, using cloud-based inference via **Groq** for high-speed LLM reasoning.

### **1. Agent 1: Code Mapper (Extraction)**

  * **Function:** Triggered by GitHub events (Commits/PRs). Performs deterministic extraction of Godot scenes (`.tscn`) and scripts (`.gd`) using the Godot Model Context Protocol (MCP).
  * **Action:** Reconstructs the scene tree, node hierarchies, script attachments, and signal connections ("Signal Spaghetti" checks), updating the **Neo4j Knowledge Graph**.

### **2. Agent 2: Risk Validator (Reasoning & GraphRAG)**

  * **Function:** The analytical core. Uses **Groq** (Cloud LPU) for fast, high-quality inference.
  * **Retrieval:** Uses **sentence-transformers/all-MiniLM-L6-v2** to convert commit messages and structural data into vectors, performing a semantic search against the GDD and ClickUp tickets stored in Neo4j.
  * **Reasoning:** Uses **llama-3.3-70b-versatile** (via Groq) to execute multi-hop reasoning over the retrieved graph neighborhood, cross-referencing implementation against intent.
  * **Output:** Generates a strictly formatted JSON Operational Risk Report.

### **3. Agent 3: Artifact Updater (Synchronization)**

  * **Function:** Bidirectionally synchronizes findings back to the project management stack.
  * **Action:** Uses **Groq** (Cloud LPU) to format the structured JSON from Agent 2 into human-readable audit notes, updates ClickUp ticket statuses, and creates sub-tasks for detected technical debt under a Human-in-the-Loop (HITL) protocol.

-----

## **Prerequisites**

  * **Database:** Neo4j (Desktop or AuraDB).
  * **Game Engine:** Godot 4.x.
  * **Node Package Manager:** `npm` / `npx` (Required for Godot MCP).
  * **Python:** 3.10+

-----

## **Setup & Installation**

### **1. Clone the Repository**

```bash
git clone https://github.com/your-repo/agile-copilot.git
cd agile-copilot
```

### **2. Python Environment Setup**

```bash
python -m venv venv
source venv/bin/activate  # On Windows use `venv\Scripts\activate`
pip install neo4j python-dotenv langchain-groq langchain-core sentence-transformers
```

### **3. Environment Variables (`.env`)**

Create a `.env` file in the root directory and populate it with the following:

```env
# Neo4j Database
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_secure_password

# Godot Engine path (Required for MCP)
GODOT_PATH="C:\Path\To\Your\Godot_v4.x-stable_win64.exe"

# APIs
GROQ_API_KEY=your_groq_api_key
CLICKUP_API_KEY=your_clickup_api_key
CLICKUP_WORKSPACE_ID=your_workspace_id
```

### **4. Initialize the Knowledge Graph**

Execute the database initialization script to create the required constraints and the 384-dimensional Vector Index for GraphRAG.

```bash
python core/database_neo4j.py
```

-----

## **Execution Flow**

In a production environment, this system is orchestrated via an active webhook through `api_gateway.py`. Note that the gateway is currently in a **prototype testing state**:
- `files_data` (the actual code contents) must still be fed explicitly for local tests since GitHub payload doesn't embed all file contents.
- Agent 2 (Risk Validator) and Agent 3 (Artifact Updater) are fully orchestrated, but require the Neo4j database to be populated with your documentation embeddings first.

To run the pipeline manually for testing a specific commit:

```python
from agents.code_mapper import CodeMapperAgent
from agents.risk_validator import RiskValidatorAgent

# 1. Map the code using Godot MCP
mapper = CodeMapperAgent()
mapper.process_commit(commit_hash="abc1234", files_data={"scene.tscn": "...", "player.gd": "..."})
mapper.close()

# 2. Validate Risk via GraphRAG + Groq
validator = RiskValidatorAgent()
report = validator.validate_risk(commit_hash="abc1234", commit_message="Implemented new player movement and attack signals")
print(report)
validator.close()

# 3. Artifact Updater pushes 'report' to ClickUp (Agent 3)
```

-----

## **Research Context & Citation**

This codebase is the practical implementation of the methodology described in:
**Agile Co-Pilot: Predicting Technical Debt and Operational Risk in Game Production Using Multi-Agent Systems**.

The system relies on explicit Scrum role routing (Product Owner for scope creep, Lead Developer for architectural drift) to maintain developer accountability while preventing the accumulation of "hidden" debt.