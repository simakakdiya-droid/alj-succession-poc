"""Smoke test through the Next.js proxy (http://localhost:3000): cookie session + CSRF header + pages."""
import time

import httpx

BASE = "http://localhost:3000"
D = "sample-alj.example.com"
for _ in range(90):
    try:
        if httpx.get(f"{BASE}/login", timeout=30).status_code == 200:
            break
    except httpx.HTTPError:
        pass
    time.sleep(1)

c = httpx.Client(base_url=BASE, timeout=60)
print("login page", c.get("/login").status_code)
r = c.post("/api/auth/login", json={"email": f"hrbp.energy@{D}", "password": "Demo@2026!"})
print("login via proxy", r.status_code, "cookie set:", "alj_session" in c.cookies)
print("me (cookie)", c.get("/api/auth/me").json()["roles"])
print("home", c.get("/api/me/home").json())
print("cards total", c.get("/api/employees?scope=cards").json()["total"])
print("write without CSRF header ->", c.post("/api/auth/logout").status_code)
for page in ("/home", "/employees", "/admin/import", "/audit"):
    print("page", page, c.get(page).status_code)
print("logout", c.post("/api/auth/logout", headers={"X-Requested-With": "fetch"}).status_code)
print("me after logout", c.get("/api/auth/me").status_code)
