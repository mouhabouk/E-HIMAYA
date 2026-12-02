"""From partners 1.0.0 to 2.0.0: the bodies and agreements of the first version are kept.

* a body is national (it had no governorate) and in the contact system; «security» becomes the national police, a
  ministry or another kind «other»; the army, health and associations keep their kind; no official yet;
* an agreement keeps its body, subject and dates: signed when it has a signing date (expired when its end has passed,
  by the periodic job), a draft otherwise; it gets its own signing key (encrypted) and the phone as channel.
"""

import secrets

import sqlalchemy as sa

from ehimaya import crypto

KIND = {"security": "police", "ministry": "other"}


def migrate(conn):
    a = sa.table("partners_agency", sa.column("id"), sa.column("kind"), sa.column("active"), sa.column("officials_count"))
    for r in conn.execute(sa.select(a.c.id, a.c.kind)).fetchall():
        conn.execute(sa.update(a).where(a.c.id == r.id).values(kind=KIND.get(r.kind, r.kind or "other"), active="yes", officials_count=0))
    g = sa.table("partners_agreement", sa.column("id"), sa.column("signed_on"), sa.column("state"), sa.column("key"), sa.column("channel"),
                 sa.column("share_severity"), sa.column("share_reporter"), sa.column("ack_attempts"))
    for r in conn.execute(sa.select(g.c.id, g.c.signed_on)).fetchall():
        conn.execute(sa.update(g).where(g.c.id == r.id).values(
            state="signed" if r.signed_on else "draft", key=crypto.seal(secrets.token_hex(32), "partners.agreement.key"),
            channel="phone", share_severity="yes", share_reporter="no", ack_attempts=3))
