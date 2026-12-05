"""Institutions a message reaches (phase P2b), shared by notifications and the institution space.

``o`` is an ``org.organization`` row and ``m`` a ``notify.message`` row:

* an "organizations" message: active institutions in the message's gouvernorats (all when empty) and of its kinds
  (all when empty);
* report 18 (م3): a published geographic alert also reaches the space of every active institution inside its area
  (its gouvernorats, or the drawn or délégation polygon containing the institution's place; national when empty).
  Its kinds, when given, are those asked to acknowledge it (schools, hospitals...), never a limit on who sees it.
"""

ORG_TARGET = """
    o.status = 'active' AND (
      (m.audience = 'organizations'
        AND (cardinality(m.gouvernorat_codes) = 0 OR o.gouvernorat_code = ANY(m.gouvernorat_codes))
        AND (cardinality(m.org_kinds) = 0 OR o.kind = ANY(m.org_kinds)))
      OR (m.kind = 'alert' AND (
        (cardinality(m.gouvernorat_codes) = 0 AND m.area_polygon IS NULL)
        OR (m.area_polygon IS NULL AND o.gouvernorat_code = ANY(m.gouvernorat_codes))
        OR (m.area_polygon IS NOT NULL AND o.location IS NOT NULL
            AND ST_Intersects(m.area_polygon, CAST(o.location AS geometry)))))
    )
"""

#: Whether this institution must acknowledge the message: an alert asks only the kinds it names (all when empty).
ORG_ACK = "(m.ack_required AND (m.kind <> 'alert' OR cardinality(m.org_kinds) = 0 OR o.kind = ANY(m.org_kinds)))"
