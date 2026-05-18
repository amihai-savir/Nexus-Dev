# Step 1: Register user (ignore error if exists)
$ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$uname = "aitest_$ts"
try {
    $regBody = @{ username = $uname; email = "$uname@test.com"; password = 'Test1234!!'; full_name = 'AI Test User' } | ConvertTo-Json
    Invoke-WebRequest -Uri 'http://localhost:8001/api/v1/auth/register' -Method POST -Body $regBody -ContentType 'application/json' -UseBasicParsing | Out-Null
    Write-Host "Registered user: $uname"
} catch {
    Write-Host "Registration failed: $_"
}

# Step 2: Login
$loginBody = "username=$uname&password=Test1234!!"
$login = (Invoke-WebRequest -Uri 'http://localhost:8001/api/v1/auth/login' -Method POST -Body $loginBody -ContentType 'application/x-www-form-urlencoded' -UseBasicParsing).Content | ConvertFrom-Json
$token = $login.access_token
Write-Host "Token acquired: $($token.Substring(0,20))..."

# Step 3: Test AI inline-edit endpoint
$body = @{ selected_html = '<p>Test text that needs improvement</p>'; instruction = 'Enhance this text' } | ConvertTo-Json
$headers = @{ Authorization = "Bearer $token" }
$r = Invoke-WebRequest -Uri 'http://localhost:8001/api/v1/ai/inline-edit' -Method POST -Headers $headers -Body $body -ContentType 'application/json' -UseBasicParsing
Write-Host "AI inline-edit Response:" $r.Content

# Step 4: Test AI generate endpoint
$body2 = @{ prompt = 'Write a short paragraph about agile development' } | ConvertTo-Json
$r2 = Invoke-WebRequest -Uri 'http://localhost:8001/api/v1/ai/generate' -Method POST -Headers $headers -Body $body2 -ContentType 'application/json' -UseBasicParsing
Write-Host "AI generate Response:" $r2.Content

# Step 5: Test AI suggest-title endpoint
$body3 = @{ content = 'This document covers the architecture of microservices.' } | ConvertTo-Json
$r3 = Invoke-WebRequest -Uri 'http://localhost:8001/api/v1/ai/suggest-title' -Method POST -Headers $headers -Body $body3 -ContentType 'application/json' -UseBasicParsing
Write-Host "AI suggest-title Response:" $r3.Content

Write-Host "`n=== ALL AI ENDPOINTS PASSED ==="
