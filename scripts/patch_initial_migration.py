"""One-off helper: add pg_trgm + append-only audit trigger to the initial migration."""
import glob
import sys

path = glob.glob(sys.argv[1] + "/*initial_schema.py")[0]
s = open(path, encoding="utf-8").read()
if "audit_log_block_change" in s:
    print("already patched")
    sys.exit(0)
s = s.replace('    """Upgrade schema."""\n', '    """Upgrade schema."""\n    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")\n', 1)
trigger = '''    # Append-only audit log: block UPDATE / DELETE at database level (audit trail integrity)
    op.execute("""
        CREATE OR REPLACE FUNCTION audit_log_block_change() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION 'audit_log is append-only'; END; $$ LANGUAGE plpgsql;
    """)
    op.execute("""CREATE TRIGGER trg_audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
                  FOR EACH ROW EXECUTE FUNCTION audit_log_block_change()""")
'''
idx = s.index("    # ### end Alembic commands ###")
s = s[:idx] + trigger + s[idx:]
s = s.replace('    """Downgrade schema."""\n', '    """Downgrade schema."""\n'
              '    op.execute("DROP TRIGGER IF EXISTS trg_audit_log_append_only ON audit_log")\n'
              '    op.execute("DROP FUNCTION IF EXISTS audit_log_block_change()")\n', 1)
open(path, "w", encoding="utf-8").write(s)
print("patched", path)
