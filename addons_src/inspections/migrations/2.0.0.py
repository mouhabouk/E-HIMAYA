"""From inspections 1.0.0 to 2.0.0: the establishments and visits of the first version stay as they were, read only,
for the general inspectorate («منشأة (الإصدار الأول)», «زيارة (الإصدار الأول)»); the inspections of the units and the
operations rooms start with the new models, and the first calculation model, the order recommendations and the policy
come from hooks.py."""


def migrate(conn):
    return None
