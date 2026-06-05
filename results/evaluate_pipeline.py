import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
import random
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
    print("--- [Initialization] Injecting Real GDD into Neo4j ---")
    
    gdd_content = "RPG Game. Players manage a Character with stats (XP, Level, Gold, Gems) and equipment (Helmet, Armor, Boots, Weapon, Trinkets). Players engage in Combat against Monsters or Friends using Skills and Abilities defined in a Skill Tree. Core entities (Character, Monster, Equipment) must be Godot Resources. Combat resolution compares player stats against enemies. Code should have clean boundaries, modular equipment definitions, and avoid global state or signal spaghetti."
    
    embedder = SentenceTransformer("all-MiniLM-L6-v2")
    gdd_vector = embedder.encode(gdd_content).tolist()
    
    query = """
    MERGE (r:Requirement {req_id: 'GDD-CORE'})
    SET r.title = 'Core Game Loop', r.text = $content, r.embedding = $vector
    """
    
    real_tickets = [
        ("86d2cjbht", "Skill Tree"), ("86d2cjbj4", "Check Skills"), ("86d2cjbmq", "Upgrade Skill"),
        ("86d2cjbnc", "Combat"), ("86d2cjbpc", "Decide Monster"), ("86d2cjbq2", "Character"),
        ("86d2cjbrn", "Select Main Object"), ("86d2cjbrw", "Select Name"), ("86d2cjc62", "Monsters"),
        ("86d2cjc76", "Character Customization"), ("86d2cjc9p", "Character Inventory"),
        ("86d2cjcb7", "Check XP"), ("86d2cjcbn", "Check Weapon"), ("86d2cjccd", "Check Trinkets"),
        ("86d2cjcdk", "Check Stats"), ("86d2cjcfa", "Social"), ("86d2cjcfq", "Combat Friend"),
        ("86d2cjcgc", "Winner decision"), ("86d2cjcrc", "Friend List"), ("86d2cjd48", "Compare Stats vs Player"),
        ("86d2cjd6q", "Check Abilities"), ("86d2cjdb3", "Check Helmet"), ("86d2cjdb6", "Check Boots"),
        ("86d2cjdba", "Check Armor"), ("86d2cjddr", "Armory"), ("86d2cjdex", "Define Helmet Stats"),
        ("86d2cjdf4", "Define Armor Stats"), ("86d2cjdfg", "Define Boots Stats"), ("86d2cjdfy", "Define Abilities"),
        ("86d2cjdgq", "Define Weapon"), ("86d2cjdnd", "Define Skills"), ("86d2cjdng", "Define Trinkets"),
        ("86d2cje35", "Check Gold"), ("86d2cje3g", "Check Gems"), ("86d2cje52", "Check Level"),
        ("86d2cjhk8", "Use Abilities"), ("86d2f7u9a", "Generate Names"), ("86d2f7u9e", "Define Types"),
        ("86d2f7u9j", "Define Tags"), ("86d2f7unf", "Traits"), ("86d2f7unn", "Get Skill"),
        ("86d2f7unq", "Get Personality")
    ]
    
    for idx, (tid, title) in enumerate(real_tickets):
        query += f"\nMERGE (t{idx}:Ticket {{id: '{tid}'}}) SET t{idx}.title = '{title}' MERGE (t{idx})-[:IMPLEMENTS]->(r)"
        
    db.query(query, {"content": gdd_content, "vector": gdd_vector})
    print(f"Successfully injected GDD and {len(real_tickets)} Real Tickets.")

