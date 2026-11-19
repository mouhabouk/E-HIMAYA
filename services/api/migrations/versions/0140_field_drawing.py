"""The shared intervention field map, OS26 (Yamen 2026-11-19; additions/41-field-map).

The commander, the team leaders and the rooms draw the civil-protection symbols of one intervention on one map: the
forward command post, the hot and warm zones, the safety perimeter, a sector and its leader, a water point, casualties
with their number, an entry, the assembly point, the access route, the wind and a note. Built inside the platform (no
code, library or server of TAK: Yamen refused the TAK link in OS24).

* ``ops.field_symbol``: the list of symbols the system administrator sets (the name in Arabic, French and English, the
  colour, the shape: a point, a line or an area). ``hot`` marks the symbols whose area is a hot zone: a team inside one
  that is not registered in the roll call («نداء الحضور», OS7) raises the alert.
* ``ops.field_drawing``: a symbol drawn on an intervention: its shape (geography), its text and number, who drew it,
  from which device, the device's time and the server's, a unique id for the phone's offline queue (sent again, it is
  not doubled) and a soft deletion.
* ``ops.field_drawing_event``: the history of every drawing (added, edited, removed), for the replay of the map.

A closed intervention freezes its map (the closed-record rule, Yamen 2026-11-18): the trigger
``ops.field_drawing_frozen`` refuses every change once ``ops.incident.status`` is closed, merged or dissolved, except a
drawing made on a phone before the closing and received after it (the offline queue): it is kept and marked ``late``.

Revision ID: 0140_field_drawing
Revises: 0139_liaison_exchange
Create Date: 2026-11-19
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0140_field_drawing"
down_revision: str | None = "0139_liaison_exchange"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
CREATE TABLE ops.field_symbol (
    key              text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{{1,30}}$'),
    name_ar          text NOT NULL CHECK (char_length(btrim(name_ar)) BETWEEN 2 AND 60),
    name_fr          text NOT NULL CHECK (char_length(btrim(name_fr)) BETWEEN 2 AND 60),
    name_en          text NOT NULL CHECK (char_length(btrim(name_en)) BETWEEN 2 AND 60),
    colour           text NOT NULL CHECK (colour ~ '^#[0-9a-fA-F]{{6}}$'),
    shape            text NOT NULL CHECK (shape IN ('point', 'line', 'area')),
    counted          boolean NOT NULL DEFAULT false,
    hot              boolean NOT NULL DEFAULT false,
    position         smallint NOT NULL DEFAULT 100,
    active           boolean NOT NULL DEFAULT true,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    updated_by_name  text,
    CHECK (NOT hot OR shape = 'area')
);
-- The twelve symbols of the prototype (Yamen 2026-11-19: «نبدأ بها، ويضيف مدير النظام رموز الديوان لاحقا»).
INSERT INTO ops.field_symbol (key, name_ar, name_fr, name_en, colour, shape, counted, hot, position) VALUES
    ('command_post', 'مركز القيادة المتقدّم', 'Poste de commandement avancé', 'Forward command post', '#1e3a8a',
     'point', false, false, 10),
    ('hot_zone', 'منطقة خطر ساخنة', 'Zone d''exclusion (chaude)', 'Hot zone', '#b91c1c', 'area', false, true, 20),
    ('warm_zone', 'منطقة دافئة', 'Zone contrôlée (tiède)', 'Warm zone', '#d97706', 'area', false, false, 30),
    ('perimeter', 'محيط الأمان', 'Périmètre de sécurité', 'Safety perimeter', '#2563eb', 'area', false, false, 40),
    ('sector', 'قطاع وقائده', 'Secteur et son chef', 'Sector and its leader', '#7c3aed', 'area', false, false, 50),
    ('water', 'نقطة ماء', 'Point d''eau', 'Water point', '#0284c7', 'point', false, false, 60),
    ('casualty', 'مصاب', 'Victime', 'Casualty', '#dc2626', 'point', true, false, 70),
    ('entry', 'مدخل', 'Accès', 'Entry', '#15803d', 'point', false, false, 80),
    ('assembly', 'نقطة تجمّع', 'Point de regroupement', 'Assembly point', '#16a34a', 'point', false, false, 90),
    ('access_route', 'طريق الوصول', 'Itinéraire d''accès', 'Access route', '#0f766e', 'line', false, false, 100),
    ('wind', 'اتجاه الريح', 'Direction du vent', 'Wind direction', '#475569', 'line', false, false, 110),
    ('note', 'ملاحظة', 'Note', 'Note', '#a16207', 'point', false, false, 120);

CREATE TABLE ops.field_drawing (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id      uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    symbol           text NOT NULL REFERENCES ops.field_symbol(key),
    shape            geography(GEOMETRY, 4326) NOT NULL,
    text             text CHECK (char_length(text) <= 300),
    count            smallint CHECK (count BETWEEN 1 AND 999),
    by_kind          text NOT NULL CHECK (by_kind IN ('room', 'crew')),
    by_subject       text NOT NULL,
    by_name          text,
    assignment_id    uuid REFERENCES ops.assignment(id) ON DELETE SET NULL,
    device_id        uuid,
    -- The device's time (the order of the offline queue, and the rule of a drawing received after the closing) and
    -- the server's.
    drawn_at         timestamptz NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    client_uid       uuid NOT NULL UNIQUE,
    late             boolean NOT NULL DEFAULT false,
    aw_marker_id     uuid REFERENCES aw.marker(id) ON DELETE SET NULL,
    deleted_at       timestamptz,
    deleted_by_name  text,
    version          integer NOT NULL DEFAULT 1,
    CHECK (GeometryType(shape::geometry) IN ('POINT', 'LINESTRING', 'POLYGON'))
);
CREATE INDEX ix_ops_field_drawing_incident ON ops.field_drawing (incident_id, drawn_at);
CREATE INDEX ix_ops_field_drawing_shape ON ops.field_drawing USING gist (shape);

CREATE TABLE ops.field_drawing_event (
    id               bigserial PRIMARY KEY,
    drawing_id       uuid NOT NULL REFERENCES ops.field_drawing(id) ON DELETE CASCADE,
    incident_id      uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    at               timestamptz NOT NULL DEFAULT now(),
    kind             text NOT NULL CHECK (kind IN ('add', 'edit', 'delete')),
    symbol           text NOT NULL,
    shape            geography(GEOMETRY, 4326),
    text             text,
    count            smallint,
    by_name          text
);
CREATE INDEX ix_ops_field_drawing_event_incident ON ops.field_drawing_event (incident_id, at, id);

-- The closed-record rule: once the intervention is closed, merged or dissolved its map is frozen for every surface,
-- whoever writes (no scope lets it through). A drawing the phone made before the closing and sends after it (the
-- offline queue) is added and marked late; its history line follows it.
CREATE FUNCTION ops.field_drawing_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    inc_status text;
    inc_closed timestamptz;
BEGIN
    SELECT status, closed_at INTO inc_status, inc_closed FROM ops.incident
     WHERE id = CASE WHEN TG_OP = 'DELETE' THEN OLD.incident_id ELSE NEW.incident_id END;
    IF inc_status IS NULL OR inc_status = 'open' THEN
        RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    END IF;
    -- (Nested: a record's fields are resolved even behind a false AND, and the two tables differ.)
    IF TG_OP = 'INSERT' THEN
        IF TG_TABLE_NAME = 'field_drawing' THEN
            IF NEW.drawn_at <= coalesce(inc_closed, now()) AND NEW.by_kind = 'crew' THEN
                NEW.late := true;
                RETURN NEW;
            END IF;
        ELSIF NEW.kind = 'add' AND EXISTS (SELECT 1 FROM ops.field_drawing d WHERE d.id = NEW.drawing_id AND d.late)
        THEN
            RETURN NEW;
        END IF;
    END IF;
    RAISE EXCEPTION 'record_closed' USING ERRCODE = 'EH409';
END $$;
CREATE TRIGGER field_drawing_frozen BEFORE INSERT OR UPDATE OR DELETE ON ops.field_drawing
    FOR EACH ROW EXECUTE FUNCTION ops.field_drawing_frozen();
CREATE TRIGGER field_drawing_event_frozen BEFORE INSERT OR UPDATE OR DELETE ON ops.field_drawing_event
    FOR EACH ROW EXECUTE FUNCTION ops.field_drawing_frozen();

ALTER TABLE ops.field_drawing ENABLE ROW LEVEL SECURITY;
CREATE POLICY field_drawing_all ON ops.field_drawing USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE ops.field_drawing_event ENABLE ROW LEVEL SECURITY;
CREATE POLICY field_drawing_event_all ON ops.field_drawing_event USING ({_OWN}) WITH CHECK ({_OWN});

SELECT audit.journal_attach('ops.field_symbol', false);
SELECT audit.journal_attach('ops.field_drawing', false);
SELECT audit.journal_attach('ops.field_drawing_event', false);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DROP TABLE ops.field_drawing_event, ops.field_drawing, ops.field_symbol;
DROP FUNCTION ops.field_drawing_frozen();
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
