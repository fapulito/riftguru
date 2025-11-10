fetch_matches  -->  process_matches
                 |--  extract_windows (rule‑based + ML)
                 |--  predict_clutch (Lambda)
                 |--  cluster_by_team (optional)
                 |--  enrich_with_narratives (Bedrock Chat)
                 |--  generate_recap + image (Bedrock)
                 |--  update_dashboard (QuickSight)
