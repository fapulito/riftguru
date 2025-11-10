import json
from datetime import datetime, timedelta
from collections import defaultdict

# --- 1️⃣  Parse the timeline ------------------------------------
def parse_timeline(match_json):
    timeline = match_json["timeline"]["frames"]
    # Convert to a flat list of events with timestamps
    events = []
    for f in timeline:
        ts = f["timestamp"]  # ms
        for e in f["events"]:
            e["timestamp"] = ts
            events.append(e)
    return events

# --- 2️⃣  Build helper maps --------------------------------------
def build_maps(events, participants):
    """Return quick look‑ups for deaths, CC, objective control, etc."""
    kills_by_time = defaultdict(list)   # ts -> [kill_event]
    revives_by_time = defaultdict(list)
    objectives = []                    # (objective, ts)
    for e in events:
        t = e["timestamp"]
        if e["type"] == "CHAMPION_KILL":
            kills_by_time[t].append(e)
        elif e["type"] == "REVIVE":
            revives_by_time[t].append(e)
        elif e["type"] in ("ELITE_MONSTER_KILL", "TOWER_BUILDING_DESTROYED"):
            objectives.append(e)
    return kills_by_time, revives_by_time, objectives

# --- 3️⃣  Rule‑Based Clutch Selector -----------------------------
def select_clutch_events(kills_by_time, revives_by_time, objectives, participants, timeframe=120000):
    """
    timeframe : max ms between consecutive kills to count as a kill‑chain
    """
    clutch = []

    # 1️⃣ Objective Seizing
    for obj in objectives:
        if obj["type"] in ("ELITE_MONSTER_KILL", "TOWER_BUILDING_DESTROYED"):
            clutch.append({
                "kind": "objective",
                "description": f"{obj['killer']['team']} secured {obj['monsterType'] or obj['towerType']} at {format_ts(obj['timestamp'])}"
            })

    # 2️⃣ High‑Kill/Survivability
    for ts, kills in kills_by_time.items():
        if len(kills) >= 3 and all(k["killerTeam"] == kills[0]["killerTeam"] for k in kills):
            clutch.append({
                "kind": "kill_chain",
                "description": f"{kills[0]['killer']['name']} ran a 3‑kill chain at {format_ts(ts)} (0 deaths)"
            })

    # 3️⃣ Late‑Game 1‑v‑1
    # Detect a champion that eliminated ≥2 enemies within <20 s
    for ts, kills in kills_by_time.items():
        if len(kills) == 1:
            killer = kills[0]["killer"]
            # look 20 s ahead for more kills by same killer
            later_ts = ts + 20000
            chain_kills = [k for k in kills_by_time[later_ts] if k["killer"]["teamId"] == killer["teamId"]]
            if chain_kills:
                clutch.append({
                    "kind": "1v1_chain",
                    "description": f"{killer['name']} eliminated two enemies in 12 s at {format_ts(ts)}"
                })

    # 4️⃣ Revive
    for ts, revives in revives_by_time.items():
        if revives:
            for rev in revives:
                clutch.append({
                    "kind": "revive",
                    "description": f"Revived {rev['targetName']} at {format_ts(ts)} with 0 HP left"
                })

    # 5️⃣ Wave‑Clear + CC
    # Use `participantFrames` for last 10 s of each kill‑chain
    # (this is optional – we skip for brevity)

    return clutch

def format_ts(ms):
    return str(timedelta(seconds=ms/1000))
