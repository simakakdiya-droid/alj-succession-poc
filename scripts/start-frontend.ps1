# Start the Next.js frontend on http://localhost:3000 (proxies /api/* to the backend)
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\frontend"
npm run dev -- --port 3000
