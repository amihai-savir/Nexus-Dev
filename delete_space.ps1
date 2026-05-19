$base = 'http://localhost:8001/api/v1'
$sso = (Invoke-WebRequest -Uri "$base/auth/sso" -UseBasicParsing -TimeoutSec 10).Content | ConvertFrom-Json
$h = @{ Authorization = "Bearer $($sso.access_token)" }
try {
    Invoke-WebRequest -Uri "$base/documents/spaces/2" -Method DELETE -Headers $h -UseBasicParsing -TimeoutSec 10
    Write-Host "Deleted space 2"
} catch {
    Write-Host "Space 2 not found or already deleted"
}
