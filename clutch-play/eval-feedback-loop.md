6. Evaluation & Feedback Loop
Metric	Target	How to compute
Precision	≥ 0.85	Manual review of 200 recaps; count how many “clutch” events are indeed highlighted.
Recall	≥ 0.70	Verify that at least 70 % of all objectively “clutch” moments in a test set are surfaced.
User Satisfaction	≥ 4.5 / 5	Post‑deployment NPS survey with 10 users.
Latency	< 3 s per recap generation	End‑to‑end Lambda + Bedrock call.
Cost	≤ $0.20 per recap	Bedrock usage + S3 read + Lambda compute.
Continuous Improvement

Log every “clutch” event that the coach didn’t include.
Feed the list back into the ML training set.
Retrain every 30 days using SageMaker automatic model tuning.