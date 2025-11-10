# ML Models

This directory contains trained machine learning models.

## Files

- `clutch_lgbm.txt` - LightGBM model (text format)
- `clutch_lgbm.pkl` - LightGBM model (pickle format for deployment)
- `clutch_lgbm.json` - Model metadata and training metrics

## Note

Model files are not included in git due to size. To train:

```bash
# Train model
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

# Upload to S3
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-YOUR_ACCOUNT_ID
```

## Current Model

- **Algorithm**: LightGBM Binary Classifier
- **Training Samples**: 289
- **Validation Samples**: 73
- **Validation AUC**: 1.0000
- **Model Size**: 0.01 MB
- **Features**: 9 (kills, objectives, CC, positioning, etc.)
