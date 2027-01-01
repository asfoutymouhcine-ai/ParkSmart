"""Ajoute les révocations de JWT."""

from alembic import op  # Opérations de migration
import sqlalchemy as sa  # Types et colonnes SQL


revision = "92b741d3c8f6"  # Révision de la déconnexion
down_revision = "5e12a0c4b973"  # Migration utilisateurs existante
branch_labels = None  # Aucune branche parallèle
depends_on = None  # Aucune dépendance supplémentaire


def upgrade() -> None:  # Installe la révocation persistante
    op.create_table(
        "jetons_revoques",
        sa.Column("token_hash", sa.String(64), primary_key=True),  # Empreinte unique
        sa.Column("expires_at", sa.BigInteger(), nullable=False),  # Expiration obligatoire
    )
    # Accélère le nettoyage des expirations.
    op.create_index("ix_jetons_revoques_expires_at", "jetons_revoques", ["expires_at"])


def downgrade() -> None:  # Annule uniquement cette migration
    op.drop_table("jetons_revoques")  # Supprime aussi son index
