"""Initial migration

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create events table
    op.create_table(
        'events',
        sa.Column('id', sa.String(length=100), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('risk_level', sa.String(length=20), nullable=False),
        sa.Column('probability', sa.Float(), nullable=False),
        sa.Column('confidence', sa.Float(), nullable=False),
        sa.Column('volatility_factor', sa.Float(), nullable=False),
        sa.Column('timestamp', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expiry', sa.DateTime(timezone=True), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.Column('source', sa.String(length=100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_events_category', 'events', ['category'])
    op.create_index('ix_events_is_active', 'events', ['is_active'])
    op.create_index('ix_events_risk_level', 'events', ['risk_level'])

    # Create positions table
    op.create_table(
        'positions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('wallet_address', sa.String(length=100), nullable=False),
        sa.Column('exchange', sa.String(length=50), nullable=False),
        sa.Column('symbol', sa.String(length=50), nullable=False),
        sa.Column('side', sa.String(length=10), nullable=False),
        sa.Column('size', sa.Float(), nullable=False),
        sa.Column('entry_price', sa.Float(), nullable=False),
        sa.Column('current_price', sa.Float(), nullable=False),
        sa.Column('leverage', sa.Float(), nullable=False),
        sa.Column('liquidation_price', sa.Float(), nullable=False),
        sa.Column('unrealized_pnl', sa.Float(), nullable=False),
        sa.Column('current_risk_score', sa.Float(), nullable=True),
        sa.Column('current_hedge_coefficient', sa.Float(), nullable=True),
        sa.Column('last_hedged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_positions_exchange', 'positions', ['exchange'])
    op.create_index('ix_positions_wallet_address', 'positions', ['wallet_address'])

    # Create risk_score_history table
    op.create_table(
        'risk_score_history',
        sa.Column('id', sa.String(length=100), nullable=False),
        sa.Column('position_id', sa.UUID(), nullable=False),
        sa.Column('position_value', sa.Float(), nullable=False),
        sa.Column('hedge_coefficient', sa.Float(), nullable=False),
        sa.Column('risk_score', sa.Float(), nullable=False),
        sa.Column('recommended_hedge_amount', sa.Float(), nullable=False),
        sa.Column('max_drawdown_risk', sa.Float(), nullable=False),
        sa.Column('events_at_time', sa.JSON(), nullable=True),
        sa.Column('was_hedged', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['position_id'], ['positions.id'], name='risk_score_history_position_id_fkey', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_risk_score_history_position_id', 'risk_score_history', ['position_id'])


def downgrade() -> None:
    op.drop_table('risk_score_history')
    op.drop_table('positions')
    op.drop_table('events')
