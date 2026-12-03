"""Generate docs/api/API_REFERENCE.md from the FastAPI OpenAPI schema (source of truth = code)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402

spec = app.openapi()
out = ["# API Reference", "",
       f"_Generated from the live OpenAPI schema by `scripts/gen_api_reference.py` — {len(spec['paths'])} paths. "
       "Interactive docs: http://localhost:8000/docs (when the backend is running)._", "",
       "All endpoints except `/api/health` and `/api/auth/login` require authentication (httpOnly cookie via the Next.js proxy, "
       "or `Authorization: Bearer <token>`). Cookie-authenticated writes must send `X-Requested-With: fetch`. "
       "Errors use `{\"error\": {\"code\", \"message\", \"details\"}}`. Permissions are listed in `docs/api/API_DESIGN.md`.", ""]
by_tag: dict[str, list] = {}
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        by_tag.setdefault((op.get("tags") or ["other"])[0], []).append((path, method.upper(), op))


def schema_fields(ref: dict | None) -> str:
    if not ref:
        return ""
    name = ref.get("$ref", "").split("/")[-1]
    s = spec.get("components", {}).get("schemas", {}).get(name)
    if not s or "properties" not in s:
        return ""
    req = set(s.get("required", []))
    return ", ".join(f"`{k}`{'*' if k in req else ''}" for k in s["properties"])


for tag in sorted(by_tag):
    out += [f"## {tag.title()}", "", "| Method | Path | Summary | Body fields (* required) | Query params |", "|---|---|---|---|---|"]
    for path, method, op in sorted(by_tag[tag], key=lambda x: (x[0], x[1])):
        body = ""
        rb = op.get("requestBody", {}).get("content", {})
        if "application/json" in rb:
            body = schema_fields(rb["application/json"].get("schema"))
        elif "multipart/form-data" in rb:
            body = "multipart: " + schema_fields(rb["multipart/form-data"].get("schema"))
        qp = ", ".join(f"`{p['name']}`" for p in op.get("parameters", []) if p.get("in") == "query")
        summary = op.get("summary", "").replace("|", "/")
        out.append(f"| {method} | `{path}` | {summary} | {body} | {qp} |")
    out.append("")

(ROOT / "docs" / "api" / "API_REFERENCE.md").write_text("\n".join(out), encoding="utf-8")
print("written", len(spec["paths"]), "paths")
