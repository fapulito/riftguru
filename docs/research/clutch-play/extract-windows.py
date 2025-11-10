def extract_windows(timeline):
    frames = timeline["frames"]
    windows = []
    for i in range(0, len(frames)-60, 30):  # 30‑s windows, step 1 s
        start_ts = frames[i]["timestamp"]
        end_ts = start_ts + 30000
        window_events = [e for e in frames[i]["events"] if e["timestamp"] <= end_ts]
        # Build feature vector
        wf = {
            "kill_count": sum(1 for e in window_events if e["type"]=="CHAMPION_KILL"),
            "death_count": sum(1 for e in window_events if e["type"]=="CHAMPION_DEATH"),
            "damage_taken": sum(e.get("damage",0) for e in window_events),
            # ... add other aggregates
        }
        windows.append((start_ts, wf))
    return windows
