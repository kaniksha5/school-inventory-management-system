"""Initial inventory schema."""
from alembic import op
from app.db import Base
from app import models
revision = "001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    excluded = {"users", "auth_sessions", "resource_request_owners"}
    tables = [table for table in Base.metadata.sorted_tables if table.name not in excluded]
    Base.metadata.create_all(op.get_bind(), tables=tables)

def downgrade():
    Base.metadata.drop_all(op.get_bind())