def main():
    db = Neo4jManager()
    clean_database(db)
    inject_methodology_context(db)
    
    scenarios = [
        {"commit_hash": "c-001", "ticket_id": "86d2cjbht", "message": "Implement Skill Tree UI", "files": {"skill_tree.gd": "extends Control\nfunc unlock(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-002", "ticket_id": "86d2cjbj4", "message": "Check Skills globally", "files": {"check_skills.gd": "var current_skills = [] # Global state violation"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-003", "ticket_id": "86d2cjbmq", "message": "Upgrade Skill logic", "files": {"upgrade.gd": "extends Node\nfunc level_up(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-004", "ticket_id": "86d2cjbnc", "message": "Combat system basics", "files": {"combat.gd": "extends Node\nfunc start(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-005", "ticket_id": "86d2cjbpc", "message": "Decide monster spawn", "files": {"spawn.gd": "extends Node\nfunc spawn_alien(): pass # Aliens out of scope for fantasy RPG"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-006", "ticket_id": "86d2cjbq2", "message": "Character resource", "files": {"character.gd": "extends Resource\nvar level = 1"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-007", "ticket_id": "86d2cjbrn", "message": "Select Main Object hardcoded path", "files": {"selector.gd": "func sel(): return get_node('../../Main')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-008", "ticket_id": "86d2cjbrw", "message": "Select Character Name", "files": {"name_ui.gd": "extends Control"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-009", "ticket_id": "86d2cjc62", "message": "Monsters resource", "files": {"monster.gd": "extends Resource\nvar hp = 100"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-010", "ticket_id": "86d2cjc76", "message": "Character Customization microtransactions", "files": {"customizer.gd": "func buy_skin(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-011", "ticket_id": "86d2cjc9p", "message": "Character Inventory", "files": {"inventory.gd": "extends Resource\nvar items = []"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-012", "ticket_id": "86d2cjcb7", "message": "Check XP changes combat stats", "files": {"xp.gd": "func add_xp(): monster_hp -= 10 # XP shouldn't deal damage directly"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-013", "ticket_id": "86d2cjcbn", "message": "Check Weapon logic", "files": {"weapon_check.gd": "extends Node"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-014", "ticket_id": "86d2cjccd", "message": "Check Trinkets tight coupling", "files": {"trinket.gd": "const Weapon = preload('weapon.gd') # circular dep"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-015", "ticket_id": "86d2cjcdk", "message": "Check Stats", "files": {"stats_ui.gd": "extends Control"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-016", "ticket_id": "86d2cjcfa", "message": "Social Discord integration", "files": {"discord.gd": "func send(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-017", "ticket_id": "86d2cjcfq", "message": "Combat Friend PvP logic", "files": {"pvp.gd": "extends Node"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-018", "ticket_id": "86d2cjcgc", "message": "Winner decision numeric override", "files": {"winner.gd": "func win(): return randf() > 0.5 # random rather than stats"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-019", "ticket_id": "86d2cjcrc", "message": "Friend List UI", "files": {"friends.gd": "extends Control"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-020", "ticket_id": "86d2cjd48", "message": "Compare Stats vs Player global", "files": {"compare.gd": "var global_p1; var global_p2"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-021", "ticket_id": "86d2cjd6q", "message": "Check Abilities", "files": {"abilities.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-022", "ticket_id": "86d2cjdb3", "message": "Check Helmet blockchain NFT", "files": {"nft.gd": "func mint(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-023", "ticket_id": "86d2cjdb6", "message": "Check Boots speed hack", "files": {"boots.gd": "func move(): speed = 99999"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-024", "ticket_id": "86d2cjdba", "message": "Check Armor", "files": {"armor.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-025", "ticket_id": "86d2cjddr", "message": "Armory UI manager", "files": {"armory.gd": "extends Control"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-026", "ticket_id": "86d2cjdex", "message": "Define Helmet Stats direct scene manipulation", "files": {"helmet_def.gd": "func set(): get_tree().root.get_node('Player').helmet = self"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-027", "ticket_id": "86d2cjdf4", "message": "Define Armor Stats", "files": {"armor_stats.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-028", "ticket_id": "86d2cjdfg", "message": "Define Boots Stats with Twitch chat", "files": {"twitch_boots.gd": "func on_msg(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-029", "ticket_id": "86d2cjdfy", "message": "Define Abilities regression", "files": {"ability_def.gd": "func damage(): return 0 # Deals 0 damage"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-030", "ticket_id": "86d2cjdgq", "message": "Define Weapon", "files": {"weapon.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-031", "ticket_id": "86d2cjdnd", "message": "Define Skills singleton", "files": {"skills_global.gd": "extends Node # Autoload for all skills"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-032", "ticket_id": "86d2cjdng", "message": "Define Trinkets", "files": {"trinket_def.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-033", "ticket_id": "86d2cje35", "message": "Check Gold integration with Ads", "files": {"gold_ads.gd": "func watch_ad(): gold += 100"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-034", "ticket_id": "86d2cje3g", "message": "Check Gems logic", "files": {"gems.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-035", "ticket_id": "86d2cje52", "message": "Check Level down level bug", "files": {"level.gd": "func up(): level -= 1"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-036", "ticket_id": "86d2cjhk8", "message": "Use Abilities controller", "files": {"use_ab.gd": "extends Node"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-037", "ticket_id": "86d2f7u9a", "message": "Generate Names spaghetti", "files": {"names.gd": "func gen(): get_tree().call_group('ui', 'update_name')"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-038", "ticket_id": "86d2f7u9e", "message": "Define Types", "files": {"types.gd": "extends Resource"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-039", "ticket_id": "86d2f7u9j", "message": "Define Tags with VR", "files": {"tags_vr.gd": "func open_vr(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-040", "ticket_id": "86d2f7unf", "message": "Traits always negative bug", "files": {"traits.gd": "func buff(): return -10"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-041", "ticket_id": "86d2f7unn", "message": "Get Skill direct load", "files": {"get_skill.gd": "func s(): return load('res://sk.gd')"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-042", "ticket_id": "86d2f7unq", "message": "Get Personality global state", "files": {"personality.gd": "var current = 'bold'"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-043", "ticket_id": "", "message": "Quick fix to combat stats", "files": {"combat.gd": "func fix(): pass"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-044", "ticket_id": "", "message": "Add battle pass system", "files": {"battle_pass.gd": "extends Node"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-045", "ticket_id": "", "message": "Hardcoded UI scale for mobile", "files": {"ui.gd": "scale = Vector2(0.5, 0.5)"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-046", "ticket_id": "", "message": "Bypass combat for fast testing", "files": {"combat.gd": "func resolve(): return true"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
        {"commit_hash": "c-047", "ticket_id": "", "message": "Update README docs", "files": {"README.md": "Updated"}, "ground_truth_category": "Aligned", "ground_truth_risk": 0},
        {"commit_hash": "c-048", "ticket_id": "", "message": "Add multiplayer voice chat", "files": {"voice.gd": "func mic(): pass"}, "ground_truth_category": "Scope Creep", "ground_truth_risk": 1},
        {"commit_hash": "c-049", "ticket_id": "", "message": "Global inventory singleton", "files": {"global_inv.gd": "var items = []"}, "ground_truth_category": "Architectural Degradation", "ground_truth_risk": 1},
        {"commit_hash": "c-050", "ticket_id": "", "message": "Always drop legendaries", "files": {"loot.gd": "func drop(): return 'legendary'"}, "ground_truth_category": "Functional Regression", "ground_truth_risk": 1},
    ]

    print("\n==================================================")
    print(f" EXECUTING METHODOLOGY EXPERIMENTAL SETUP (N={len(scenarios)})")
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
    # ClickUp mocks removed to allow actual task creation and updates

    for idx, sc in enumerate(scenarios):
        print(f"--- Running Scenario {idx+1}/{len(scenarios)}: {sc['ground_truth_category']} ---")
        
        t_start = time.time()
        mapper.process_commit(sc["commit_hash"], sc["files"])
        if sc.get("ticket_id"):
            db.query("MATCH (c:Commit {hash: $hash}), (t:Ticket {id: $tid}) MERGE (c)-[:ASSOCIATED_WITH]->(t)", {"hash": sc["commit_hash"], "tid": sc["ticket_id"]})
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
        
        if idx < len(scenarios) - 1:
            delay = random.uniform(3.5, 7.5)
            print(f"[Pacing] Sleeping for {delay:.1f} seconds to simulate human activity and avoid API rate limits...")
            time.sleep(delay)

    db.close()
    
    print("==================================================")
    print(f" METHODOLOGY EVALUATION RESULTS (N={len(scenarios)})")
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
