# PowerShell fallback: download PMT summary notes (Detailed + Topic definitions)
# Run: powershell -ExecutionPolicy Bypass -File scripts\download_pmt_powershell.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$outDir = Join-Path $root "data\pdfs\pmt"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$topicSlugs = @(
    "states-of-matter", "atoms-elements-compounds", "stoichiometry", "electrochemistry",
    "chemical-energetics", "chemical-reactions", "acids-bases-and-salts",
    "periodic-table", "metals", "chemistry-of-the-environment",
    "organic-chemistry", "experimental-techniques", "practical-skills"
)

$base = "https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/"
$urls = [System.Collections.Generic.HashSet[string]]::new()

foreach ($slug in $topicSlugs) {
    $page = "$base$slug/"
    Write-Host "Fetching $slug ..."
    try {
        $html = (Invoke-WebRequest -Uri $page -UseBasicParsing -TimeoutSec 60).Content
        $matches = [regex]::Matches($html, 'https://pmt\.physicsandmathstutor\.com/download/Chemistry/GCSE/Notes/CIE-IGCSE/[^"\s]+\.pdf')
        foreach ($m in $matches) {
            $u = $m.Value
            if ($u -match '/Flashcards/') { continue }
            if ($u -match '/Detailed/' -or $u -match '/Practical-Skills/' -or $u -match '/Topic \d+') {
                [void]$urls.Add($u)
            }
        }
        Start-Sleep -Milliseconds 400
    } catch {
        Write-Warning "Failed $slug : $_"
    }
}

Write-Host "Downloading $($urls.Count) PDFs ..."
$ok = 0
foreach ($url in $urls) {
    $name = [System.Web.HttpUtility]::UrlDecode(($url -split '/')[-1])
    $name = $name -replace '[<>:"|?*]', '_'
    $dest = Join-Path $outDir $name
    if ((Test-Path $dest) -and ((Get-Item $dest).Length -gt 1000)) {
        Write-Host "  skip: $name"
        $ok++
        continue
    }
    try {
        Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing -TimeoutSec 120
        Write-Host "  saved: $name"
        $ok++
        Start-Sleep -Milliseconds 300
    } catch {
        Write-Warning "  fail: $name - $_"
    }
}

$attrib = @"
PMT Education - CAIE IGCSE Chemistry revision notes
Source: https://www.physicsandmathstutor.com/chemistry-revision/igcse-cie/
License: CC BY-NC-ND 4.0 (non-commercial, attribution, no derivatives)
Downloaded: $ok files
"@
Set-Content -Path (Join-Path $outDir "ATTRIBUTION.txt") -Value $attrib -Encoding UTF8
Write-Host "Done: $ok PDFs in $outDir"
