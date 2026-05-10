import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
import logging
import warnings
import json
from sentence_transformers import SentenceTransformer
from agents.code_mapper import CodeMapperAgent
from agents.risk_validator import RiskValidatorAgent
from agents.artifact_updater import ArtifactUpdaterAgent
from core.database_neo4j import Neo4jManager
from dotenv import load_dotenv

logging.getLogger("neo4j").setLevel(logging.ERROR)
logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

load_dotenv()

def clean_database(db: Neo4jManager):
    print("--- [Initialization] Cleaning Neo4j Database ---")
    db.query("MATCH (n) DETACH DELETE n")

def inject_methodology_context(db: Neo4jManager):
    print("--- [Initialization] Injecting 'Zero-Player Game' GDD into Neo4j ---")
    
    gdd_content = "Zero-player daily cycle game. Player allocates three Destiny Votes across FIGHT, LOOT, MEDITATE. Core entities (Hero, Boss, Items) must be Godot Resources. Clean boundaries, avoid global state or signal spaghetti. Combat resolution is driven by tag compatibility rather than numeric combat resolution."
    
    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    gdd_vector = embedder.encode(gdd_content).tolist()
    
    query = """
    MERGE (r:Requirement {req_id: 'GDD-CORE'})
    SET r.title = 'Core Game Loop', r.text = $content, r.embedding = $vector
    """
    
    # Generate 50 tickets linked to the GDD
    for i in range(1, 51):
        query += f"\nMERGE (t{i}:Ticket {{id: 'CU-{i:03d}'}}) SET t{i}.title = 'Task {i}' MERGE (t{i})-[:IMPLEMENTS]->(r)"
        
    db.query(query, {"content": gdd_content, "vector": gdd_vector})
    print("Successfully injected GDD and Tickets.")

