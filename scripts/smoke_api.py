"""Quick API smoke check against a running backend (default http://127.0.0.1:8000)."""
import sys
import time

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PW = "Demo@2026!"  # local demo accounts only
D = "sample-alj.example.com"

for _ in range(30):
    try:
        httpx.get(f"{BASE}/api/health", timeout=2)
        break
    except httpx.HTTPError:
        time.sleep(1)

print("health", httpx.get(f"{BASE}/api/health").json())
bad = httpx.post(f"{BASE}/api/auth/login", json={"email": f"admin@{D}", "password": "wrong"})
print("bad login", bad.status_code, bad.json()["error"]["code"])
for who in ("admin", "programme.owner", "talent.lead", "hrbp.energy", "exec.automotive", "line.manager", "employee", "assessor"):
    r = httpx.post(f"{BASE}/api/auth/login", json={"email": f"{who}@{D}", "password": PW})
    tok = r.json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    me = httpx.get(f"{BASE}/api/auth/me", headers=h).json()
    users = httpx.get(f"{BASE}/api/admin/users", headers=h).status_code
    emps = httpx.get(f"{BASE}/api/employees?scope=cards&page_size=1", headers=h)
    audit = httpx.get(f"{BASE}/api/audit?page_size=1", headers=h).status_code
    print(f"{who:16} roles={me['roles']} perms={len(me['permissions'])} users={users} "
          f"cards={emps.json().get('total') if emps.status_code == 200 else emps.status_code} audit={audit}")
print("no token", httpx.get(f"{BASE}/api/auth/me").status_code)
