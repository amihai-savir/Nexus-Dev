$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

$ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$u = "llmtest_$ts"
$regBody = (@{ username = $u; email = "${u}@test.com"; password = 'Test1234!!'; full_name = 'LLM Test' } | ConvertTo-Json)
Invoke-WebRequest -Uri "$base/auth/register" -Method POST -Body $regBody -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10 | Out-Null
$loginBody = "username=${u}" + "&" + "password=Test1234!!"
$login = (Invoke-WebRequest -Uri "$base/auth/login" -Method POST -Body $loginBody -ContentType 'application/x-www-form-urlencoded' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($login.access_token)" }

Write-Host "Auth OK: $u"

function AiPost($path, $bodyJson) {
    $r = Invoke-WebRequest -Uri "$base$path" -Method POST -Headers $script:h -Body $bodyJson -ContentType 'application/json' -UseBasicParsing -TimeoutSec 60
    return ($r.Content | ConvertFrom-Json)
}

$pass = 0
$fail = 0

Write-Host ''
Write-Host '--- 1. AI Generate Content ---'
try {
    $r1 = AiPost '/ai/generate' '{"prompt":"write about artifactory cleanup issues"}'
    $len = $r1.content.Length
    Write-Host "OK ($len chars): $($r1.content.Substring(0, [Math]::Min(150, $len)))"
    $pass++
} catch {
    Write-Host "FAILED: $($_.Exception.Message)"
    $fail++
}

Write-Host ''
Write-Host '--- 2. AI Improve ---'
try {
    $r2 = AiPost '/ai/improve' '{"content":"<p>Artifactory is slow</p>","instruction":"make it more detailed and professional"}'
    Write-Host "OK: $($r2.content.Substring(0, [Math]::Min(150, $r2.content.Length)))"
    $pass++
} catch {
    Write-Host "FAILED: $($_.Exception.Message)"
    $fail++
}

Write-Host ''
Write-Host '--- 3. AI Summarize ---'
try {
    $r3 = AiPost '/ai/summarize' '{"content":"Artifactory is a binary repository manager that stores build artifacts. Over time it accumulates stale artifacts that waste storage."}'
    Write-Host "OK: $($r3.summary)"
    $pass++
} catch {
    Write-Host "FAILED: $($_.Exception.Message)"
    $fail++
}

Write-Host ''
Write-Host '--- 4. AI Suggest Title ---'
try {
    $r4 = AiPost '/ai/suggest-title' '{"content":"This page discusses best practices for cleaning up old Docker images, Maven snapshots, and other stale artifacts in JFrog Artifactory."}'
    Write-Host "OK: $($r4.title)"
    $pass++
} catch {
    Write-Host "FAILED: $($_.Exception.Message)"
    $fail++
}

Write-Host ''
Write-Host '--- 5. AI Inline Edit ---'
try {
    $r5 = AiPost '/ai/inline-edit' '{"selected_html":"<p>Artifactory is slow</p>","instruction":"Rewrite to be more technical and specific"}'
    Write-Host "OK: $($r5.content.Substring(0, [Math]::Min(150, $r5.content.Length)))"
    $pass++
} catch {
    Write-Host "FAILED: $($_.Exception.Message)"
    $fail++
}

Write-Host ''
Write-Host "AI EDITOR TESTS: $pass passed, $fail failed"
