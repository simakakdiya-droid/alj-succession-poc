# Run all automated tests and save evidence to docs\testing\results
$root = Split-Path -Parent $PSScriptRoot
$out = "$root\docs\testing\results"; New-Item -ItemType Directory -Force $out | Out-Null
$py = "$root\backend\.venv\Scripts\python.exe"
Push-Location "$root\tests\backend"; & $py -m pytest -p no:warnings -rA --junitxml="$out\backend-junit.xml" | Tee-Object "$out\backend-pytest.txt"; Pop-Location
Push-Location "$root\tests\e2e"; & $py -m pytest -p no:warnings -rA --junitxml="$out\e2e-junit.xml" | Tee-Object "$out\e2e-pytest.txt"; Pop-Location
Push-Location "$root\frontend"; npx vitest run --reporter=verbose | Tee-Object "$out\frontend-vitest.txt"; npx tsc --noEmit; npx eslint src; Pop-Location
