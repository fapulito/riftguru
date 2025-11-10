# QuickSight Dashboard Creation Implementation Notes

## Overview

This Lambda function creates the QuickSight analysis and dashboard with the "Top Clutch Plays" table visualization.

## Implementation Details

### Analysis Definition

The analysis includes:

1. **Data Set Reference**: Links to clutch-moments dataset
2. **Sheet**: "Top Clutch Plays" sheet
3. **Visual**: Table visual with 5 columns
4. **Filter**: Top 5 records by impact_score

### Table Visual Configuration

#### Field Wells

**GroupBy Fields** (Dimensions):
- player_name (CategoricalDimensionField)
- champion (CategoricalDimensionField)
- start_timestamp (NumericalDimensionField)
- narrative (CategoricalDimensionField)

**Values** (Measures):
- impact_score (NumericalMeasureField with MAX aggregation)

#### Sort Configuration

```python
'SortConfiguration': {
    'RowSort': [
        {
            'FieldSort': {
                'FieldId': 'impact_score',
                'Direction': 'DESC'
            }
        }
    ]
}
```

#### Filter Configuration

Top 5 filter using TopBottomFilter:

```python
'TopBottomFilter': {
    'FilterId': 'top-5',
    'Column': {
        'DataSetIdentifier': 'clutch-moments',
        'ColumnName': 'impact_score'
    },
    'Limit': 5,
    'AggregationSortConfigurations': [
        {
            'Column': {
                'DataSetIdentifier': 'clutch-moments',
                'ColumnName': 'impact_score'
            },
            'SortDirection': 'DESC',
            'AggregationFunction': {
                'NumericalAggregationFunction': {
                    'SimpleNumericalAggregation': 'MAX'
                }
            }
        }
    ]
}
```

### Dashboard Configuration

#### Publish Options

- **Ad-hoc Filtering**: ENABLED (users can filter interactively)
- **Export to CSV**: ENABLED (users can download data)
- **Sheet Controls**: EXPANDED (controls visible by default)

#### Permissions

Dashboard is configured with full permissions for Admin user:
- DescribeDashboard
- ListDashboardVersions
- UpdateDashboardPermissions
- QueryDashboard
- UpdateDashboard
- DeleteDashboard
- DescribeDashboardPermissions
- UpdateDashboardPublishedVersion

## Error Handling

### Idempotency

Checks if analysis and dashboard already exist before creating:

```python
try:
    response = quicksight.describe_analysis(...)
    return {'status': 'EXISTS'}
except ResourceNotFoundException:
    # Create new resource
    pass
```

### Source Entity

Dashboard is created from analysis using SourceTemplate:

```python
'SourceEntity': {
    'SourceTemplate': {
        'DataSetReferences': [
            {
                'DataSetPlaceholder': 'clutch-moments',
                'DataSetArn': dataset_arn
            }
        ],
        'Arn': analysis_arn
    }
}
```

## Testing

### Manual Testing

```bash
# Invoke the function
aws lambda invoke \
  --function-name clutch-play-create-dashboard \
  --payload '{"dataset_arn": "arn:aws:quicksight:..."}' \
  response.json

# Check the response
cat response.json
```

### Expected Response

```json
{
  "statusCode": 200,
  "body": {
    "message": "QuickSight dashboard created successfully",
    "analysis": {
      "arn": "arn:aws:quicksight:...",
      "status": "CREATED"
    },
    "dashboard": {
      "arn": "arn:aws:quicksight:...",
      "status": "CREATED"
    }
  }
}
```

## Verification

### Verify Analysis

```bash
aws quicksight describe-analysis \
  --aws-account-id YOUR-ACCOUNT-ID \
  --analysis-id clutch-moments-analysis
```

### Verify Dashboard

```bash
aws quicksight describe-dashboard \
  --aws-account-id YOUR-ACCOUNT-ID \
  --dashboard-id clutch-moments-dashboard
```

### View Dashboard

Open in browser:
```
https://us-east-1.quicksight.aws.amazon.com/sn/dashboards/clutch-moments-dashboard
```

## Requirements Satisfied

- **Requirement 5.2**: Table visual with top 5 moments by impact_score
- **Requirement 5.2**: Columns include player_name, champion, timestamp, narrative
- **Requirement 5.2**: Sorted by impact_score descending

## Visual Layout

The table is configured with:
- **Header Height**: 25px
- **Cell Height**: 40px
- **Grid Layout**: 12 columns x 12 rows (full sheet)
- **Element Position**: Column 0, Row 0
- **Element Span**: 12 columns x 12 rows

## Notes

- Analysis serves as the template for the dashboard
- Dashboard is automatically published on creation
- Visual configuration uses QuickSight's new definition format
- Filter is applied at the sheet level (affects all visuals)
