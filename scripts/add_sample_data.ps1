# PowerShell script to add sample clutch moments to DynamoDB

$env:AWS_PROFILE = "rift-admin"

Write-Host "Adding sample clutch moments to DynamoDB..." -ForegroundColor Green

# Sample data
$samples = @(
    @{
        match_id = "match_001"
        start_timestamp = 1234567890
        player_id = "player_001"
        player_name = "Faker"
        champion = "Yasuo"
        impact_score = 0.95
        narrative = "Incredible 1v5 pentakill secured the game at Baron pit!"
        created_at = "2025-01-10T02:00:00Z"
    },
    @{
        match_id = "match_002"
        start_timestamp = 1234567900
        player_id = "player_002"
        player_name = "Showmaker"
        champion = "Zed"
        impact_score = 0.92
        narrative = "Clutch assassination on enemy ADC turned the teamfight!"
        created_at = "2025-01-10T02:05:00Z"
    },
    @{
        match_id = "match_003"
        start_timestamp = 1234567910
        player_id = "player_003"
        player_name = "Chovy"
        champion = "Azir"
        impact_score = 0.89
        narrative = "Perfect Shurima Shuffle secured Elder Dragon!"
        created_at = "2025-01-10T02:10:00Z"
    },
    @{
        match_id = "match_004"
        start_timestamp = 1234567920
        player_id = "player_004"
        player_name = "Caps"
        champion = "Sylas"
        impact_score = 0.87
        narrative = "Stolen ultimate won the crucial teamfight at Baron!"
        created_at = "2025-01-10T02:15:00Z"
    },
    @{
        match_id = "match_005"
        start_timestamp = 1234567930
        player_id = "player_005"
        player_name = "Perkz"
        champion = "LeBlanc"
        impact_score = 0.85
        narrative = "Outplay in mid lane secured the game-winning pick!"
        created_at = "2025-01-10T02:20:00Z"
    }
)

foreach ($sample in $samples) {
    $item = @{
        match_id = @{ S = $sample.match_id }
        start_timestamp = @{ N = $sample.start_timestamp.ToString() }
        player_id = @{ S = $sample.player_id }
        player_name = @{ S = $sample.player_name }
        champion = @{ S = $sample.champion }
        impact_score = @{ N = $sample.impact_score.ToString() }
        narrative = @{ S = $sample.narrative }
        created_at = @{ S = $sample.created_at }
    }
    
    $itemJson = $item | ConvertTo-Json -Compress
    
    Write-Host "Adding: $($sample.player_name) - $($sample.champion)" -ForegroundColor Yellow
    
    aws dynamodb put-item `
        --table-name clutch-moments `
        --item $itemJson
}

Write-Host ""
Write-Host "Successfully added 5 sample clutch moments!" -ForegroundColor Green
