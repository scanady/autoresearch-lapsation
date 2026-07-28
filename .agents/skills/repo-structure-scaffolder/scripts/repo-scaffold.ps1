<#
.SYNOPSIS
    Scaffold the starter shell for a new repository.
.PARAMETER TargetPath
    Target directory. Default: current working directory.
.PARAMETER ProjectName
    Project name used in file stubs. Default: target directory name.
.PARAMETER DryRun
    Show what would be created without writing files.
.PARAMETER Force
    Overwrite files that already exist.
.PARAMETER SkipCommonSkills
    Do not install common skills into .agents/skills.
.PARAMETER SkillsSourceUrl
    Git repository for common skills.
.PARAMETER SkillsSourceRef
    Git branch, tag, or commit for common skills.
.EXAMPLE
    .\repo-scaffold.ps1 -TargetPath C:\new-repo -ProjectName "my-project"
.EXAMPLE
    .\repo-scaffold.ps1 -DryRun
#>
param(
    [string]$TargetPath  = (Get-Location).Path,
    [string]$ProjectName = '',
    [switch]$DryRun,
    [switch]$Force,
    [switch]$SkipCommonSkills,
    [string]$SkillsSourceUrl = 'https://github.com/scanady/nexus-skills.git',
    [string]$SkillsSourceRef = 'main'
)

$scriptDir = Split-Path $MyInvocation.MyCommand.Path -Parent
$templateRoot = Join-Path $scriptDir '..\assets\starter'
$commonSkillsFile = Join-Path $scriptDir '..\assets\common-skills.txt'
. (Join-Path $scriptDir '_lib\validators.ps1')

$rulesPath = Join-Path $scriptDir '..\references\path-rules.json'
$rules     = Get-PathRules -RulesPath $rulesPath

if (-not $ProjectName) {
    if (Test-Path $TargetPath -PathType Container) {
        $ProjectName = Split-Path (Resolve-Path -LiteralPath $TargetPath).Path -Leaf
    } else {
        $ProjectName = Split-Path $TargetPath -Leaf
    }
}

Write-Host 'Repository Scaffold' -ForegroundColor Cyan
Write-Host '===================' -ForegroundColor Cyan
Write-Host ("Target  : {0}" -f $TargetPath)
Write-Host ("Project : {0}" -f $ProjectName)
if ($DryRun) { Write-Host '[DRY RUN]' -ForegroundColor Yellow }
Write-Host ''

# ── Create files ──────────────────────────────────────────────────────────────
$created = 0
$skipped = 0
$errors  = 0
$warnings = 0

function Get-CommonSkills {
    param([string]$Path)

    if (-not (Test-Path $Path -PathType Leaf)) {
        return @()
    }

    return Get-Content -Path $Path |
        ForEach-Object { ($_ -replace '#.*$', '').Trim() } |
        Where-Object { $_ }
}

function Install-CommonSkills {
    param(
        [string]$TargetPath,
        [string]$SourceUrl,
        [string]$SourceRef,
        [string]$SkillsFile,
        [switch]$DryRun,
        [switch]$Force,
        [switch]$Skip
    )

    if ($Skip) {
        Write-Host '  -- Skip common skills' -ForegroundColor Gray
        return @{ created = 0; skipped = 0; warnings = 0 }
    }

    if (-not (Test-Path $SkillsFile -PathType Leaf)) {
        Write-Host ('  !! Common skills list missing: {0}' -f $SkillsFile) -ForegroundColor Yellow
        return @{ created = 0; skipped = 0; warnings = 1 }
    }

    $skills = @(Get-CommonSkills -Path $SkillsFile)
    if ($skills.Count -eq 0) {
        Write-Host '  -- No common skills configured' -ForegroundColor Gray
        return @{ created = 0; skipped = 0; warnings = 0 }
    }

    if ($DryRun) {
        Write-Host ('  >> Install common skills from {0}#{1}' -f $SourceUrl, $SourceRef) -ForegroundColor Cyan
        foreach ($skill in $skills) {
            Write-Host ('     - .agents/skills/{0}' -f $skill) -ForegroundColor Cyan
        }
        return @{ created = 0; skipped = 0; warnings = 0 }
    }

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        Write-Host '  !! git is required to install common skills' -ForegroundColor Yellow
        return @{ created = 0; skipped = 0; warnings = 1 }
    }

    $tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid().ToString())
    $result = @{ created = 0; skipped = 0; warnings = 0 }

    try {
        & git clone --depth 1 --branch $SourceRef $SourceUrl $tempRoot *> $null
        if ($LASTEXITCODE -ne 0) {
            Write-Host ('  !! Failed to clone common skills source: {0}#{1}' -f $SourceUrl, $SourceRef) -ForegroundColor Yellow
            $result.warnings++
            return $result
        }

        $targetSkillsDir = Join-Path $TargetPath '.agents\skills'
        New-Item -ItemType Directory -Path $targetSkillsDir -Force | Out-Null

        foreach ($skill in $skills) {
            $sourceDir = Join-Path $tempRoot ('skills\{0}' -f $skill)
            if (-not (Test-Path $sourceDir -PathType Container)) {
                $sourceDir = Join-Path $tempRoot ('.agents\skills\{0}' -f $skill)
            }

            if (-not (Test-Path $sourceDir -PathType Container)) {
                Write-Host ('  !! Missing common skill in source: {0}' -f $skill) -ForegroundColor Yellow
                $result.warnings++
                continue
            }

            $destination = Join-Path $targetSkillsDir $skill
            if ((Test-Path $destination) -and (-not $Force)) {
                Write-Host ('  -- Skip (exists) : .agents/skills/{0}' -f $skill) -ForegroundColor Gray
                $result.skipped++
                continue
            }

            if (Test-Path $destination) {
                Remove-Item -Path $destination -Recurse -Force
            }

            Copy-Item -Path $sourceDir -Destination $destination -Recurse
            Write-Host ('  OK Installed     : .agents/skills/{0}' -f $skill) -ForegroundColor Green
            $result.created++
        }
    } finally {
        if (Test-Path $tempRoot) {
            Remove-Item -Path $tempRoot -Recurse -Force
        }
    }

    return $result
}

