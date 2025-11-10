# Automated Labeling Strategies

## The Problem

You need 5000+ labeled windows to train the model, but you don't play League of Legends. Manual labeling would take 10-20 hours.

## The Solution

Use **heuristic-based automated labeling** combined with **weak supervision** to generate training labels without manual review.

---

## Strategy 1: Rule-Based Heuristics (Recommended for MVP)

Use game knowledge encoded in rules to automatically label clutch moments.

### Clutch Moment Heuristics

A window is labeled as **CLUTCH (1)** if it meets ANY of these criteria:

```python
def is_clutch_heuristic(features):
    """
    Rule-based clutch detection.
    Based on League of Legends game knowledge.
    """
    
    # Multi-kill (3+ kills in 30 seconds)
    if features['kill_count'] >= 3:
        return True
    
    # Major objective secured with kills
    if features['objective_flag'] == 1 and features['kill_count'] >= 2:
        return True
    
    # High damage output with objective
    if features['damage_taken'] >= 3000 and features['objective_flag'] == 1:
        return True
    
    # Extended crowd control with kills
    if features['crowd_control_time'] >= 5.0 and features['kill_count'] >= 2:
        return True
    
    # Team fight (coordinated play with multiple kills)
    if features['team_tactic'] == 1 and features['kill_count'] >= 2:
        return True
    
    # Aggressive positioning with high damage
    if features['position_score'] >= 0.7 and features['damage_taken'] >= 4000:
        return True
    
    return False
```

### Implementation

```python
# scripts/auto_label_windows.py
"""
Automatically label windows using heuristics.
No manual review required!
"""

import json
import pandas as pd
import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def is_clutch_heuristic(features):
    """Rule-based clutch detection."""
    
    # Extract features
    kill_count = features.get('kill_count', 0)
    objective_flag = features.get('objective_flag', 0)
    damage_taken = features.get('damage_taken', 0)
    crowd_control_time = features.get('crowd_control_time', 0)
    team_tactic = features.get('team_tactic', 0)
    position_score = features.get('position_score', 0)
    
    # Rule 1: Multi-kill (3+ kills)
    if kill_count >= 3:
        return True, "multi_kill"
    
    # Rule 2: Objective + kills
    if objective_flag == 1 and kill_count >= 2:
        return True, "objective_with_kills"
    
    # Rule 3: High damage + objective
    if damage_taken >= 3000 and objective_flag == 1:
        return True, "high_damage_objective"
    
    # Rule 4: Extended CC + kills
    if crowd_control_time >= 5.0 and kill_count >= 2:
        return True, "cc_with_kills"
    
    # Rule 5: Team fight
    if team_tactic == 1 and kill_count >= 2:
        return True, "team_fight"
    
    # Rule 6: Aggressive positioning + high damage
    if position_score >= 0.7 and damage_taken >= 4000:
        return True, "aggressive_high_damage"
    
    return False, None


def auto_label_windows(input_file, output_file, target_ratio=0.3):
    """
    Automatically label windows using heuristics.
    
    Args:
        input_file: Unlabeled windows JSON
        output_file: Output labeled windows JSON
        target_ratio: Target ratio of clutch moments (default: 30%)
    """
    
    logger.info(f"Loading windows from {input_file}")
    with open(input_file, 'r') as f:
        windows = json.load(f)
    
    logger.info(f"Loaded {len(windows)} windows")
    
    # Label each window
    labeled_windows = []
    clutch_reasons = {}
    
    for window in windows:
        features = window.get('features', {})
        is_clutch, reason = is_clutch_heuristic(features)
        
        window['label'] = 1 if is_clutch else 0
        window['label_method'] = 'heuristic'
        if reason:
            window['clutch_reason'] = reason
            clutch_reasons[reason] = clutch_reasons.get(reason, 0) + 1
        
        labeled_windows.append(window)
    
    # Calculate statistics
    clutch_count = sum(1 for w in labeled_windows if w['label'] == 1)
    clutch_ratio = clutch_count / len(labeled_windows)
    
    logger.info(f"\nLabeling Statistics:")
    logger.info(f"  Total windows: {len(labeled_windows)}")
    logger.info(f"  Clutch moments: {clutch_count} ({clutch_ratio*100:.1f}%)")
    logger.info(f"  Non-clutch: {len(labeled_windows) - clutch_count}")
    
    logger.info(f"\nClutch Reasons:")
    for reason, count in sorted(clutch_reasons.items(), key=lambda x: x[1], reverse=True):
        logger.info(f"  {reason}: {count}")
    
    # Save labeled windows
    with open(output_file, 'w') as f:
        json.dump(labeled_windows, f, indent=2)
    
    logger.info(f"\nSaved {len(labeled_windows)} labeled windows to {output_file}")
    
    return labeled_windows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=str, default='data/unlabeled_windows.json')
    parser.add_argument('--output', type=str, default='data/labeled_windows.json')
    parser.add_argument('--target-ratio', type=float, default=0.3)
    
    args = parser.parse_args()
    
    auto_label_windows(args.input, args.output, args.target_ratio)
```

---

## Strategy 2: Use Riot API Match Outcomes

Use match results to infer clutch moments.

### Logic

- **Winning team** + high impact features = likely clutch
- **Losing team** + exceptional features = clutch (comeback attempt)
- **Close games** (< 5 min difference) = more clutch moments

