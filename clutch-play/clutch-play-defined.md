# Clutch‑Play Selection – A Deep‑Dive
## The clutch‑play module is the “story‑teller” of Rift Rewind. It turns raw match JSON into short, game‑impactful narratives that the Bedrock coach can use to create a compelling highlight reel.
### Below is a complete specification that you can drop straight into your Lambda‑/Step‑Functions pipeline or copy‑paste into a SageMaker notebook for experimentation.

1. What Constitutes a “Clutch Play”?
Dimension	Typical Event	Why it matters
Objective Seizing	“Team X captured Baron/Dragon/Tower at 25:32”	Objectives shift the map advantage.
High‑Kill/Survivability	“3‑Kill at 12:04 on Nexus, 0 deaths”	3‑kill chains in 30 s are hard to beat.
Late‑Game 1‑v‑1	“A champion eliminated two enemies in 12 s”	Shows individual skill under pressure.
Rescue/Revive	“Revived a teammate at 19:17 with 0 HP remaining”	Saves the team from imminent loss.
Wave‑Clear + CC	“Cleared 4 waves, applied crowd‑control to 3 enemies”	Demonstrates mechanical precision.
Timing / Positioning	“Initiated a skirmish at the river, ended in 2‑vs‑1 win”	Good timing is a game‑changing decision.

Rule of thumb:
A clutch event is a single match‑timeline snippet that satisfies ≥ 2 of the dimensions above or is a critical win‑contributing event (e.g., “Secured the first kill of the fight that led to an objective”).

