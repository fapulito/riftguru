# Training Data

This directory contains training data for the clutch moment detection model.

## Files

- `extracted_windows.json` - Raw extracted windows from matches
- `labeled_windows.json` - Windows with clutch/non-clutch labels
- `match_windows.csv` - Formatted training data for model

## Note

Large data files are not included in git. To generate:

```bash
# Collect matches
python scripts/collect_match_data.py

# Extract windows
python scripts/extract_all_windows.py

# Label data
python scripts/auto_label_windows.py
```

## Current Data

- 20 matches collected
- 362 windows extracted
- 249 clutch moments (68.8%)
- 113 non-clutch moments (31.2%)
