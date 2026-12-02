"""From gis 1.0.0 to 2.0.0: the campaigns become survey layers and their points are kept, approved.

* a campaign becomes a layer with the plain card (name, address) and the defaults (merge 50 m, accuracy 30 m):
  planned or in the field = open, done = closed;
* a point of 1.0.0 was written by hand: it is kept where it is, approved, with its name, kind and notes on its card,
  numbered in its layer;
* a hazard zone without a governorate keeps its place; a saved place keeps its own.
"""

import sqlalchemy as sa

FIELDS = [{"key": "name", "label": "الاسم", "type": "text", "options": [], "min": None, "max": None, "required": True},
          {"key": "address", "label": "العنوان", "type": "text", "options": [], "min": None, "max": None, "required": False}]
STATE = {"plan": "open", "field": "open", "done": "closed"}


def migrate(conn):
    lay = sa.table("gis_survey_campaign", *[sa.column(c) for c in (
        "id", "state", "template", "radius_m", "accuracy_m", "published_version", "points_count")], sa.column("fields", sa.JSON))
    pt = sa.table("gis_survey_point", *[sa.column(c) for c in (
        "id", "campaign_id", "name", "kind", "notes", "number", "state", "origin", "confirmations", "locked")],
        sa.column("values", sa.JSON))
    for r in conn.execute(sa.select(lay.c.id, lay.c.state)).fetchall():
        conn.execute(sa.update(lay).where(lay.c.id == r.id).values(
            state=STATE.get(r.state, "open"), template="custom", radius_m=50, accuracy_m=30,
            fields=FIELDS, published_version=0))
    nums = {}
    for r in conn.execute(sa.select(pt.c.id, pt.c.campaign_id, pt.c.name, pt.c.kind, pt.c.notes).order_by(pt.c.id)).fetchall():
        nums[r.campaign_id] = nums.get(r.campaign_id, 0) + 1
        values = {k: v for k, v in (("name", r.name), ("kind", r.kind), ("notes", r.notes)) if v}
        conn.execute(sa.update(pt).where(pt.c.id == r.id).values(
            number=nums[r.campaign_id], values=values, state="approved", origin="hand",
            confirmations=0, locked=True))
    for lid, n in nums.items():
        conn.execute(sa.update(lay).where(lay.c.id == lid).values(points_count=n))