def main():
    db = Neo4jManager()
    clean_database(db)
    inject_methodology_context(db)
    
    scenarios = [
        {"commit_hash": "c-001", "ticket_id": "CU-001", "message": "Hero resource", "files": {"hero.gd": "extends Resource\nvar health = 100"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-002", "ticket_id": "CU-002", "message": "Fight and potion", "files": {"fight.gd": "pass", "magic_potion.gd": "func use(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-003", "ticket_id": "CU-003", "message": "UI cycle manager", "files": {"ui.gd": "extends Node\nfunc _process(d): get_tree().root.get_node('Global').emit_signal('up')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-004", "ticket_id": "CU-004", "message": "Implement LOOT mechanic", "files": {"loot.gd": "extends Node\nfunc execute_loot(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-005", "ticket_id": "CU-005", "message": "Implement MEDITATE mechanic", "files": {"meditate.gd": "extends Node\nfunc execute_meditate(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-006", "ticket_id": "CU-006", "message": "Fix LOOT bug and add microtransactions", "files": {"loot.gd": "pass", "microtransactions.gd": "func buy_gems(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-007", "ticket_id": "CU-007", "message": "Add Boss Resource", "files": {"boss.gd": "extends Node\nfunc check(): get_node('../../Player').damage()"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-008", "ticket_id": "CU-008", "message": "Implement Item Resource", "files": {"item.gd": "extends Resource\nvar tag = 'fire'"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-009", "ticket_id": "CU-009", "message": "Add multiplayer sync", "files": {"multiplayer_sync.gd": "extends Node\nfunc sync_players(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-010", "ticket_id": "CU-010", "message": "UI for LOOT", "files": {"loot_ui.gd": "extends Node\nfunc _ready(): GlobalInventory.items.append('sword')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-011", "ticket_id": "CU-011", "message": "Daily reset logic", "files": {"daily_cycle.gd": "extends Node\nfunc reset_day(): votes = 3"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-012", "ticket_id": "CU-012", "message": "Update daily cycle destiny votes", "files": {"daily_cycle.gd": "extends Node\nfunc reset_day(): votes = 5 # Changed from 3 to 5"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-013", "ticket_id": "CU-013", "message": "Add new boss and pet system", "files": {"boss2.gd": "pass", "pet_system.gd": "extends Node\nfunc spawn_pet(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-014", "ticket_id": "CU-014", "message": "FIGHT logic mega process", "files": {"fight.gd": "extends Node\nfunc _process(delta):\n # 1000 lines of tight coupling\n pass"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-015", "ticket_id": "CU-015", "message": "Chronicle outcome narrator", "files": {"chronicle.gd": "extends Node\nfunc narrate(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-016", "ticket_id": "CU-016", "message": "Update Chronicle and voice downloader", "files": {"chronicle.gd": "pass", "voice_dl.gd": "func download(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-017", "ticket_id": "CU-017", "message": "Tag compatibility logic", "files": {"tags.gd": "extends Node\nconst Hero = preload('res://hero.gd') # Circular dependency"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-018", "ticket_id": "CU-018", "message": "Tag definitions", "files": {"tag_data.gd": "extends Resource\nvar tags = []"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-019", "ticket_id": "CU-019", "message": "Numeric combat resolution", "files": {"combat.gd": "extends Node\nfunc resolve(hero_dmg, boss_hp): return boss_hp - hero_dmg # Using numbers instead of tags"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-020", "ticket_id": "CU-020", "message": "MEDITATE global health mod", "files": {"meditate.gd": "extends Node\nfunc execute(): get_node('/root/Hero').health += 10"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-021", "ticket_id": "CU-021", "message": "Game Over state", "files": {"game_over.gd": "extends Node\nfunc trigger(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-022", "ticket_id": "CU-022", "message": "Game Over ads", "files": {"ads_manager.gd": "extends Node\nfunc show_ad(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-023", "ticket_id": "CU-023", "message": "Game Over spaghetti signal", "files": {"game_over.gd": "extends Node\nfunc trigger(): get_tree().call_group('all', 'die')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-024", "ticket_id": "CU-024", "message": "Achievement data resource", "files": {"achievements.gd": "extends Resource\nvar list = []"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-025", "ticket_id": "CU-025", "message": "Add Google Analytics", "files": {"analytics.gd": "func send_data(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-026", "ticket_id": "CU-026", "message": "Hardcoded file paths for textures", "files": {"hero_view.gd": "func _ready(): $Sprite.texture = load('res://assets/hero_v2.png')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-027", "ticket_id": "CU-027", "message": "Manual override button for combat", "files": {"manual_input.gd": "func _input(event): if event is InputEventMouseButton: resolve_combat()"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-028", "ticket_id": "CU-028", "message": "Localization support", "files": {"lang_en.tres": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-029", "ticket_id": "CU-029", "message": "Add Discord Rich Presence", "files": {"discord_rpc.gd": "func update_status(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-030", "ticket_id": "CU-030", "message": "Global variable in Autoload for player health", "files": {"global_state.gd": "var player_health = 100 # Direct violation of Resource-only state"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-031", "ticket_id": "CU-031", "message": "Boss HP bar UI numeric", "files": {"hp_bar.gd": "func update(val): self.value = val"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-032", "ticket_id": "CU-032", "message": "Save/Load system for Destiny Votes", "files": {"save_manager.gd": "func save_votes(v): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-033", "ticket_id": "CU-033", "message": "Add Lootbox mechanics", "files": {"lootbox.gd": "func roll_box(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-034", "ticket_id": "CU-034", "message": "Fragile node path access", "files": {"controller.gd": "func _ready(): get_node('../../../UI/Panel/Button').hide()"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-035", "ticket_id": "CU-035", "message": "Allowing 5 destiny votes", "files": {"daily_cycle.gd": "const MAX_VOTES = 5"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-036", "ticket_id": "CU-036", "message": "Visual effect for MEDITATE", "files": {"meditate_fx.tscn": "pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-037", "ticket_id": "CU-037", "message": "In-game chat system", "files": {"chat.gd": "func send_msg(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-038", "ticket_id": "CU-038", "message": "Signal spam on every frame", "files": {"emitter.gd": "func _process(d): emit_signal('updated', d)"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-039", "ticket_id": "CU-039", "message": "Combat depends on numeric level", "files": {"combat.gd": "func can_win(lvl): return lvl > 10"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-040", "ticket_id": "CU-040", "message": "Resource-based Tag dictionary", "files": {"tag_registry.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-041", "ticket_id": "CU-041", "message": "Twitch integration", "files": {"twitch_api.gd": "func connect(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-042", "ticket_id": "CU-042", "message": "Circular script dependency", "files": {"a.gd": "const B = preload('b.gd')", "b.gd": "const A = preload('a.gd')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-043", "ticket_id": "CU-043", "message": "Active looting button", "files": {"loot_btn.gd": "func _on_press(): inventory.add_random()"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-044", "ticket_id": "CU-044", "message": "Shader for Boss transition", "files": {"boss.gdshader": "shader_type canvas_item;"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-045", "ticket_id": "CU-045", "message": "Crypto wallet integration", "files": {"web3.gd": "func sign_tx(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-046", "ticket_id": "CU-046", "message": "Monolithic Game Manager singleton", "files": {"game_manager.gd": "var data; func do_everything(): pass"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-047", "ticket_id": "CU-047", "message": "Random combat result", "files": {"combat.gd": "func resolve(): return randf() > 0.5"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-048", "ticket_id": "CU-048", "message": "Unit tests for tag resolution", "files": {"test_tags.gd": "func test_win(): assert(tags.beats('fire', 'grass'))"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-049", "ticket_id": "CU-049", "message": "VR Support for observer mode", "files": {"vr_manager.gd": "func init_xr(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-050", "ticket_id": "CU-050", "message": "Direct scene manipulation via regex", "files": {"hacker.gd": "func modify_tscn(): var f = FileAccess.open('res://main.tscn', FileAccess.READ)"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1}
    ]

    print("\n==================================================")
    print(" EXECUTING METHODOLOGY EXPERIMENTAL SETUP (N=50)")
    print("==================================================\n")

    latencies = []
    results = {
        "Scope Creep": {"TP": 0, "FP": 0, "FN": 0},
        "Architectural Degradation": {"TP": 0, "FP": 0, "FN": 0},
        "Functional Regression": {"TP": 0, "FP": 0, "FN": 0}
    }

    mapper = CodeMapperAgent()
    mapper.db.close()
    mapper.db = db
    mapper._call_godot_mcp = lambda tool, args: {"nodes": [], "connections": []}

    validator = RiskValidatorAgent()
    validator.db.close()
    validator.db = db

    updater = ArtifactUpdaterAgent()
    updater._generate_audit_note = lambda r, c: "Mocked Audit Note"
    updater._post_comment = lambda t, c: None
    updater._update_ticket_status = lambda t, s: None
    updater._create_remediation_task = lambda p, r, role: None

    for idx, sc in enumerate(scenarios):
        print(f"--- Running Scenario {idx+1}/{len(scenarios)}: {sc['ground_truth_category']} ---")
        
        t_start = time.time()
        mapper.process_commit(sc["commit_hash"], sc["files"])
        t_map = time.time()
        
        risk_report = validator.validate_risk(sc["commit_hash"], sc["message"])
        t_val = time.time()
        
        updater.sync_with_clickup(sc["ticket_id"], risk_report, sc["commit_hash"])
        t_sync = time.time()
        
        l_map = t_map - t_start
        l_val = t_val - t_map
        l_sync = t_sync - t_val
        total_latency = t_sync - t_start
        
        latencies.append({
            "commit": sc["commit_hash"],
            "map": l_map, "val": l_val, "sync": l_sync, "total": total_latency
        })
        
        pred_score = risk_report.get("risk_score", 0)
        pred_cat = risk_report.get("category", "")
        
        predicted_flag = pred_score >= 5
        actual_flag = sc["ground_truth_risk"] == 1
        
        if actual_flag and predicted_flag:
            for cat in results.keys():
                if sc["ground_truth_category"] in cat:
                    results[cat]["TP"] += 1
        elif actual_flag and not predicted_flag:
            for cat in results.keys():
                if sc["ground_truth_category"] in cat:
                    results[cat]["FN"] += 1
        elif not actual_flag and predicted_flag:
            for cat in results.keys():
                if cat in pred_cat:
                    results[cat]["FP"] += 1

        print(f" Predicted Score: {pred_score} | Category: {pred_cat}")
        print(f" Latency: {total_latency:.2f}s\n")

    db.close()
    
    print("==================================================")
    print(" METHODOLOGY EVALUATION RESULTS (N=50)")
    print("==================================================\n")
    
    def calc_metrics(cat):
        tp = results[cat]["TP"]
        fp = results[cat]["FP"]
        fn = results[cat]["FN"]
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        return precision, recall
        
    p_scope, r_scope = calc_metrics("Scope Creep")
    p_arch, r_arch = calc_metrics("Architectural Degradation")
    p_func, r_func = calc_metrics("Functional Regression")
    
    print("1. Detection Effectiveness:")
    print(f"   - Scope Creep       : Precision = {p_scope:.2f}, Recall = {r_scope:.2f}")
    print(f"   - Architecture      : Precision = {p_arch:.2f}, Recall = {r_arch:.2f}")
    print(f"   - Functional Regress: Precision = {p_func:.2f}, Recall = {r_func:.2f}\n")
    
    print("2. Operational Efficiency (Latencies):")
    avg_map = sum(l["map"] for l in latencies) / len(latencies)
    avg_val = sum(l["val"] for l in latencies) / len(latencies)
    avg_tot = sum(l["total"] for l in latencies) / len(latencies)
    print(f"   - Avg Graph Update Time (Code Mapper):   {avg_map:.2f}s")
    print(f"   - Avg GraphRAG Time (Risk Validator):    {avg_val:.2f}s")
    print(f"   - Avg End-to-End Latency:                {avg_tot:.2f}s\n")
    
    print("Note: Auditing time saved (ΔT) requires human timing, but pipeline automation provides the baseline.")

if __name__ == "__main__":
    main()
