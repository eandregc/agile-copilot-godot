'''
Agent 2 (Risk Validator)
Retrieves the pre-existing scope from ClickUp and the GDD. 
It cross-references this documentation against Agent 1's code map 
to evaluate discrepancies generating the technical debt and operational risk report.
'''

# Cloud (Groq via LangChain) + Official LangChain-Neo4j Integration

import json
import os
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_neo4j import Neo4jVector
from langchain_huggingface import HuggingFaceEmbeddings
from core.database_neo4j import Neo4jManager
from dotenv import load_dotenv

load_dotenv()

class RiskValidatorAgent:
    """
    Agent 2 (Risk Validator)
    Retrieves the pre-existing scope from ClickUp and the GDD. 
    It cross-references this documentation against Agent 1's code map 
    to evaluate discrepancies generating the technical debt and operational risk report.

    Uses a hybrid GraphRAG strategy:
    - Neo4jVector (langchain-neo4j) for semantic/vector retrieval.
    - Raw Neo4jManager driver for explicit relational traversal and write operations.
    """

    def __init__(self, model_name="llama-3.3-70b-versatile", embed_model="all-MiniLM-L6-v2"):
        # Raw driver: kept for relational reads and write operations (risk flag logging)
        self.db = Neo4jManager()

        # LangChain-native embedding model (replaces SentenceTransformer)
        self.embeddings = HuggingFaceEmbeddings(model_name=embed_model)

        # Official LangChain-Neo4j VectorStore connected to the existing index
        # This replaces the manual `CALL db.index.vector.queryNodes(...)` Cypher call
        self.vectorstore = Neo4jVector.from_existing_index(
            embedding=self.embeddings,
            url=os.getenv("NEO4J_URI"),
            username=os.getenv("NEO4J_USER"),
            password=os.getenv("NEO4J_PASSWORD"),
            index_name="documentation_embeddings",
            node_label="Requirement",
            text_node_property="text",
            embedding_node_property="embedding"
        )
        # The retriever is now a first-class LangChain component
        self.retriever = self.vectorstore.as_retriever(search_kwargs={"k": 3})

        # LLM chain (unchanged)
        self.llm = ChatGroq(
            model=model_name,
            temperature=0.1,
            api_key=os.getenv("GROQ_API_KEY")
        )
        self.parser = JsonOutputParser()
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a Game Production Governance AI. Analyze discrepancies between code and documentation. Always respond with valid JSON only, no extra text."),
            ("user", "{input}")
        ])
        self.chain = self.prompt | self.llm | self.parser

    def validate_risk(self, commit_hash, commit_message):
        """
        Performs hybrid GraphRAG reasoning to detect risks:
        1. Relational traversal (explicit links: Commit → Ticket → Requirement)
        2. Semantic retrieval via Neo4jVector (implicit GDD matches by meaning)
        3. Historical Context (previous risks in the same files)
        """
        # Path 1: Explicit relational context (now filtered by modified files)
        relational_context = self._get_relational_context(commit_hash)

        # Path 2: Semantic context via LangChain Neo4jVector retriever
        semantic_docs = self.retriever.invoke(commit_message)

        # Path 3: Historical risks for the files touched in this commit
        history = self._get_historical_risks(commit_hash)

        if not relational_context and not semantic_docs:
            return {"status": "error", "message": "No graph context found for commit."}

        validation_prompt = self._build_validation_prompt(relational_context, semantic_docs, history)
        risk_report = self.chain.invoke({"input": validation_prompt})
        
        self._log_risk_to_graph(commit_hash, risk_report)

        return risk_report

    def _get_historical_risks(self, commit_hash):
        """Fetches previous RiskFlags for any file touched in the current commit."""
        query = """
        MATCH (c:Commit {hash: $hash})-[:MODIFIED]->(f)
        MATCH (f)<-[:DETECTED_IN]-(old_rf:RiskFlag)
        RETURN collect(DISTINCT {
            category: old_rf.category,
            findings: old_rf.findings,
            score: old_rf.score
        }) as history
        """
        result = self.db.query(query, {"hash": commit_hash})
        return result[0]['history'] if result else []

    def _get_relational_context(self, commit_hash):
        """
        Explicit relational traversal filtered by files modified in this commit.
        """
        query = """
        MATCH (c:Commit {hash: $hash})
        OPTIONAL MATCH (c)-[:ASSOCIATED_WITH]->(t:Ticket)
        OPTIONAL MATCH (t)-[:IMPLEMENTS]->(r:Requirement)
        OPTIONAL MATCH (c)-[:MODIFIED]->(f)
        OPTIONAL MATCH (f)-[:ATTACHED_TO]->(n:Node)-[:BELONGS_TO]->(s:Scene)
        WITH c, t, r, collect(DISTINCT f.path) as modified_paths, collect(DISTINCT {node: n.name, type: n.type, scene: s.path}) as architecture
        RETURN {
            commit_hash: c.hash, 
            ticket_id: t.id, 
            requirement: {id: r.req_id, text: r.text},
            modified_files: modified_paths,
            architecture_context: architecture
        } as context
        """
        result = self.db.query(query, {"hash": commit_hash})
        return result[0]['context'] if result else {}

    def _build_validation_prompt(self, relational_context, semantic_docs, history):
        """
        Formats relational, semantic, and historical graph data for LLM interpretation.
        """
        semantic_texts = [doc.page_content for doc in semantic_docs]

        return f"""
        Analyze the following graph data for a Godot game project:

        RELATIONAL CONTEXT (Directly related to this commit):
        {json.dumps(relational_context, default=str)}

        SEMANTIC DOCUMENTATION MATCHES (Related GDD sections):
        {json.dumps(semantic_texts)}

        HISTORICAL RISKS (Previous issues in these same files):
        {json.dumps(history)}
        
        TASK: Identify alignment between implementation and intent.
        
        DETECT:
        1. Scope Creep: Features not in the Ticket or GDD.
        2. Architectural Drift: Godot smells like 'Signal Spaghetti' or improper node types.
        3. Technical Debt: Violations of the project's philosophy.
        4. Recurring Issues: Is this a problem that was flagged before?
        
        OUTPUT STRICTLY IN JSON:
        {{
            "risk_score": 0-10,
            "category": "Scope Creep | Architectural Degradation | Functional Regression",
            "findings": "Summary of discrepancies",
            "evidence_paths": ["path/to/script.gd", "path/to/scene.tscn"],
            "violated_req_id": "REQ-XXX",
            "action_required": "Refactor / PO Review / Approval"
        }}
        """

    def _log_risk_to_graph(self, commit_hash, report):
        """Records findings as RiskFlag nodes and links them to offending assets and requirements."""
        query = """
        MATCH (c:Commit {hash: $hash})
        CREATE (rf:RiskFlag {
            score: $score, 
            category: $cat, 
            findings: $find,
            timestamp: datetime()
        })
        MERGE (c)-[:HAS_RISK]->(rf)
        
        WITH rf
        UNWIND $evidence as path
        OPTIONAL MATCH (f {path: path})
        WHERE f:Script OR f:Scene
        FOREACH (i IN CASE WHEN f IS NOT NULL THEN [1] ELSE [] END |
            MERGE (rf)-[:DETECTED_IN]->(f)
        )
        
        WITH rf
        OPTIONAL MATCH (r:Requirement {req_id: $req_id})
        FOREACH (i IN CASE WHEN r IS NOT NULL THEN [1] ELSE [] END |
            MERGE (rf)-[:VIOLATES]->(r)
        )
        """
        self.db.query(query, {
            "hash": commit_hash,
            "score": report.get('risk_score', 0),
            "cat": report.get('category', 'Unknown'),
            "find": report.get('findings', 'No findings'),
            "evidence": report.get('evidence_paths', []),
            "req_id": report.get('violated_req_id', '')
        })

    def close(self):
        self.db.close()