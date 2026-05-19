$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8001/api/v1'

# Auth via SSO
$sso = (Invoke-WebRequest -Uri "$base/auth/sso" -Method GET -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($sso.access_token)" }
Write-Host "Auth OK: $($sso.user.username)"

# Get spaces
$spaces = (Invoke-WebRequest -Uri "$base/documents/spaces" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
Write-Host "Spaces: $($spaces.Count)"

if ($spaces.Count -eq 0) {
    Write-Host "No spaces - creating test data..."
    # Create a space
    $spaceBody = '{"name":"Test Space","description":"For summary testing"}'
    $space = (Invoke-WebRequest -Uri "$base/documents/spaces" -Method POST -Headers $h -Body $spaceBody -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    Write-Host "Created space: $($space.id) $($space.name)"

    # Create a section
    $secBody = "{`"name`":`"Test Section`",`"space_id`":$($space.id)}"
    $section = (Invoke-WebRequest -Uri "$base/documents/sections" -Method POST -Headers $h -Body $secBody -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    Write-Host "Created section: $($section.id) $($section.name)"

    # Create pages
    $pageBody1 = "{`"title`":`"Artifactory Cleanup Guide`",`"content`":`"<p>This page covers best practices for cleaning up stale artifacts in JFrog Artifactory.</p>`",`"section_id`":$($section.id)}"
    $page1 = (Invoke-WebRequest -Uri "$base/documents/pages" -Method POST -Headers $h -Body $pageBody1 -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    Write-Host "Created page: $($page1.title)"

    $pageBody2 = "{`"title`":`"Docker Image Retention Policy`",`"content`":`"<p>Defines retention windows for Docker images across dev, staging, and production registries.</p>`",`"section_id`":$($section.id)}"
    $page2 = (Invoke-WebRequest -Uri "$base/documents/pages" -Method POST -Headers $h -Body $pageBody2 -ContentType 'application/json' -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
    Write-Host "Created page: $($page2.title)"

    $spaces = @($space)
}

$spaceId = $spaces[0].id
Write-Host ""
Write-Host "--- Space Summary (id=$spaceId) ---"
$r = (Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/summary" -Headers $h -UseBasicParsing -TimeoutSec 60).Content | ConvertFrom-Json
Write-Host "Name: $($r.name)"
Write-Host "Pages: $($r.pages_count), Sections: $($r.sections_count)"
Write-Host "Cached: $($r.cached)"
$summaryLen = if ($r.ai_summary) { $r.ai_summary.Length } else { 0 }
Write-Host "Summary length: $summaryLen chars"
if ($summaryLen -gt 0) {
    Write-Host "Summary preview: $($r.ai_summary.Substring(0, [Math]::Min(200, $summaryLen)))"
}

# Test section summary
$sections = (Invoke-WebRequest -Uri "$base/documents/spaces/$spaceId/sections" -Headers $h -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
if ($sections.Count -gt 0) {
    $secId = $sections[0].id
    Write-Host ""
    Write-Host "--- Section Summary (id=$secId) ---"
    $r2 = (Invoke-WebRequest -Uri "$base/documents/sections/$secId/summary" -Headers $h -UseBasicParsing -TimeoutSec 60).Content | ConvertFrom-Json
    Write-Host "Name: $($r2.name)"
    Write-Host "Pages: $($r2.pages_count)"
    Write-Host "Cached: $($r2.cached)"
    $s2Len = if ($r2.ai_summary) { $r2.ai_summary.Length } else { 0 }
    Write-Host "Summary length: $s2Len chars"
    if ($s2Len -gt 0) {
        Write-Host "Summary preview: $($r2.ai_summary.Substring(0, [Math]::Min(200, $s2Len)))"
    }
    Write-Host "TOC entries: $($r2.toc.Count)"
}

Write-Host ""
Write-Host "SUMMARY TESTS PASSED"
