import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

class Neo4jManager:
    """
    Gestiona la conexión y el esquema del "Shared Brain" (Knowledge Graph) 
    para el Agile Co-Pilot.
    """
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI")
        self.user = os.getenv("NEO4J_USER")
        self.password = os.getenv("NEO4J_PASSWORD")
        self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))

    def close(self):
        self.driver.close()

    def query(self, cypher_query, parameters=None):
        """Executes a Cypher query and returns the results."""
        with self.driver.session() as session:
            result = session.run(cypher_query, parameters)
            return [record for record in result]

    def init_schema(self):
        """Initializes constraints and indexes for data integrity and GraphRAG."""
        
        # 1. Restricciones Únicas (Para evitar nodos duplicados)
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Scene) REQUIRE s.path IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (sc:Script) REQUIRE sc.path IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (r:Requirement) REQUIRE r.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (t:Ticket) REQUIRE t.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Commit) REQUIRE c.hash IS UNIQUE"
        ]
        
        for query in constraints:
            try:
                self.query(query)
            except Exception as e:
                print(f"Constraint initialization error: {e}")

        # 2. Vector Index for GraphRAG
        # sentence-transformers/all-MiniLM-L6-v2 generates 384-dimensional vectors.
        vector_index_query = """
        CREATE VECTOR INDEX documentation_embeddings IF NOT EXISTS
        FOR (r:Requirement)
        ON (r.embedding)
        OPTIONS {indexConfig: {
         `vector.dimensions`: 384,
         `vector.similarity_function`: 'cosine'
        }}
        """
        try:
            self.query(vector_index_query)
            print("Vector Index 'documentation_embeddings' initialized successfully.")
        except Exception as e:
            print(f"Vector Index initialization error: {e}")

        print("Neo4j Schema Initialized (Constraints & Vector Indexes).")

    # --- RELATIONSHIP METHODS (The "Legibility" Layer) ---

    def link_commit_to_ticket(self, commit_hash, ticket_id):
        """Links GitHub execution to ClickUp process[cite: 222]."""
        q = """
        MATCH (c:Commit {hash: $hash}), (t:Ticket {id: $tid})
        MERGE (c)-[:ASSOCIATED_WITH]->(t)
        """
        self.query(q, {"hash": commit_hash, "tid": ticket_id})

    def link_script_to_node(self, script_path, scene_path, node_name):
        """Maps GDScript logic to a specific Godot Scene Node[cite: 222]."""
        q = """
        MATCH (sc:Script {path: $spath}), (s:Scene {path: $scene_path})
        MERGE (sc)-[:ATTACHED_TO {node: $node_name}]->(s)
        """
        self.query(q, {"spath": script_path, "scene_path": scene_path, "node_name": node_name})

    def link_code_to_requirement(self, file_path, req_id):
        """Traceability: Links implementation to GDD intent[cite: 222]."""
        q = """
        MATCH (f), (r:Requirement {id: $rid})
        WHERE f.path = $fpath
        MERGE (f)-[:IMPLEMENTS]->(r)
        """
        self.query(q, {"fpath": file_path, "rid": req_id})

    def create_risk_flag(self, commit_hash, risk_type, description):
        """Records Agent 2's validation results in the graph."""
        q = """
        MATCH (c:Commit {hash: $hash})
        CREATE (f:RiskFlag {type: $type, detail: $desc, timestamp: datetime()})
        MERGE (c)-[:HAS_RISK]->(f)
        """
        self.query(q, {"hash": commit_hash, "type": risk_type, "desc": description})

if __name__ == "__main__":
    db = Neo4jManager()
    db.init_schema()
    db.close()