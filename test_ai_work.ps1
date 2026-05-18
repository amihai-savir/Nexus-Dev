$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

$ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$u = "aitest_$ts"
$regBody = (@{ username = $u; email = "${u}@test.com"; password = 'Test1234!!'; full_name = 'AI Test' } | ConvertTo-Json)
Invoke-WebRequest -Uri "$base/auth/register" -Method POST -Body $regBody -ContentType 'application/json' -UseBasicParsing | Out-Null
$loginBody = "username=${u}&password=Test1234!!"
$login = (Invoke-WebRequest -Uri "$base/auth/login" -Method POST -Body $loginBody -ContentType 'application/x-www-form-urlencoded' -UseBasicParsing).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($login.access_token)" }

function AiPost($path, $bodyJson) {
    $r = Invoke-WebRequest -Uri "$base$path" -Method POST -Headers $script:h -Body $bodyJson -ContentType 'application/json' -UseBasicParsing
    return ($r.Content | ConvertFrom-Json)
}

Write-Host '--- 1. write-story ---'
$r1 = AiPost '/ai/work/write-story' '{"title":"Implement SSO login","item_type":"story"}'
Write-Host "description: $($r1.description)"
Write-Host "SP: $($r1.story_points_suggestion)"

Write-Host '--- 2. generate-ac ---'
$r2 = AiPost '/ai/work/generate-ac' '{"title":"Implement SSO login"}'
Write-Host "AC length: $($r2.acceptance_criteria.Length) chars"

Write-Host '--- 3. decompose ---'
$r3 = AiPost '/ai/work/decompose' '{"title":"API Gateway Epic","item_type":"epic","target_child_type":"feature"}'
Write-Host "children: $($r3.children.Count)"

Write-Host '--- 4. suggest-improvements ---'
$r4 = AiPost '/ai/work/suggest-improvements' '{"title":"Fix bug","item_type":"bug"}'
Write-Host "improved_title: $($r4.improved_title)"
Write-Host "suggestions: $($r4.suggestions.Count)"

Write-Host ''
Write-Host 'ALL AI WORK-ITEM TESTS PASSED'
