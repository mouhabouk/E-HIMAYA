"""The life of a report («حياة البلاغ», Yamen 2026-11-19): the stages an intervention went through, read from the
times the platform already keeps (no table of its own).

* The report's line: received (first call or report) → means sent (first order) → en route → on scene (first unit)
  → under control (the first team report «تمت السيطرة», OS7) → closed.
* One line per engaged unit, from the order to the return to its unit, as in the mission record (phase S2).
* One line per partner body informed by phone (OS20): informed → called → commitment.

A stage is ``done`` with its time, ``current`` (the next one, waiting since the stage before), ``todo``, ``skipped``
(the step the team said it does not need, with its reason; a stage never reached once the report closed) or
``failed`` (a cancelled order, a body never reached).
"""

from typing import Literal

State = Literal["done", "current", "todo", "skipped", "failed"]

LIFE = ("received", "dispatched", "en_route", "on_scene", "controlled", "closed")
UNIT = ("ordered", "acknowledged", "en_route", "on_scene", "left_scene", "at_hospital", "available", "back_at_unit")
PARTNER = ("informed", "called", "committed")

# The minutes after which a waiting stage turns orange on every surface (one source for the dashboard, the large
# screen and the staff app): the room's three minutes to send means, the crew's two minutes to leave, fifteen to reach.
LATE_AFTER_MIN: dict[str, int] = {"dispatched": 3, "en_route": 2, "on_scene": 15}

# The mission record's column of each unit stage.
UNIT_FIELDS: dict[str, str] = {
    "ordered": "created_at",
    "acknowledged": "acknowledged_at",
    "en_route": "en_route_at",
    "on_scene": "on_scene_at",
    "left_scene": "left_scene_at",
    "at_hospital": "at_hospital_at",
    "available": "available_at",
    "back_at_unit": "back_at_unit_at",
}
# The resources that take a casualty to hospital: their line shows the hospital stage.
TRANSPORTING = frozenset({"ambulance"})
