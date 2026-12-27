"""add sale reference

Revision ID: 61124ef8c0ac
Revises: ec8c987169d4
Create Date: 2026-12-26 13:24:05.923302

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "61124ef8c0ac"
down_revision: Union[str, Sequence[str], None] = "ec8c987169d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("sales", sa.Column("sale_reference", sa.String(50), nullable=True))
    op.execute("UPDATE sales SET sale_reference = 'legacy-' || id WHERE sale_reference IS NULL")
    with op.batch_alter_table(
        "sales", table_args=(sa.CheckConstraint("quantity > 0"),),
    ) as batch_op:
        batch_op.alter_column("sale_reference", existing_type=sa.String(50), nullable=False)
        batch_op.create_unique_constraint(
            "uq_sales_sale_reference",
            ["sale_reference"],
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table(
        "sales",
        schema=None,
        table_args=(sa.CheckConstraint("quantity > 0"),),
    ) as batch_op:
        batch_op.drop_constraint(
            "uq_sales_sale_reference",
            type_="unique",
        )
        batch_op.drop_column("sale_reference")
    # ### end Alembic commands ###
