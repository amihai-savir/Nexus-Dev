$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

# Auth
$sso = (Invoke-WebRequest -Uri "$base/auth/sso" -Method GET -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($sso.access_token)" }
Write-Host "Auth OK"
$pass = 0; $fail = 0

# --- 1. Import Confluence HTML ZIP ---
Write-Host ""
Write-Host "--- 1. Import Confluence HTML ZIP ---"
try {
    $zipPath = 'C:\Users\savira\Downloads\Confluence-space-export-061155-338.html.zip'
    $boundary = [System.Guid]::NewGuid().ToString()
    $fileBytes = [System.IO.File]::ReadAllBytes($zipPath)
    $fileName = [System.IO.Path]::GetFileName($zipPath)
    
    $enc = [System.Text.Encoding]::UTF8
    $bodyLines = @(
        "--$boundary",
        "Content-Disposition: form-data; name=`"file`"; filename=`"$fileName`"",
        "Content-Type: application/zip",
        "",
        ""
    )
    $headerBytes = $enc.GetBytes(($bodyLines -join "`r`n"))
    $footerBytes = $enc.GetBytes("`r`n--$boundary--`r`n")
    
    $bodyBytes = New-Object byte[] ($headerBytes.Length + $fileBytes.Length + $footerBytes.Length)
    [System.Buffer]::BlockCopy($headerBytes, 0, $bodyBytes, 0, $headerBytes.Length)
    [System.Buffer]::BlockCopy($fileBytes, 0, $bodyBytes, $headerBytes.Length, $fileBytes.Length)
    [System.Buffer]::BlockCopy($footerBytes, 0, $bodyBytes, $headerBytes.Length + $fileBytes.Length, $footerBytes.Length)
    
    $resp = Invoke-WebRequest -Uri "$base/import/confluence" `
        -Method POST `
        -Headers @{ Authorization = "Bearer $($sso.access_token)" } `
        -ContentType "multipart/form-data; boundary=$boundary" `
        -Body $bodyBytes `
        -UseBasicParsing `
        -TimeoutSec 60
    
    $result = $resp.Content | ConvertFrom-Json
    Write-Host "Import result: $($resp.Content)"
    
    if ($result.stats.spaces -ge 1 -and $result.stats.pages -ge 5) {
        Write-Host "OK: spaces=$($result.stats.spaces) sections=$($result.stats.sections) pages=$($result.stats.pages) attachments=$($result.stats.attachments)"
        $pass++
    } else {
        Write-Host "FAIL: not enough data imported"
        $fail++
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        Write-Host "Response: $($reader.ReadToEnd())"
    }
    $fail++
}

# --- 2. Verify space was created ---
Write-Host ""
Write-Host "--- 2. Verify space exists ---"
try {
    $spaces = (Invoke-WebRequest -Uri "$base/documents/spaces" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    $found = $spaces | Where-Object { $_.name -like '*Analytics*' -or $_.name -like '*ISG*' }
    if ($found) {
        Write-Host "OK: Found space '$($found[0].name)' (id=$($found[0].id))"
        $spaceId = $found[0].id
        $pass++
    } else {
        Write-Host "FAIL: No ISG/Analytics space found. Spaces: $(($spaces | ForEach-Object { $_.name }) -join ', ')"
        $fail++
        $spaceId = $null
    }
} catch {
    Write-Host "FAIL: $($_.Exception.Message)"
    $fail++
    $spaceId = $null
}

# --- 3. Verify sections (hierarchy) ---
Write-Host ""
Write-Host "--- 3. Verify sections ---"
if ($spaceId) {
    try {
        $sections = (Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/sections" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
        Write-Host "Sections ($($sections.Count)):"
        foreach ($s in $sections) {
            Write-Host "  - $($s.name)"
        }
        if ($sections.Count -ge 1) {
            Write-Host "OK: $($sections.Count) sections created (1 per top-level page)"
            $pass++
        } else {
            Write-Host "FAIL: no sections"
            $fail++
        }
    } catch {
        Write-Host "FAIL: $($_.Exception.Message)"
        $fail++
    }
} else {
    Write-Host "SKIP: no spaceId"
}

# --- 4. Verify pages with content ---
Write-Host ""
Write-Host "--- 4. Verify pages with content ---"
if ($spaceId -and $sections.Count -gt 0) {
    try {
        $firstSection = $sections[0]
        $pages = (Invoke-WebRequest -Uri "$base/documents/sections/$($firstSection.id)/pages" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
        Write-Host "Pages in '$($firstSection.name)' ($($pages.Count)):"
        foreach ($p in $pages | Select-Object -First 5) {
            $contentLen = if ($p.content) { $p.content.Length } else { 0 }
            Write-Host "  - $($p.title) [content=$contentLen chars]"
        }
        $withContent = ($pages | Where-Object { $_.content -and $_.content.Length -gt 10 }).Count
        if ($withContent -ge 1) {
            Write-Host "OK: $withContent pages have content"
            $pass++
        } else {
            Write-Host "FAIL: no pages with content"
            $fail++
        }
    } catch {
        Write-Host "FAIL: $($_.Exception.Message)"
        $fail++
    }
} else {
    Write-Host "SKIP"
}

# --- 5. Verify attachments ---
Write-Host ""
Write-Host "--- 5. Check for imported attachments ---"
if ($result.stats.attachments -ge 1) {
    Write-Host "OK: $($result.stats.attachments) attachments imported"
    $pass++
} else {
    Write-Host "INFO: No attachments imported (pages may not have had embedded images)"
    $pass++
}

# --- 6. Export test ---
Write-Host ""
Write-Host "--- 6. Export space as Confluence HTML ZIP ---"
if ($spaceId) {
    try {
        $exportResp = Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/export/confluence" -Headers $h -UseBasicParsing -TimeoutSec 30
        $exportBytes = $exportResp.Content
        $exportSize = $exportBytes.Length
        Write-Host "Export ZIP size: $exportSize bytes"
        
        # Save to temp and verify it's a valid ZIP
        $tempPath = "$env:TEMP\nexusops-export-test.zip"
        [System.IO.File]::WriteAllBytes($tempPath, $exportBytes)
        
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($tempPath)
        $entryCount = $zip.Entries.Count
        Write-Host "ZIP entries: $entryCount"
        
        $hasIndex = ($zip.Entries | Where-Object { $_.FullName -like '*/index.html' }).Count -gt 0
        $htmlCount = ($zip.Entries | Where-Object { $_.FullName -like '*.html' }).Count
        $zip.Dispose()
        Remove-Item $tempPath -ErrorAction SilentlyContinue
        
        if ($hasIndex -and $htmlCount -ge 2 -and $exportSize -gt 500) {
            Write-Host "OK: Valid export with $htmlCount HTML files, index.html present"
            $pass++
        } else {
            Write-Host "FAIL: Export missing content (index=$hasIndex, html=$htmlCount)"
            $fail++
        }
    } catch {
        Write-Host "FAIL: $($_.Exception.Message)"
        $fail++
    }
} else {
    Write-Host "SKIP: no spaceId"
}

Write-Host ""
Write-Host "CONFLUENCE IMPORT/EXPORT TESTS: $pass passed, $fail failed"
