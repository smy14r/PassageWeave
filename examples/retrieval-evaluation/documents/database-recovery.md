# Database incident recovery

## Point-in-time recovery

For a database with archived transaction logs, restore a base backup and replay logs up to a chosen timestamp.
Stop replay before the accidental deletion; restoring the newest snapshot alone may preserve that mistake.

## Recovery objectives

RPO bounds acceptable data loss, while RTO bounds acceptable restoration time.
Choose backup frequency for the recovery point objective and rehearse restoration for the recovery time objective.
