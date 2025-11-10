import json
import boto3
from pathlib import Path

# 1️⃣ Load the pre‑trained LightGBM model from /tmp
import joblib
model_path = "/tmp/clutch_lgbm.pkl"
gbm = joblib.load(model_path)

def lambda_handler(event, context):
    """
    event: {
        "matchId": 123456789,
        "windowFeatures": {...}
    }
    """
    features = event["windowFeatures"]
    X = pd.DataFrame([features])
    prob = gbm.predict_proba(X)[0,1]
    is_clutch = prob >= 0.75
    return {"isClutch": is_clutch, "prob": prob}
