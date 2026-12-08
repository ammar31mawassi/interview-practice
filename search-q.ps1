# Keep native stderr and exit codes available to the calling shell.
$PSNativeCommandUseErrorActionPreference = $false
$entry = Join-Path $PSScriptRoot 'search_q.py'
$piped = @($input)
if (Get-Command py -CommandType Application -ErrorAction SilentlyContinue) {
    $python = 'py'
    $pythonArgs = @('-3', '-X', 'utf8', $entry)
} elseif (Get-Command python -CommandType Application -ErrorAction SilentlyContinue) {
    $python = 'python'
    $pythonArgs = @('-X', 'utf8', $entry)
} else {
    Write-Error 'Install Python 3.10 or newer, then run setup.ps1 again.'
    exit 1
}
if ($piped.Count) {
    $OutputEncoding = [Text.UTF8Encoding]::new($false)
    $piped | & $python @pythonArgs @args
} else {
    & $python @pythonArgs @args
}
exit $LASTEXITCODE
