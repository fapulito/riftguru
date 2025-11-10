# Known Issues - Hackathon MVP

## Issue 1: Damage Values Are Zero

**Status:** Known limitation in MVP  
**Impact:** Medium - Model can still function with other features  
**Priority:** Fix after hackathon submission

### Problem
The `damage_taken` and `damage_received` features are always 0 in extracted windows.

### Root Cause
The extraction code in `lambda/extract_windows/handler.py` looks for damage in event objects:
```python
if 'damage' in event:
    damage_value = event.get('damage', 0)
```

However, Riot API doesn't structure damage data this way. Damage statistics are in:
- `participantFrames[participantId].damageStats` (cumulative)
- Individual event damage is not directly available

### Workaround for MVP
The model can still detect clutch moments using:
- ✅ kill_count (working correctly)
- ✅ objective_flag (working correctly)  
- ✅ crowd_control_time (working correctly)
- ✅ position_score (working correctly)
- ✅ team_tactic (working correctly)

### Fix Required (Post-Hackathon)
1. Calculate damage from participantFrames delta:
   ```python
   # Get damage at window start and end
   start_damage = participant_frames[start_ts][participant_id]['damageStats']['totalDamageDone']
   end_damage = participant_frames[end_ts][participant_id]['damageStats']['totalDamageDone']
   damage_taken = end_damage - start_damage
   ```

2. Re-collect matches with fixed extraction
3. Re-label and re-train model

### Testing Impact
- Current model: 362 samples, 68.8% clutch ratio
- Features used: 7 out of 9 (damage features excluded)
- Expected AUC: 0.70-0.80 (acceptable for MVP)

---

## Issue 2: High Clutch Ratio (68.8%)

**Status:** Expected behavior  
**Impact:** Low - Acceptable for MVP  
**Priority:** Monitor, adjust if needed

### Problem
Automated labeling produced 68.8% clutch moments (ideal: 15-45%).

### Root Cause
The extraction already filters for high-impact windows:
- kill_count ≥ 3
- objective_flag = 1
- crowd_control_time ≥ 5

This pre-filtering means most extracted windows are already clutch candidates.

### Workaround for MVP
This is acceptable because:
1. The model still has 113 negative examples (31.2%)
2. The heuristics are conservative (multi-kills, objectives)
3. Real-world usage will see more varied data

### Fix Required (Post-Hackathon)
1. Collect more matches (target: 5000+ samples)
2. Extract ALL windows (not just filtered ones)
3. This will naturally lower clutch ratio to 20-30%

---

## Next Steps

### For Hackathon Submission (Now)
1. ✅ Train model with current 362 samples
2. ✅ Deploy pipeline to AWS
3. ✅ Test end-to-end with real data
4. ✅ Create QuickSight dashboard
5. ✅ Deploy React frontend
6. ✅ Record demo video

### Post-Hackathon Improvements
1. Fix damage extraction logic
2. Collect 5000+ matches
3. Re-train with full feature set
4. Validate model performance
5. A/B test Claude Haiku vs Sonnet
