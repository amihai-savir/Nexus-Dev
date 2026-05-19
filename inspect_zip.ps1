Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipPath = 'C:\Users\savira\Downloads\Confluence-space-export-061155-338.html.zip'
$zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
Write-Host "Total entries: $($zip.Entries.Count)"
Write-Host ""
$zip.Entries | ForEach-Object {
    Write-Host "$($_.FullName)  [$($_.Length) bytes]"
}
Write-Host ""

# Show content of first few HTML files
$htmlFiles = $zip.Entries | Where-Object { $_.FullName -like '*.html' } | Select-Object -First 3
foreach ($entry in $htmlFiles) {
    Write-Host "=== $($entry.FullName) (first 2000 chars) ==="
    $stream = $entry.Open()
    $reader = New-Object System.IO.StreamReader($stream)
    $content = $reader.ReadToEnd()
    $reader.Close()
    $stream.Close()
    Write-Host $content.Substring(0, [Math]::Min(2000, $content.Length))
    Write-Host ""
}

$zip.Dispose()
