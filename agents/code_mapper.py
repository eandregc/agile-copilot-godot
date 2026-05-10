'''
Agent 1 (Code Mapper)
Triggers upon a GitHub Pull Request. 
It parses the commits to map the new architecture and structural changes.
'''

import os
import json
import subprocess
from core.database_neo4j import Neo4jManager

class CodeMapperAgent:

    def __init__(self):
        self.db = Neo4jManager()

    def process_commit(self, commit_hash, files_data):
        """
        Processes modified files to update the architectural map in Neo4j.
        """
        commit_query = "MERGE (c:Commit {hash: $hash}) SET c.timestamp = datetime()"
        self.db.query(commit_query, {"hash": commit_hash})

        for file_path, _ in files_data.items():
            label = "Scene" if file_path.endswith(".tscn") else "Script"
            if file_path.endswith(".tscn"):
                self._map_scene_via_mcp(file_path)
            elif file_path.endswith(".gd"):
                self._map_script_via_mcp(file_path)
            
            # Link commit to modified file for better traceability
            link_query = f"""
            MATCH (c:Commit {{hash: $hash}})
            MERGE (f:{label} {{path: $path}})
            MERGE (c)-[:MODIFIED]->(f)
            """
            self.db.query(link_query, {"hash": commit_hash, "path": file_path})
        
        print(f"[Agent 1] Successfully mapped architecture and links for commit: {commit_hash}")

    def _call_godot_mcp(self, tool_name, args):
        """
        Executes the Godot MCP server via npx to extract deterministic architecture data.
        """
        godot_path = os.getenv("GODOT_PATH")
        
        # Formulate the JSON-RPC payload expected by the MCP standard
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": tool_name,
            "params": args
        }

        # Call the MCP server via npx
        process = subprocess.Popen(
            # CAMBIO AQUÍ: Según la documentación, el argumento es "godot-mcp-server"
            ["npx.cmd", "-y", "godot-mcp-server"], 
            env={**os.environ, "GODOT_PATH": godot_path},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        stdout_data, _ = process.communicate(input=json.dumps(payload) + "\n")
        
        try:
            response = json.loads(stdout_data)
            return response.get("result", {})
        except json.JSONDecodeError:
            print(f"Error decoding MCP output: {stdout_data}")
            return {}

    def _map_scene_via_mcp(self, path):
        """
        Uses Godot MCP to extract hierarchical structures of .tscn files.
        """
        # Call the MCP tool responsible for parsing scenes
        parsed_data = self._call_godot_mcp("parse_scene", {"scene_path": path})
        
        nodes = parsed_data.get("nodes", [])
        connections = parsed_data.get("connections", [])
        
        self.db.query("MERGE (s:Scene {path: $path})", {"path": path})

        for node in nodes:
            node_query = """
            MATCH (s:Scene {path: $path})
            MERGE (n:Node {name: $name, type: $type, scene: $path})
            MERGE (n)-[:BELONGS_TO]->(s)
            """
            self.db.query(node_query, {
                "path": path, 
                "name": node['name'], 
                "type": node['type']
            })

            if node.get('parent') and node['parent'] != "root":
                hierarchy_query = """
                MATCH (child:Node {name: $name, scene: $path}), 
                      (parent:Node {name: $parent, scene: $path})
                MERGE (child)-[:CHILD_OF]->(parent)
                """
                self.db.query(hierarchy_query, {
                    "name": node['name'], 
                    "parent": node['parent'], 
                    "path": path
                })
            
            if node.get('script_path'):
                script_link_query = """
                MATCH (n:Node {name: $name, scene: $path}), (sc:Script {path: $spath})
                MERGE (sc)-[:ATTACHED_TO]->(n)
                """
                self.db.query(script_link_query, {
                    "name": node['name'], 
                    "path": path, 
                    "spath": node['script_path']
                })

        for conn in connections:
            conn_query = """
            MATCH (from:Node {name: $from, scene: $path}), 
                  (to:Node {name: $to, scene: $path})
            MERGE (from)-[:EMITS_SIGNAL {signal: $signal, method: $method}]->(to)
            """
            self.db.query(conn_query, {
                "from": conn['from'], 
                "to": conn['to'], 
                "signal": conn['signal'], 
                "method": conn['method'], 
                "path": path
            })

    def _map_script_via_mcp(self, path):
        """
        Uses Godot MCP to extract signals and functions from GDScript.
        """
        analysis = self._call_godot_mcp("parse_script", {"script_path": path})
        
        self.db.query("MERGE (sc:Script {path: $path})", {"path": path})

        for signal in analysis.get('signals', []):
            signal_query = """
            MATCH (sc:Script {path: $path})
            MERGE (sig:Signal {name: $name, script: $path})
            MERGE (sc)-[:DEFINES]->(sig)
            """
            self.db.query(signal_query, {"path": path, "name": signal.get('name') if isinstance(signal, dict) else signal})

    def close(self):
        self.db.close()