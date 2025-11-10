def predict_clutch(window_features):
    # window_features is a dict of the 10 features above
    X = pd.DataFrame([window_features])
    prob = gbm.predict(X)[0]
    return prob >= 0.75   # threshold tuned on validation AUC/precision‑recall
