"""kind (xarajat/kirim) va counterparty (qarz kimga/kimdan)

Ilgari kirim (➕) xabarlari umuman saqlanmasdi. Endi ular ham shu jadvalga
`kind='income'` bilan yoziladi. Mavjud yozuvlarning hammasi xarajat.

Revision ID: 006
Revises: 005
Create Date: 2026-12-17

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "expenses",
        sa.Column("kind", sa.String(length=10), nullable=False, server_default="expense"),
    )
    op.add_column(
        "expenses",
        sa.Column("counterparty", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("expenses", "counterparty")
    op.drop_column("expenses", "kind")