```python
def label_with_match_outcome(window, match_data):
    """
    Label using match outcome information.
    """
    features = window['features']
    
    # Get match outcome
    match_duration = match_data['info']['gameDuration']
    winning_team = match_data['info']['teams'][0]['win']
    
    # Close game (within last 10 minutes)
    is_late_game = window['start_timestamp'] > (match_duration - 600000)
    
    # High impact features
    high_impact = (
        features['kill_count'] >= 2 or
        features['objective_flag'] == 1 or
        features['damage_taken'] >= 2500
    )
    
    # Label as clutch if:
    # 1. Late game + high impact
    # 2. Any time + very high impact (3+ kills or major objective)
    if is_late_game and high_impact:
        return 1
    elif features['kill_count'] >= 3 or (features['objective_flag'] == 1 and features['kill_count'] >= 2):
        return 1
    
    return 0
```

---

## Strategy 3: Weak Supervision with Snorkel

Use multiple weak labeling functions and combine them.

```python
from snorkel.labeling import labeling_function, PandasLFApplier
from snorkel.labeling.model import LabelModel

# Define labeling functions
@labeling_function()
def lf_multi_kill(x):
    return 1 if x.kill_count >= 3 else 0

@labeling_function()
def lf_objective(x):
    return 1 if x.objective_flag == 1 and x.kill_count >= 1 else 0

@labeling_function()
def lf_high_damage(x):
    return 1 if x.damage_taken >= 4000 else 0

@labeling_function()
def lf_team_fight(x):
    return 1 if x.team_tactic == 1 and x.kill_count >= 2 else 0

# Apply labeling functions
lfs = [lf_multi_kill, lf_objective, lf_high_damage, lf_team_fight]
applier = PandasLFApplier(lfs=lfs)
L_train = applier.apply(df=train_df)

# Train label model to combine weak labels
label_model = LabelModel(cardinality=2, verbose=True)
label_model.fit(L_train=L_train, n_epochs=500)

# Generate probabilistic labels
labels = label_model.predict(L=L_train)
```

---

## Strategy 4: Bootstrap with Small Labeled Set

1. Use heuristics to label 1000 windows
2. Train initial model
3. Use model to label more data (pseudo-labeling)
4. Retrain with expanded dataset

```python
def bootstrap_labeling(unlabeled_windows, initial_model=None):
    """
    Bootstrap labeling process.
    """
    
    # Step 1: Label 1000 windows with heuristics
    initial_labeled = []
    for window in unlabeled_windows[:1000]:
        is_clutch, _ = is_clutch_heuristic(window['features'])
        window['label'] = 1 if is_clutch else 0
        initial_labeled.append(window)
    
    # Step 2: Train initial model
    model = train_initial_model(initial_labeled)
    
    # Step 3: Use model to label remaining windows
    for window in unlabeled_windows[1000:]:
        features = extract_features(window)
        prediction = model.predict([features])[0]
        confidence = model.predict_proba([features])[0].max()
        
        # Only use high-confidence predictions
        if confidence >= 0.8:
            window['label'] = prediction
            window['label_method'] = 'pseudo_label'
            window['confidence'] = confidence
            initial_labeled.append(window)
    
    return initial_labeled
```

---

## Recommended Approach for Your Use Case

### Phase 1: Heuristic Labeling (NOW)

```bash
# 1. Collect matches
python scripts/collect_match_data.py \
  --players "Doublelift" "Bjergsen" "Sneaky" \
  --platform na1 --count 100

# 2. Extract windows
python scripts/extract_all_windows.py

# 3. Auto-label with heuristics
python scripts/auto_label_windows.py \
  --input data/unlabeled_windows.json \
  --output data/labeled_windows.json

# 4. Upload to S3
aws s3 cp data/labeled_windows.json \
  s3://riftguru-training-data-prod/training-windows/

# 5. Train model
python scripts/train_model.py
```

**Time required**: 2-3 hours (mostly waiting for API calls)

### Phase 2: Refinement (Later)

- Collect user feedback on predictions
- Use active learning to improve labels
- Retrain monthly with new data

---

## Quality Validation

Even with automated labeling, validate quality:

```python
def validate_labels(labeled_windows):
    """
    Validate automated labels make sense.
    """
    
    # Check label distribution
    clutch_ratio = sum(w['label'] for w in labeled_windows) / len(labeled_windows)
    assert 0.2 <= clutch_ratio <= 0.4, f"Clutch ratio {clutch_ratio} seems off"
    
    # Check feature correlations
    clutch_windows = [w for w in labeled_windows if w['label'] == 1]
    avg_kills = sum(w['features']['kill_count'] for w in clutch_windows) / len(clutch_windows)
    assert avg_kills >= 1.5, "Clutch moments should have more kills"
    
    # Check for obvious errors
    for window in labeled_windows:
        if window['label'] == 1:
            features = window['features']
            # Clutch moment should have SOME impact
            has_impact = (
                features['kill_count'] > 0 or
                features['objective_flag'] == 1 or
                features['damage_taken'] > 1000
            )
            assert has_impact, f"Clutch window has no impact: {window}"
    
    print("✓ Label validation passed")
```

---

## Let's Start Pulling Data NOW!

Ready to collect data? Here's the command:

```bash
# Set your Riot API key
export RIOT_API_KEY="RGAPI-your-key-here"

# Collect matches from pro players
python scripts/collect_match_data.py \
  --players "Doublelift" "Bjergsen" "Sneaky" "Rekkles" "Faker" \
  --platform na1 \
  --count 50 \
  --bucket riftguru-matches-prod
```

This will:
1. Fetch 50 matches per player (250 total)
2. Download full match data with timelines
3. Store to S3
4. Take ~30-60 minutes

Then we can auto-label and train!

Want me to create the auto-labeling script now?
