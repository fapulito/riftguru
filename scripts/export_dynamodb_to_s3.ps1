# Export DynamoDB data to S3 for Athena

$env:AWS_PROFILE = "rift-admin"

Write-Host "Exporting DynamoDB data to S3..." -ForegroundColor Green

# Scan DynamoDB table and export to JSON
$output = aws dynamodb scan --table-name clutch-moments --output json | ConvertFrom-Json

# Convert to JSON Lines format (one JSON object per line)
$jsonLines = @()
foreach ($item in $output.Items) {
    $record = @{
        match_id = $item.match_id.S
        start_timestamp = [long]$item.start_timestamp.N
        player_id = $item.player_id.S
        player_name = $item.player_name.S
        champion = $item.champion.S
        impact_score = [double]$item.impact_score.N
        narrative = $item.narrative.S
        created_at = $item.created_at.S
    }
    $jsonLines += ($record | ConvertTo-Json -Compress)
}

# Save to file
$content = $jsonLines -join "`n"
$content | Out-File -FilePath "clutch_moments.json" -Encoding utf8 -NoNewline

Write-Host "Uploading to S3..." -ForegroundColor Yellow

# Upload to S3
aws s3 cp clutch_moments.json s3://riftguru-matches-643236078550/clutch-data/clutch_moments.json

Write-Host ""
Write-Host "Successfully exported data to S3!" -ForegroundColor Green
Write-Host "Location: s3://riftguru-matches-643236078550/clutch-data/" -ForegroundColor Cyan
