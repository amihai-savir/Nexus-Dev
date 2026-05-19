Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipPath = 'C:\Users\savira\Downloads\Confluence-space-export-061155-338.html.zip'
$zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)

# Read index.html fully
$entry = $zip.Entries | Where-Object { $_.FullName -eq 'ISGAnDS/index.html' }
$stream = $entry.Open()
$reader = New-Object System.IO.StreamReader($stream)
$content = $reader.ReadToEnd()
$reader.Close()
$stream.Close()
Write-Host "=== index.html ==="
Write-Host $content
Write-Host ""

# Read a page with content (Artifactory Cleanup Discussions, smaller file)
$entry2 = $zip.Entries | Where-Object { $_.FullName -like '*Cleanup-Discussions*' }
if ($entry2) {
    $stream = $entry2.Open()
    $reader = New-Object System.IO.StreamReader($stream)
    $content2 = $reader.ReadToEnd()
    $reader.Close()
    $stream.Close()
    Write-Host "=== $($entry2.FullName) ==="
    Write-Host $content2
}

# Read a page with attachments refs
$entry3 = $zip.Entries | Where-Object { $_.FullName -like '*Docker-Image-Dedup*' }
if ($entry3) {
    $stream = $entry3.Open()
    $reader = New-Object System.IO.StreamReader($stream)
    $content3 = $reader.ReadToEnd()
    $reader.Close()
    $stream.Close()
    Write-Host "=== $($entry3.FullName) (first 3000 chars) ==="
    Write-Host $content3.Substring(0, [Math]::Min(3000, $content3.Length))
}

$zip.Dispose()
