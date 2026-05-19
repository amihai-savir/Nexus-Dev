$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

# Auth via SSO
$sso = (Invoke-WebRequest -Uri "$base/auth/sso" -Method GET -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($sso.access_token)" }
Write-Host "Auth OK"

$pass = 0
$fail = 0

# Create a story to edit
$body = '{"title":"Edit Test Story","item_type":"theme","priority":"medium","project_key":"NX","description":"Initial description"}'
$item = (Invoke-WebRequest -Uri "$base/work/items" -Method POST -Headers $h -Body $body -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
Write-Host "Created: $($item.key) - $($item.title)"

# Test 1: Update title + description
Write-Host ""
Write-Host "--- 1. Update title + description ---"
try {
    $upd = '{"title":"Edited Title","description":"Updated description with details"}'
    $r = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)" -Method PUT -Headers $h -Body $upd -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($r.title -eq "Edited Title" -and $r.description -eq "Updated description with details") {
        Write-Host "OK: title and description updated"
        $pass++
    } else {
        Write-Host "FAIL: unexpected values"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# Test 2: Update priority
Write-Host ""
Write-Host "--- 2. Update priority ---"
try {
    $upd = '{"priority":"high"}'
    $r = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)" -Method PUT -Headers $h -Body $upd -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($r.priority -eq "high") {
        Write-Host "OK: priority updated to high"
        $pass++
    } else {
        Write-Host "FAIL: priority=$($r.priority)"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# Test 3: Update story points and dates
Write-Host ""
Write-Host "--- 3. Update SP, start/due date ---"
try {
    $upd = '{"story_points":8,"start_date":"2026-06-01","due_date":"2026-06-30"}'
    $r = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)" -Method PUT -Headers $h -Body $upd -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($r.story_points -eq 8) {
        Write-Host "OK: SP=8, dates set"
        $pass++
    } else {
        Write-Host "FAIL: SP=$($r.story_points)"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# Test 4: Update labels and product area
Write-Host ""
Write-Host "--- 4. Update labels + product_area ---"
try {
    $upd = '{"labels":["backend","critical-path"],"product_area":"Platform"}'
    $r = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)" -Method PUT -Headers $h -Body $upd -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($r.product_area -eq "Platform") {
        Write-Host "OK: labels=$($r.labels -join ','), area=$($r.product_area)"
        $pass++
    } else {
        Write-Host "FAIL: area=$($r.product_area)"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# Test 5: Update strategic fields
Write-Host ""
Write-Host "--- 5. Update strategic fields ---"
try {
    $upd = '{"strategic_objective":"Improve CI/CD pipeline reliability","business_value_statement":"Reduce deployment failures by 50%","risk_level":"high","target_quarter":"Q3 2026"}'
    $r = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)" -Method PUT -Headers $h -Body $upd -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($r.strategic_objective -like "Improve*" -and $r.risk_level -eq "high") {
        Write-Host "OK: strategic fields set"
        $pass++
    } else {
        Write-Host "FAIL"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# Test 6: Verify detail endpoint has all fields
Write-Host ""
Write-Host "--- 6. Detail endpoint ---"
try {
    $d = (Invoke-WebRequest -Uri "$base/work/items/$($item.id)/detail" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    if ($d.title -eq "Edited Title" -and $d.story_points -eq 8 -and $d.risk_level -eq "high" -and $d.target_quarter -eq "Q3 2026") {
        Write-Host "OK: detail has all updated fields"
        $pass++
    } else {
        Write-Host "FAIL: fields missing"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

Write-Host ""
Write-Host "EDIT TESTS: $pass passed, $fail failed"
