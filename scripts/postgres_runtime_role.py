"""Create a fresh, non-login runtime permission group using a database owner DSN.

Credentials and login membership are managed separately by the deployment owner.
This never grants schema creation, ownership, TRUNCATE or migration privileges.
"""
import argparse
import os

from scripts.postgres_bootstrap import REQUIRED, validate


def provision(dsn, role, *, family_only=False):
    import psycopg
    from psycopg import sql

    validate(dsn)
    with psycopg.connect(dsn) as connection:
        schema, database = connection.execute(
            "SELECT current_schema(), current_database()"
        ).fetchone()
        # A fresh group avoids silently preserving inherited/previous grants.
        if connection.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone():
            raise RuntimeError("Runtime permission group already exists; inspect its privileges explicitly")
        connection.execute(sql.SQL(
            "CREATE ROLE {} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        ).format(sql.Identifier(role)))
        connection.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(database), sql.Identifier(role)))
        # PostgreSQL privileges are additive: PUBLIC CREATE would undermine this group.
        if connection.execute(
            "SELECT has_schema_privilege(%s, %s, 'CREATE')", (role, schema)
        ).fetchone()[0]:
            raise RuntimeError("Remove PUBLIC schema CREATE privileges before provisioning runtime access")
        connection.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.Identifier(schema), sql.Identifier(role)))
        privileges = {table: "SELECT, INSERT, UPDATE, DELETE" for table in REQUIRED}
        if family_only:
            privileges = {
                "schools": "SELECT", "staff_accounts": "SELECT", "parent_accounts": "SELECT",
                "staff_sessions": "SELECT, INSERT, DELETE", "parent_sessions": "SELECT, INSERT, DELETE",
                "escalations": "SELECT", "circular_groups": "SELECT, INSERT, DELETE",
                "circulars": "SELECT, INSERT, UPDATE", "family_reports": "SELECT, INSERT, UPDATE",
                "family_children": "SELECT, INSERT, UPDATE", "child_progress": "SELECT, INSERT, UPDATE",
                "reminder_preferences": "SELECT, INSERT, UPDATE",
                "reminder_attempts": "SELECT, INSERT, UPDATE",
                "circular_receipts": "SELECT, INSERT, UPDATE, DELETE",
            }
        for table, grants in privileges.items():
            connection.execute(sql.SQL(
                f"GRANT {grants} ON TABLE {{}}.{{}} TO {{}}"
            ).format(sql.Identifier(schema), sql.Identifier(table), sql.Identifier(role)))
        # Only grant usage on sequences actually owned by application columns.
        sequences = connection.execute("""
            SELECT DISTINCT ns.nspname, seq.relname FROM pg_class seq
            JOIN pg_namespace ns ON ns.oid=seq.relnamespace
            JOIN pg_depend dep ON dep.objid=seq.oid AND dep.deptype IN ('a','i')
            JOIN pg_class tab ON tab.oid=dep.refobjid
            JOIN pg_namespace tn ON tn.oid=tab.relnamespace
            WHERE seq.relkind='S' AND tn.nspname=%s AND tab.relname=ANY(%s)
        """, (schema, [name for name, grants in privileges.items() if "INSERT" in grants])).fetchall()
        for namespace, sequence in sequences:
            connection.execute(sql.SQL("GRANT USAGE ON SEQUENCE {}.{} TO {}").format(
                sql.Identifier(namespace), sql.Identifier(sequence), sql.Identifier(role)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True)
    parser.add_argument("--family-only", action="store_true")
    args = parser.parse_args()
    provision(os.environ["SCHOOL_POSTGRES_ADMIN_DSN"], args.role, family_only=args.family_only)
    print("Runtime permission group created; login credentials were not changed")
