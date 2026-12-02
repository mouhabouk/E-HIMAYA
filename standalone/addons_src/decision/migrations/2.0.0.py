"""From decision 1.0.0 to 2.0.0: the indicators and boards of the first version are kept.

* an indicator of 1.0.0 is a manual indicator (code «manual», source «manual»), with its value, unit, period and
  governorate; the computed indicators come from the hourly job;
* a board keeps its name, audience and description, and is national.

The declared rules are added by the system's hooks after the update.
"""

import sqlalchemy as sa


def migrate(conn):
    ind = sa.table("decision_indicator", sa.column("id"), sa.column("code"), sa.column("source"))
    conn.execute(sa.update(ind).values(code="manual", source="manual"))
