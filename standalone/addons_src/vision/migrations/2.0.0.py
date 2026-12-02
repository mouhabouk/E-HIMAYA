"""From vision 1.0.0 to 2.0.0: the cameras and detections of the first version are kept.

* a camera gets its code (CAM-, TWR- or DRN- and its number), a key for its edge computer (kept encrypted in its own table, read by the administrator only), a full field of view of
  5 km and the status «active»; a camera of 1.0.0 without a kind is fixed;
* a detection keeps its camera, time, label and confidence: «crowd» becomes a person, «flood» other; its family follows
  the label; its state stays (new, confirmed, false alarm).
"""

import secrets

import sqlalchemy as sa

from ehimaya import crypto

LABEL = {"crowd": "person", "flood": "other"}
NAMES = {"fire": "لهب", "smoke": "دخان", "person": "شخص", "other": "أخرى"}


def migrate(conn):
    cam = sa.table("vision_camera", *[sa.column(c) for c in ("id", "kind", "code", "bearing_deg", "fov_deg",
                                                             "range_m", "status", "open_detections")])
    key = sa.table("vision_device_key", sa.column("camera_id"), sa.column("key"))
    for r in conn.execute(sa.select(cam.c.id, cam.c.kind)).fetchall():
        kind = r.kind or "fixed"
        prefix = {"tower": "TWR", "drone": "DRN"}.get(kind, "CAM")
        conn.execute(sa.update(cam).where(cam.c.id == r.id).values(
            kind=kind, code=f"{prefix}-{r.id:04d}", bearing_deg=0, fov_deg=360, range_m=5000, status="active", open_detections=0))
        conn.execute(sa.insert(key).values(camera_id=r.id, key=crypto.seal(secrets.token_hex(32), "vision.device_key.key")))
    det = sa.table("vision_detection", *[sa.column(c) for c in ("id", "name", "camera_id", "label", "family", "confidence", "state",
                                                                "frames_count", "governorate_id")],
                   sa.column("at", sa.DateTime), sa.column("first_at", sa.DateTime), sa.column("last_at", sa.DateTime))
    camgov = sa.table("vision_camera", sa.column("id"), sa.column("governorate_id"), sa.column("name"))
    rows = conn.execute(sa.select(camgov.c.id, camgov.c.governorate_id, camgov.c.name)).fetchall()
    gov = {r.id: r.governorate_id for r in rows}
    cname = {r.id: r.name for r in rows}
    for r in conn.execute(sa.select(det.c.id, det.c.camera_id, det.c.label, det.c.state, det.c.at)).fetchall():
        label = LABEL.get(r.label, r.label or "other")
        conn.execute(sa.update(det).where(det.c.id == r.id).values(
            label=label, name=f"{NAMES[label]} · {cname.get(r.camera_id, '')}", family="alert" if label in ("fire", "smoke") else "person", state=r.state or "new",
            frames_count=1, first_at=r.at, last_at=r.at, governorate_id=gov.get(r.camera_id)))
    for cid in gov:
        n = conn.execute(sa.select(sa.func.count()).select_from(det).where((det.c.camera_id == cid) & (det.c.state == "new"))).scalar()
        conn.execute(sa.update(cam).where(cam.c.id == cid).values(open_detections=n))
