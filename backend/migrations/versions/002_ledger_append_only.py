"""Preserve historical stock entries."""
from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None

def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("""
        CREATE FUNCTION preserve_stock_transactions() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Stock transactions are append-only';
        END;
        $$ LANGUAGE plpgsql
        """)
        op.execute("""
        CREATE TRIGGER stock_transactions_append_only
        BEFORE UPDATE OR DELETE ON stock_transactions
        FOR EACH ROW EXECUTE FUNCTION preserve_stock_transactions()
        """)

def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER stock_transactions_append_only ON stock_transactions")
        op.execute("DROP FUNCTION preserve_stock_transactions()")
