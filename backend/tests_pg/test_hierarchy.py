"""Hierarchy counts and relationship consistency on PostgreSQL."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Customer, Project, Rig
from app.services.reference import build_hierarchy


def test_seeded_hierarchy_rig_assignment_counts(seeded_db: Session) -> None:
    total = seeded_db.scalar(select(func.count()).select_from(Rig))
    assigned = seeded_db.scalar(
        select(func.count()).select_from(Rig).where(Rig.customer_id.isnot(None))
    )
    unassigned = seeded_db.scalar(
        select(func.count()).select_from(Rig).where(Rig.customer_id.is_(None))
    )
    assert (total, assigned, unassigned) == (57, 19, 38)
    assert assigned + unassigned == total


def test_hierarchy_tree_places_every_rig(seeded_db: Session) -> None:
    tree = build_hierarchy(seeded_db)
    assigned = sum(
        len(customer.rigs)
        for region in tree.regions
        for country in region.countries
        for customer in country.customers
    )
    unassigned = sum(
        len(country.unassigned_rigs)
        for region in tree.regions
        for country in region.countries
    )
    assert len(tree.regions) == 7
    assert assigned == 19
    assert unassigned == 38
    assert assigned + unassigned == 57


def test_rig_customer_country_consistency(seeded_db: Session) -> None:
    mismatched = seeded_db.scalar(
        select(func.count(Rig.id))
        .join(Customer, Rig.customer_id == Customer.id)
        .where(Rig.country_id != Customer.country_id)
    )
    assert mismatched == 0


def test_project_customer_matches_rig_customer(seeded_db: Session) -> None:
    mismatched = seeded_db.scalar(
        select(func.count(Project.id))
        .join(Rig, Project.rig_id == Rig.id)
        .where(
            Rig.customer_id.isnot(None),
            Project.customer_id != Rig.customer_id,
        )
    )
    assert mismatched == 0
