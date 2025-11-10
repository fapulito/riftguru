# QuickSight Dashboard Creation Lambda

This Lambda function creates the QuickSight dashboard with "Top Clutch Plays" visualization.

## Purpose

Creates and configures:
1. **QuickSight Analysis**: Defines the visual layout and data configuration
2. **QuickSight Dashboard**: Published dashboard for embedding in frontend
3. **Top 5 Table Visual**: Shows highest impact clutch moments

## Visualization Details

### Top Clutch Plays Table

The table visual displays the top 5 clutch moments with the following columns:

- **Player Name**: The player who made the clutch play
- **Champion**: The champion used
- **Timestamp**: When the clutch moment occurred (in milliseconds)
- **Narrative**: AI-generated description of the clutch moment
- **Impact Score**: ML-predicted impact score (0.0-1.0)

### Sorting and Filtering

- **Sort**: Descending by impact_score (highest first)
- **Filter**: Top 5 records only
- **Aggregation**: MAX impact_score per record

## Environment Variables

- `AWS_ACCOUNT_ID`: AWS account ID for QuickSight resources
- `QUICKSIGHT_NAMESPACE`: QuickSight namespace (default: `default`)
- `LOG_LEVEL`: Logging level (default: `INFO`)

## Usage

This function is typically invoked after the dataset is created:

```bash
# Invoke via AWS CLI
aws lambda invoke \
  --function-name clutch-play-create-dashboard \
  --payload '{"dataset_arn": "arn:aws:quicksight:us-east-1:123456789012:dataset/clutch-moments-dataset"}' \
  response.json
```

## IAM Permissions Required

The Lambda execution role needs:

- `quicksight:CreateAnalysis`
- `quicksight:DescribeAnalysis`
- `quicksight:CreateDashboard`
- `quicksight:DescribeDashboard`
- `quicksight:UpdateDashboard`
- `quicksight:UpdateDashboardPublishedVersion`

## Dashboard Features

- **Ad-hoc Filtering**: Enabled for interactive exploration
- **Export to CSV**: Enabled for data export
- **Sheet Controls**: Expanded by default

## Notes

- Idempotent: Can be run multiple times safely
- Dashboard is automatically published on creation
- Requires QuickSight Enterprise Edition for embedding
- Analysis serves as the template for the dashboard
