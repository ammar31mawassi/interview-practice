[CmdletBinding()]
param([string]$ProfilePath = $PROFILE.CurrentUserAllHosts)

$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'search-q.ps1'
& $launcher catalog status | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'The interview-practice catalog could not be initialized.' }

$null = New-Item -ItemType Directory -Force (Split-Path -Parent $ProfilePath)
$old = if (Test-Path -LiteralPath $ProfilePath) { [IO.File]::ReadAllText($ProfilePath) } else { '' }
$escaped = $launcher.Replace("'", "''")
$body = '$piped = @($input); if ($piped.Count) {{ $piped | & ''{0}'' @args }} else {{ & ''{0}'' @args }}' -f $escaped
$definition = "function global:search-q { $body }"
$block = "# BEGIN Interview Practice`r`n$definition`r`n# END Interview Practice"
$pattern = '(?ms)^# BEGIN Interview Practice\r?\n.*?^# END Interview Practice[^\r\n]*'
$new = if ($old -match $pattern) {
    [regex]::Replace($old, $pattern, [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $block })
} else { $old.TrimEnd() + "`r`n`r`n$block`r`n" }
if ($new -ne $old) {
    $encoding = if (Test-Path -LiteralPath $ProfilePath) {
        $reader = [IO.StreamReader]::new($ProfilePath, $true)
        try { $null = $reader.Peek(); $reader.CurrentEncoding } finally { $reader.Dispose() }
    } else { [Text.UTF8Encoding]::new($true) }
    [IO.File]::WriteAllText($ProfilePath, $new, $encoding)
}
Set-Item -Path Function:global:search-q -Value ([scriptblock]::Create($body))
Write-Host "Installed search-q in $ProfilePath and this session."
