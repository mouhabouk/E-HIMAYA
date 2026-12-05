"""Self-audit on duplication, item 9 (Yamen 2026-12-05): a partner body and its institution are one place.

The institutions (``org.organization``, among them the health institutions the hospitals' capacity reads) and the
bodies of the contact system (``liaison.body``: guard, police, health...) were two registers with nothing between
them, so a hospital or a regional health directorate could be kept twice with different data.

* liaison.body.org_id: a body may name the institution it is (optional, ON DELETE SET NULL: nothing stored is
  removed). Bodies already kept are linked when one active institution of the same gouvernorat carries the same name.
* The institution is the source of the place: a linked body takes its address, position, map feature and phone when
  it is linked, and again each time the institution changes them (a trigger with the owner's rights, so the row-level
  security of the institution's own user does not hide the body). The body keeps its name, category, officials and
  channel: the contact system's own data.

Revision ID: 0158_body_institution
Revises: 0157_axis_memory_share
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0158_body_institution"
down_revision: str | None = "0157_axis_memory_share"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body ADD COLUMN org_id uuid REFERENCES org.organization (id) ON DELETE SET NULL;
CREATE INDEX ix_body_org ON liaison.body (org_id) WHERE org_id IS NOT NULL;

-- The place of a linked body is its institution's.
CREATE FUNCTION liaison.body_from_org() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public AS $$
DECLARE
    o record;
BEGIN
    IF NEW.org_id IS NOT NULL THEN
        SELECT address, location, feature_id, contact_phone INTO o FROM org.organization WHERE id = NEW.org_id;
        IF FOUND THEN
            NEW.address := coalesce(o.address, NEW.address);
            NEW.location := coalesce(o.location, NEW.location);
            NEW.feature_id := coalesce(o.feature_id, NEW.feature_id);
            NEW.public_phone := coalesce(o.contact_phone, NEW.public_phone);
        END IF;
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER tr_body_from_org BEFORE INSERT OR UPDATE OF org_id, address, location, feature_id, public_phone
    ON liaison.body FOR EACH ROW EXECUTE FUNCTION liaison.body_from_org();

CREATE FUNCTION liaison.org_to_bodies() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public AS $$
BEGIN
    UPDATE liaison.body
       SET address = coalesce(NEW.address, address),
           location = coalesce(NEW.location, location),
           feature_id = coalesce(NEW.feature_id, feature_id),
           public_phone = coalesce(NEW.contact_phone, public_phone),
           updated_at = now()
     WHERE org_id = NEW.id;
    RETURN NEW;
END
$$;
CREATE TRIGGER tr_org_to_bodies AFTER UPDATE OF address, location, feature_id, contact_phone ON org.organization
    FOR EACH ROW
    WHEN (OLD.address IS DISTINCT FROM NEW.address OR NOT (OLD.location::geometry ~= NEW.location::geometry)
          OR OLD.feature_id IS DISTINCT FROM NEW.feature_id OR OLD.contact_phone IS DISTINCT FROM NEW.contact_phone)
    EXECUTE FUNCTION liaison.org_to_bodies();

-- Bodies already kept: linked to the one active institution of the same gouvernorat with the same name.
UPDATE liaison.body b SET org_id = m.org_id
  FROM (
    SELECT b2.id AS body_id, min(o.id::text)::uuid AS org_id
      FROM liaison.body b2
      JOIN org.organization o
        ON lower(btrim(o.name)) = lower(btrim(b2.name))
       AND o.status = 'active'
       AND (b2.gouvernorat_code IS NULL OR o.gouvernorat_code = b2.gouvernorat_code)
     GROUP BY b2.id
    HAVING count(*) = 1
  ) m
 WHERE b.id = m.body_id AND b.org_id IS NULL;
"""

DOWNGRADE = """
DROP TRIGGER tr_org_to_bodies ON org.organization;
DROP FUNCTION liaison.org_to_bodies();
DROP TRIGGER tr_body_from_org ON liaison.body;
DROP FUNCTION liaison.body_from_org();
ALTER TABLE liaison.body DROP COLUMN org_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
