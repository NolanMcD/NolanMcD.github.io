param()

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$failures = [Collections.Generic.List[string]]::new()

function Add-Failure([string]$Message) {
    $failures.Add($Message)
    Write-Host "ERROR: $Message" -ForegroundColor Red
}

function Get-RelativePath([string]$Path) {
    $resolvedRoot = (Resolve-Path -LiteralPath $root).Path.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $resolvedPath = (Resolve-Path -LiteralPath $Path).Path
    if (-not $resolvedPath.StartsWith($resolvedRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Path is outside the repository: $resolvedPath"
    }
    return $resolvedPath.Substring($resolvedRoot.Length).TrimStart('\', '/').Replace('\', '/')
}

# Include tracked and new non-ignored files without traversing private caches.
$repositoryPaths = @(& git -C $root -c core.quotepath=false ls-files --cached --others --exclude-standard)
if ($LASTEXITCODE -ne 0) { throw 'Unable to enumerate repository files with Git' }
$repositoryFiles = @($repositoryPaths | Sort-Object -Unique | ForEach-Object {
    $candidate = Join-Path $root $_
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { Get-Item -LiteralPath $candidate -Force }
})

Write-Host "Checking JSON..."
$jsonFiles = @($repositoryFiles | Where-Object {
    $_.Extension -eq '.json' -and (Get-RelativePath $_.FullName) -match '^(assets/data|assets/audio|_data|tools/fixtures)/[^/]+\.json$'
})
foreach ($file in $jsonFiles) {
    try {
        $jsonText = [IO.File]::ReadAllText($file.FullName, [Text.UTF8Encoding]::new($false, $true))
        $jsonText | ConvertFrom-Json | Out-Null
        $mojibakePattern = '\uFFFD|\u00C3[\u0080-\u00BF]|\u00C2[\u0080-\u00BF]|\u00E2[\u20AC\u201A\u0192\u201E\u2026\u2020\u2021\u02C6\u2030\u0160\u2039\u0152\u017D\u2018\u2019\u201C\u201D\u2022\u2013\u2014\u02DC\u2122\u0161\u203A\u0153\u017E\u0178]'
        if ([regex]::IsMatch($jsonText, $mojibakePattern)) {
            Add-Failure "Probable text encoding corruption in $(Get-RelativePath $file.FullName)"
        }
    } catch {
        Add-Failure "Invalid JSON in $(Get-RelativePath $file.FullName): $($_.Exception.Message)"
    }
}

Write-Host "Checking posts and front matter..."
$contentFiles = @($repositoryFiles | Where-Object {
    $_.Name -notin @('README.md', 'AGENTS.md') -and (Get-RelativePath $_.FullName) -match '^(_posts|_drafts)/[^/]+\.md$|^pages/[^/]+\.(md|html)$|^[^/]+\.md$'
})
foreach ($file in $contentFiles) {
    $relative = Get-RelativePath $file.FullName
    $content = Get-Content -Raw -LiteralPath $file.FullName
    if ($content -notmatch '(?s)^---\r?\n.+?\r?\n---(?:\r?\n|$)') {
        Add-Failure "Missing or malformed front matter in $relative"
    }
    if ($file.Directory.Name -eq "_posts" -and $file.Name -notmatch '^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.md$') {
        Add-Failure "Invalid post filename: $relative"
    }
}

Write-Host "Checking local asset references..."
$referenceFiles = $repositoryFiles | Where-Object { $_.Extension -in '.md', '.html', '.scss', '.js', '.css' }
foreach ($file in $referenceFiles) {
    $content = Get-Content -Raw -LiteralPath $file.FullName
    foreach ($match in [regex]::Matches($content, '(?<![A-Za-z0-9.:])/assets/[A-Za-z0-9_.\-/]+')) {
        $assetPath = $match.Value.TrimEnd('.', ',', ';', ':')
        if ($assetPath.EndsWith('/')) { continue }
        $diskPath = Join-Path $root $assetPath.TrimStart('/')
        if ($assetPath -eq '/assets/main.css') {
            $diskPath = Join-Path $root 'assets/main.scss'
        }
        if (-not (Test-Path -LiteralPath $diskPath -PathType Leaf)) {
            Add-Failure "Missing asset $assetPath referenced by $(Get-RelativePath $file.FullName)"
        }
    }
}

Write-Host "Checking storm catalog..."
$audioRoot = Join-Path $root "assets/audio"
$catalogPath = Join-Path $audioRoot "storms.json"
if (Test-Path -LiteralPath $catalogPath) {
    $catalog = @(Get-Content -Raw -LiteralPath $catalogPath | ConvertFrom-Json)
    $catalogFiles = @($catalog | ForEach-Object { $_.file } | Where-Object { $_ -and $_ -notmatch '^https?://' })
    foreach ($name in $catalogFiles) {
        if (-not (Test-Path -LiteralPath (Join-Path $audioRoot $name) -PathType Leaf)) {
            Add-Failure "Storm catalog references missing file: assets/audio/$name"
        }
    }
    $uncataloged = $repositoryFiles | Where-Object {
        $_.Extension -eq '.m4a' -and $_.Directory.FullName -eq $audioRoot -and $_.Name -notin $catalogFiles
    }
    foreach ($file in $uncataloged) {
        Add-Failure "Audio file is missing from storms.json: assets/audio/$($file.Name)"
    }
}

Write-Host "Checking file sizes..."
$repositoryFiles | Where-Object { $_.Length -ge 100MB } |
    ForEach-Object { Add-Failure "File exceeds GitHub's 100 MiB limit: $(Get-RelativePath $_.FullName)" }

if ($failures.Count -gt 0) {
    throw "Repository checks failed with $($failures.Count) error(s)."
}

Write-Host "Repository checks passed ($($jsonFiles.Count) JSON files, $($contentFiles.Count) content files)." -ForegroundColor Green