foreach ($relativePath in $rules.starter_shell.paths) {
    $resolvedPath = $relativePath.Replace('{project-name}', $ProjectName)
    $normPath    = $resolvedPath -replace '/', '\'
    $fullPath    = Join-Path $TargetPath $normPath
    $templatePath = Join-Path $templateRoot ($relativePath -replace '/', '\')
    $wasExisting = Test-Path $fullPath

    if ($wasExisting -and (-not $Force)) {
        Write-Host ('  -- Skip (exists) : {0}' -f $resolvedPath) -ForegroundColor Gray
        $skipped++
        continue
    }

    if ($DryRun) {
        if ($wasExisting) {
            Write-Host ('  >> Overwrite     : {0}' -f $resolvedPath) -ForegroundColor Cyan
        } else {
            Write-Host ('  >> Create        : {0}' -f $resolvedPath) -ForegroundColor Cyan
        }
        $created++
        continue
    }

    try {
        $dir = Split-Path $fullPath -Parent
        if (-not (Test-Path $dir)) {
            New-Item -ItemType Directory -Path $dir -Force | Out-Null
        }

        if (-not (Test-Path $templatePath -PathType Leaf)) {
            throw "Template not found: $templatePath"
        }

        $content = Get-Content -Path $templatePath -Raw
        $content = $content.Replace('{Project Name}', $ProjectName).Replace('{project-name}', $ProjectName)
        Set-Content -Path $fullPath -Value $content -Encoding UTF8

        if ($wasExisting) {
            Write-Host ('  OK Overwrote     : {0}' -f $resolvedPath) -ForegroundColor Green
        } else {
            Write-Host ('  OK Created       : {0}' -f $resolvedPath) -ForegroundColor Green
        }
        $created++
    } catch {
        Write-Host ('  X  Failed        : {0} -- {1}' -f $resolvedPath, $_) -ForegroundColor Red
        $errors++
    }
}

$skillResult = Install-CommonSkills -TargetPath $TargetPath -SourceUrl $SkillsSourceUrl -SourceRef $SkillsSourceRef -SkillsFile $commonSkillsFile -DryRun:$DryRun -Force:$Force -Skip:$SkipCommonSkills
$created += $skillResult.created
$skipped += $skillResult.skipped
$warnings += $skillResult.warnings

Write-Host ''
Write-Host ('Created : {0}' -f $created)
Write-Host ('Skipped : {0}' -f $skipped)
Write-Host ('Warnings: {0}' -f $warnings)
if ($errors -gt 0) {
    Write-Host ('Errors  : {0}' -f $errors) -ForegroundColor Red
}

if ((-not $DryRun) -and ($created -gt 0)) {
    Write-Host ''
    Write-Host 'Starter shell ready. Run repo-audit.ps1 to verify.' -ForegroundColor Green
    Write-Host 'Add optional artifacts only when adoption triggers are met.' -ForegroundColor Gray
}

if ($errors -gt 0) { exit 1 }
exit 0
