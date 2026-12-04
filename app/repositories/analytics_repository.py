from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow


def get_device_analytics(session: Session) -> dict:
    totals = session.execute(
        select(
            func.count(DeviceRow.device_id),
            func.count(case((DeviceRow.status == "online", 1))),
            func.count(case((DeviceRow.status == "offline", 1))),
        )
    ).one()
    grouped = session.execute(
        select(DeviceRow.device_type, DeviceRow.status, func.count())
        .where(
            and_(
                DeviceRow.device_type.in_(["router", "switch", "server"]),
                or_(DeviceRow.status == "online", DeviceRow.status == "offline"),
            )
        )
        .group_by(DeviceRow.device_type, DeviceRow.status)
        .order_by(DeviceRow.device_type, DeviceRow.status)
    ).all()
    counts = {
        kind: {"device_type": kind, "online": 0, "offline": 0}
        for kind in ("router", "switch", "server")
    }
    for kind, status, count in grouped:
        counts[kind][status] = count

    per_device = (
        select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
        .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .order_by(DeviceRow.device_id)
    )
    repeated = (
        select(DeviceRow.device_id, DeviceRow.name, func.count(AlertRow.id).label("alert_count"))
        .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
        .group_by(DeviceRow.device_id, DeviceRow.name)
        .having(func.count(AlertRow.id) > 1)
        .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
    )
    ranked = select(
        AlertRow.id.label("id"),
        func.row_number().over(
            partition_by=AlertRow.device_id,
            order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
        ).label("rank"),
    ).subquery()
    latest = session.execute(
        select(AlertRow, DeviceRow.name)
        .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
        .join(ranked, ranked.c.id == AlertRow.id)
        .where(ranked.c.rank == 1)
        .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        .limit(10)
    ).all()
    return {
        "total_devices": totals[0],
        "online_count": totals[1],
        "offline_count": totals[2],
        "by_type": list(counts.values()),
        "total_alerts": session.scalar(select(func.count(AlertRow.id))),
        "alerts_per_device": [
            {"device_id": row.device_id, "name": row.name, "alert_count": row.alert_count}
            for row in session.execute(per_device)
        ],
        "repeated_alert_devices": [
            {"device_id": row.device_id, "name": row.name, "alert_count": row.alert_count}
            for row in session.execute(repeated)
        ],
        "latest_alerts": [
            {
                "id": alert.id,
                "device_id": alert.device_id,
                "name": name,
                "message": alert.message,
                "timestamp": (
                    alert.timestamp.replace(tzinfo=timezone.utc)
                    if alert.timestamp.tzinfo is None
                    else alert.timestamp
                ),
            }
            for alert, name in latest
        ],
    }
