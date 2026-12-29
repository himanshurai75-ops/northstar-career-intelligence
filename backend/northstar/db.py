from contextlib import contextmanager
from uuid import UUID


@contextmanager
def tenant_transaction(conn, tenant, *, snapshot=False):
    # Only pass the tenant resolved by the trusted service layer.
    key = str(UUID(str(tenant)))
    if conn.info.transaction_status != 0:
        raise ValueError("An idle connection is required")
    with conn.transaction():
        if snapshot:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        conn.execute("SELECT set_config('northstar.tenant', %s, true)", (key,))
        yield conn


def check_database(connect, error):
    try:
        with connect(connect_timeout=2, options="-c statement_timeout=2000") as conn:
            row = conn.execute("""SELECT current_user = 'ns_runtime'
                AND NOT rolsuper AND NOT rolbypassrls
                AND row_security_active('profiles'::regclass)
                AND row_security_active('tenants'::regclass)
                AND has_table_privilege('profiles','SELECT')
                FROM pg_roles WHERE rolname=current_user""").fetchone()
            return bool(row and row[0])
    except error:
        return False
