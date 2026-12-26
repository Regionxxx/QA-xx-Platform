param(
  [string]$Container = "postgresdb",
  [string]$Database = "crapi",
  [string]$User = "admin",
  [switch]$Confirm
)

if (-not $Confirm) {
  throw "This operation anonymizes only qa-*@example.com crAPI accounts. Re-run with -Confirm."
}

$sql = @"
BEGIN;
UPDATE user_login
SET email = 'cleaned-' || id || '@invalid.local',
    password = '[qa-cleaned]',
    jwt_token = NULL,
    api_key = NULL,
    code = NULL
WHERE email LIKE 'qa-%@example.com';
COMMIT;
"@

$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($sql))
docker exec $Container sh -lc "echo $encoded | base64 -d | psql -v ON_ERROR_STOP=1 -U $User -d $Database"
if ($LASTEXITCODE -ne 0) { throw "crAPI test data cleanup failed" }
Write-Output "crAPI QA accounts were anonymized. Historical QA evidence remains unchanged."
