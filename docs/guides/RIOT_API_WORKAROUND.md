# Riot API Workaround Guide

## The Problem

Riot deprecated the Summoner-V4 `by-name` endpoint. New API keys get 403 Forbidden when trying to look up summoners by name.

**Error you're seeing:**
```
403 Client Error: Forbidden for url: https://na1.api.riotgames.com/lol/summoner/v4/summoners/by-name/Doublelift
```

## The Solution

**Use the public matches collector instead!** This fetches matches from Riot's featured games (high-level matches) without needing to know specific player names.

---

## Quick Fix: Use Public Matches

```bash
# Instead of using player names, collect from featured games
python scripts/collect_public_matches.py \
  --platform na1 \
  --count 150 \
  --bucket riftguru-matches-prod
```

This will:
1. ✅ Fetch current featured games (high-level matches)
2. ✅ Extract PUUIDs from those games
3. ✅ Get match history for those players
4. ✅ Download 150+ matches with timelines
5. ✅ Store to S3

**No player names needed!**

---

## Complete Bootstrap with Workaround

### Step 1: Collect Matches (30 min)

```bash
python scripts/collect_public_matches.py \
  --platform na1 \
  --count 150
```

### Step 2: Extract Windows (5 min)

```bash
python scripts/extract_all_windows.py \
  --bucket riftguru-matches-prod \
  --output data/unlabeled_windows.json
```

### Step 3: Auto-Label (2 min)

```bash
python scripts/auto_label_windows.py \
  --input data/unlabeled_windows.json \
  --output data/labeled_windows.json
```

### Step 4: Upload to S3 (1 min)

```bash
aws s3 cp data/labeled_windows.json \
  s3://riftguru-training-data-prod/training-windows/
```

### Step 5: Train Model (5 min)

```bash
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --output data/match_windows.csv

python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0
```

### Step 6: Deploy (10 min)

```bash
cdk deploy
```

**Done!** Total time: ~55 minutes

---

## Alternative: Use PUUIDs Directly

If you have PUUIDs (from op.gg, u.gg, or other sites):

```bash
python scripts/collect_match_data.py \
  --players "puuid1" "puuid2" "puuid3" \
  --puuids \
  --platform na1 \
  --count 50
```

### How to Get PUUIDs

1. Go to [op.gg](https://www.op.gg/)
2. Search for a player
3. Look at the URL: `https://www.op.gg/summoners/na/PlayerName-NA1`
4. The PUUID is in the page source or API calls

Or use this Python snippet:

```python
from riot_api_client import RiotAPIClient

client = RiotAPIClient()

# Use Account-V1 API with Riot ID (game_name#tag)
account = client.get_account_by_riot_id(
    game_name="Doublelift",
    tag_line="NA1",
    region="americas"
)

if account:
    print(f"PUUID: {account['puuid']}")
```

---

## Why This Happens

Riot is migrating to the new Riot ID system (game_name#tagline) and deprecating old endpoints. New API keys don't have access to legacy endpoints.

**Old (deprecated):**
```
GET /lol/summoner/v4/summoners/by-name/{summonerName}
```

**New (works):**
```
GET /riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}
GET /lol/spectator/v4/featured-games
```

---

## Bootstrap Will Work!

**Yes, the bootstrap will work with the workaround!**

Just use the public matches collector:

```bash
# Modified bootstrap command
python scripts/collect_public_matches.py --count 150
python scripts/extract_all_windows.py
python scripts/auto_label_windows.py
# ... rest of the pipeline works normally
```

Or manually run each step as shown above.

---

## Summary

✅ **Solution**: Use `collect_public_matches.py` instead of player names  
✅ **Works**: Gets high-quality matches from featured games  
✅ **No changes needed**: Rest of pipeline works exactly the same  
✅ **Time**: ~55 minutes total (same as before)  

The 403 error doesn't block you - just use the workaround script!
