"""master directories, verification fields and multi-company activities

Revision ID: 7a1c2e9d4b30
Revises: faccc039aa57
Create Date: 2026-12-16 19:05:00.000000

Additive migration. Existing activities, projects and companies are preserved:
the new verification columns default to UNVERIFIED, customer/project links
become optional, and every existing activity is backfilled into the new
activity_service_companies association with its current primary company.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7a1c2e9d4b30"
down_revision: Union[str, Sequence[str], None] = "faccc039aa57"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

VERIFICATION = sa.Enum(
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "UNVERIFIED",
    name="verificationstatus",
    native_enum=False,
    length=24,
    create_constraint=False,
)


def upgrade() -> None:
    op.create_table(
        "rig_owners",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("country_id", sa.Integer(), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column(
            "verification_status",
            VERIFICATION,
            server_default=sa.text("'UNVERIFIED'"),
            nullable=False,
        ),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["country_id"], ["countries.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_rig_owners_code"), "rig_owners", ["code"], unique=True
    )
    op.create_index(
        op.f("ix_rig_owners_name"), "rig_owners", ["name"], unique=True
    )
    op.create_index(
        op.f("ix_rig_owners_country_id"), "rig_owners", ["country_id"]
    )
    op.create_index(
        op.f("ix_rig_owners_verification_status"),
        "rig_owners",
        ["verification_status"],
    )

    op.add_column(
        "customers", sa.Column("website", sa.String(length=500), nullable=True)
    )
    op.add_column(
        "customers", sa.Column("source_url", sa.String(length=1000), nullable=True)
    )
    op.add_column(
        "customers",
        sa.Column(
            "verification_status",
            VERIFICATION,
            server_default=sa.text("'UNVERIFIED'"),
            nullable=False,
        ),
    )
    op.add_column(
        "customers",
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("customers", sa.Column("notes", sa.Text(), nullable=True))
    op.create_index(
        op.f("ix_customers_verification_status"),
        "customers",
        ["verification_status"],
    )

    op.add_column("rigs", sa.Column("rig_owner_id", sa.Integer(), nullable=True))
    op.add_column(
        "rigs", sa.Column("location", sa.String(length=200), nullable=True)
    )
    op.add_column("rigs", sa.Column("water_depth_ft", sa.Integer(), nullable=True))
    op.add_column(
        "rigs", sa.Column("website", sa.String(length=500), nullable=True)
    )
    op.add_column(
        "rigs", sa.Column("source_url", sa.String(length=1000), nullable=True)
    )
    op.add_column(
        "rigs",
        sa.Column(
            "verification_status",
            VERIFICATION,
            server_default=sa.text("'UNVERIFIED'"),
            nullable=False,
        ),
    )
    op.add_column(
        "rigs",
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("rigs", sa.Column("notes", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_rigs_rig_owner_id",
        "rigs",
        "rig_owners",
        ["rig_owner_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_rigs_rig_owner_id"), "rigs", ["rig_owner_id"])
    op.create_index(
        op.f("ix_rigs_verification_status"), "rigs", ["verification_status"]
    )
    op.alter_column(
        "rigs", "customer_id", existing_type=sa.Integer(), nullable=True
    )

    op.add_column(
        "service_companies",
        sa.Column("website", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "service_companies",
        sa.Column("source_url", sa.String(length=1000), nullable=True),
    )
    op.add_column(
        "service_companies",
        sa.Column("hq_country_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "service_companies",
        sa.Column(
            "verification_status",
            VERIFICATION,
            server_default=sa.text("'UNVERIFIED'"),
            nullable=False,
        ),
    )
    op.add_column(
        "service_companies",
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "service_companies", sa.Column("notes", sa.Text(), nullable=True)
    )
    op.create_foreign_key(
        "fk_service_companies_hq_country_id",
        "service_companies",
        "countries",
        ["hq_country_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_service_companies_hq_country_id"),
        "service_companies",
        ["hq_country_id"],
    )
    op.create_index(
        op.f("ix_service_companies_verification_status"),
        "service_companies",
        ["verification_status"],
    )

    op.add_column(
        "service_types",
        sa.Column("source_url", sa.String(length=1000), nullable=True),
    )
    op.add_column(
        "service_types",
        sa.Column(
            "verification_status",
            VERIFICATION,
            server_default=sa.text("'UNVERIFIED'"),
            nullable=False,
        ),
    )
    op.add_column(
        "service_types",
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_service_types_verification_status"),
        "service_types",
        ["verification_status"],
    )

    op.alter_column(
        "activity_windows",
        "customer_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
    op.alter_column(
        "activity_windows",
        "project_id",
        existing_type=sa.Integer(),
        nullable=True,
    )

    op.create_table(
        "activity_service_companies",
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["activity_id"],
            ["activity_windows.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["service_companies.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("activity_id", "company_id"),
    )

    # Preserve the existing primary company on every activity.
    op.execute(
        """
        INSERT INTO activity_service_companies (activity_id, company_id)
        SELECT id, service_company_id
        FROM activity_windows
        WHERE service_company_id IS NOT NULL
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_table("activity_service_companies")

    op.alter_column(
        "activity_windows",
        "project_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.alter_column(
        "activity_windows",
        "customer_id",
        existing_type=sa.Integer(),
        nullable=False,
    )

    op.drop_index(
        op.f("ix_service_types_verification_status"),
        table_name="service_types",
    )
    op.drop_column("service_types", "last_verified_at")
    op.drop_column("service_types", "verification_status")
    op.drop_column("service_types", "source_url")

    op.drop_index(
        op.f("ix_service_companies_verification_status"),
        table_name="service_companies",
    )
    op.drop_index(
        op.f("ix_service_companies_hq_country_id"),
        table_name="service_companies",
    )
    op.drop_constraint(
        "fk_service_companies_hq_country_id",
        "service_companies",
        type_="foreignkey",
    )
    op.drop_column("service_companies", "notes")
    op.drop_column("service_companies", "last_verified_at")
    op.drop_column("service_companies", "verification_status")
    op.drop_column("service_companies", "hq_country_id")
    op.drop_column("service_companies", "source_url")
    op.drop_column("service_companies", "website")

    op.alter_column(
        "rigs", "customer_id", existing_type=sa.Integer(), nullable=False
    )
    op.drop_index(op.f("ix_rigs_verification_status"), table_name="rigs")
    op.drop_index(op.f("ix_rigs_rig_owner_id"), table_name="rigs")
    op.drop_constraint("fk_rigs_rig_owner_id", "rigs", type_="foreignkey")
    op.drop_column("rigs", "notes")
    op.drop_column("rigs", "last_verified_at")
    op.drop_column("rigs", "verification_status")
    op.drop_column("rigs", "source_url")
    op.drop_column("rigs", "website")
    op.drop_column("rigs", "water_depth_ft")
    op.drop_column("rigs", "location")
    op.drop_column("rigs", "rig_owner_id")

    op.drop_index(
        op.f("ix_customers_verification_status"), table_name="customers"
    )
    op.drop_column("customers", "notes")
    op.drop_column("customers", "last_verified_at")
    op.drop_column("customers", "verification_status")
    op.drop_column("customers", "source_url")
    op.drop_column("customers", "website")

    op.drop_index(
        op.f("ix_rig_owners_verification_status"), table_name="rig_owners"
    )
    op.drop_index(op.f("ix_rig_owners_country_id"), table_name="rig_owners")
    op.drop_index(op.f("ix_rig_owners_name"), table_name="rig_owners")
    op.drop_index(op.f("ix_rig_owners_code"), table_name="rig_owners")
    op.drop_table("rig_owners")
