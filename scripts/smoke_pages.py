"""Compile/route check for every frontend page through the dev server (with a logged-in cookie)."""
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000"
c = httpx.Client(base_url=BASE, timeout=180)
r = c.post("/api/auth/login", json={"email": "talent.lead@sample-alj.example.com", "password": "Demo@2026!"})
print("login", r.status_code)
role = c.get("/api/roles").json()[0]["id"]
emp = c.get("/api/employees?scope=cards&page_size=1").json()["items"][0]["id"]
idp = c.get("/api/idps").json()[0]["id"]
cyc = c.get("/api/reviews").json()[0]["id"]
pages = ["/login", "/home", "/employees", "/roles", f"/roles/{role}", "/succession", "/talent", f"/talent/{emp}", "/assessments",
         "/reviews", f"/reviews/{cyc}", "/actions", "/idps", f"/idps/{idp}", "/me", "/analytics", "/assistant", "/governance",
         "/admin/import", "/admin/users", "/admin/roles", "/admin/settings", "/audit"]
bad = 0
for p in pages:
    s = c.get(p).status_code
    bad += s != 200
    print(f"{s} {p}")
print("FAILED" if bad else "ALL PAGES 200")
