"""Keep SQLite stock history append-only as on PostgreSQL."""
from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None

def upgrade():
    if op.get_bind().dialect.name == "sqlite":
        for action in ("UPDATE", "DELETE"):
            op.execute(f"""CREATE TRIGGER stock_transactions_no_{action.lower()}
                BEFORE {action} ON stock_transactions
                BEGIN SELECT RAISE(ABORT, 'Stock transactions are append-only'); END""")

def downgrade():
    if op.get_bind().dialect.name == "sqlite":
        for action in ("update", "delete"):
            op.execute(f"DROP TRIGGER stock_transactions_no_{action}")
