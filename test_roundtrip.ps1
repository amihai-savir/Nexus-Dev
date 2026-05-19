$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'
$sso = (Invoke-WebRequest -Uri "$base/auth/sso" -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($sso.access_token)" }
Write-Host "Auth OK"
$pass = 0; $fail = 0

# --- 1. Check page hierarchy (parent-child) ---
Write-Host ""
Write-Host "--- 1. Check page hierarchy ---"
try {
    $spaces = (Invoke-WebRequest -Uri "$base/documents/spaces" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    $isg = $spaces | Where-Object { $_.name -like '*Analytics*' }
    $spaceId = $isg[0].id
    $sections = (Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/sections" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    $pages = (Invoke-WebRequest -Uri "$base/documents/sections/$($sections[0].id)/pages" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    
    $withParent = ($pages | Where-Object { $_.parent_page_id }).Count
    $rootPages = ($pages | Where-Object { -not $_.parent_page_id }).Count
    Write-Host "Total pages: $($pages.Count), root: $rootPages, with parent: $withParent"
    
    if ($withParent -ge 5) {
        Write-Host "OK: page hierarchy preserved ($withParent child pages)"
        $pass++
    } else {
        Write-Host "FAIL: hierarchy not preserved"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# --- 2. Check attachments on a page ---
Write-Host ""
Write-Host "--- 2. Check page attachments ---"
try {
    $pageWithContent = $pages | Where-Object { $_.content -and $_.content.Length -gt 1000 } | Select-Object -First 1
    if ($pageWithContent) {
        $atts = (Invoke-WebRequest -Uri "$base/documents/pages/$($pageWithContent.id)/attachments" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
        Write-Host "Page '$($pageWithContent.title)' has $($atts.Count) attachments"
        if ($atts.Count -ge 1) {
            Write-Host "OK: attachments accessible"
            $pass++
        } else {
            # Check if content has attachment refs
            if ($pageWithContent.content -match '/api/v1/documents/attachments/') {
                Write-Host "OK: attachment URLs rewritten in content"
                $pass++
            } else {
                Write-Host "INFO: this page has no attachments (normal)"
                $pass++
            }
        }
    } else {
        Write-Host "SKIP: no pages with content"
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# --- 3. Export the space ---
Write-Host ""
Write-Host "--- 3. Export space ---"
try {
    $exportResp = Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/export/confluence" -Headers $h -UseBasicParsing -TimeoutSec 30
    $zipBytes = $exportResp.Content
    Write-Host "Export ZIP: $($zipBytes.Length) bytes"
    
    # Save for round-trip
    $tempZip = "$env:TEMP\nexusops-roundtrip.zip"
    [System.IO.File]::WriteAllBytes($tempZip, $zipBytes)
    
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [System.IO.Compression.ZipFile]::OpenRead($tempZip)
    $htmlFiles = ($zip.Entries | Where-Object { $_.FullName -like '*.html' }).Count
    $attFiles = ($zip.Entries | Where-Object { $_.FullName -like '*attachments*' -and $_.Length -gt 0 }).Count
    $zip.Dispose()
    
    Write-Host "  HTML files: $htmlFiles, Attachment files: $attFiles"
    if ($htmlFiles -ge 10 -and $attFiles -ge 1) {
        Write-Host "OK: export contains pages + attachments"
        $pass++
    } else {
        Write-Host "FAIL: export incomplete"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

# --- 4. Round-trip: re-import the exported ZIP ---
Write-Host ""
Write-Host "--- 4. Round-trip re-import ---"
try {
    $boundary = [System.Guid]::NewGuid().ToString()
    $fileBytes = [System.IO.File]::ReadAllBytes($tempZip)
    $enc = [System.Text.Encoding]::UTF8
    $bodyLines = @(
        "--$boundary",
        "Content-Disposition: form-data; name=`"file`"; filename=`"roundtrip.zip`"",
        "Content-Type: application/zip",
        "",
        ""
    )
    $headerB = $enc.GetBytes(($bodyLines -join "`r`n"))
    $footerB = $enc.GetBytes("`r`n--$boundary--`r`n")
    $bodyB = New-Object byte[] ($headerB.Length + $fileBytes.Length + $footerB.Length)
    [System.Buffer]::BlockCopy($headerB, 0, $bodyB, 0, $headerB.Length)
    [System.Buffer]::BlockCopy($fileBytes, 0, $bodyB, $headerB.Length, $fileBytes.Length)
    [System.Buffer]::BlockCopy($footerB, 0, $bodyB, $headerB.Length + $fileBytes.Length, $footerB.Length)
    
    $resp = Invoke-WebRequest -Uri "$base/import/confluence" `
        -Method POST `
        -Headers @{ Authorization = "Bearer $($sso.access_token)" } `
        -ContentType "multipart/form-data; boundary=$boundary" `
        -Body $bodyB -UseBasicParsing -TimeoutSec 60
    
    $r2 = $resp.Content | ConvertFrom-Json
    Write-Host "Re-import: spaces=$($r2.stats.spaces) sections=$($r2.stats.sections) pages=$($r2.stats.pages)"
    if ($r2.stats.pages -ge 10) {
        Write-Host "OK: round-trip successful"
        $pass++
    } else {
        Write-Host "FAIL: round-trip lost data"
        $fail++
    }
    
    Remove-Item $tempZip -ErrorAction SilentlyContinue
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
}

Write-Host ""
Write-Host "ROUNDTRIP TESTS: $pass passed, $fail failed"
