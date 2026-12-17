param(
  [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
  [string]$OutDir = (Split-Path $RepoRoot -Parent)
)
$ErrorActionPreference = 'Stop'
# Export only the reviewed commit. Never copy the live working directory.
$revision = git -C $RepoRoot rev-parse --verify HEAD
if ($LASTEXITCODE) { throw 'Cannot resolve HEAD' }
$files = git -C $RepoRoot ls-tree -r --name-only $revision
if ($LASTEXITCODE -or $files -match '(^|/)(node_modules|dist|__pycache__|\.venv)/|\.db($|[-.])|\.sqlite[0-9]*$|(^|/)\.env$|^frontend/vite\.v3\.config\.mjs$') {
  throw 'Review the release file list before exporting.'
}
foreach ($kind in @('handoff-v3.1', 'qa-platform-local-v3.1')) {
  $target = Join-Path $OutDir "$kind-$($revision.Substring(0,8)).zip"
  if (Test-Path -LiteralPath $target) { throw "Archive already exists $target" }
  $paths = if ($kind -eq 'handoff-v3.1') { @('handoff-v3.1','docs/v3') } else { @('.') }
  git -C $RepoRoot archive --format=zip --output=$target $revision -- @paths
  if ($LASTEXITCODE) { throw "Failed to export $kind" }
  Write-Output $target
}
