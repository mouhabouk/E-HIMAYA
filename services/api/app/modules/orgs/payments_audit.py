"""The auditor's panel of the online payments of the early-warning cameras (Yamen 2026-11-15).

The roles the system administrator names in ``orgs.payment_auditors`` (the general inspectorate by default) read every
payment of a period with its institution and request, the totals by state, the price list in force and each change of
it (who, when, before and after, from the audit journal), and export the same to Excel or PDF. Each row carries the
checks an auditor makes: the amount paid is the request's amount, and a paid request was issued (or is refunded).
"""

import html
import io
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import print_footer
from app.core.db import as_system
from app.modules.audit.models import AuditLog
from app.modules.geo.models import Gouvernorat
from app.modules.orgs import cameras
from app.modules.orgs.models import CameraPayment, CameraRequest, Organization
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service

STATES = ("created", "paid", "failed", "cancelled", "refund_due", "refunded")
STATE_AR = {
    "created": "مفتوح",
    "paid": "مدفوع",
    "failed": "مرفوض",
    "cancelled": "ملغى",
    "refund_due": "يُستردّ",
    "refunded": "استُردّ",
}
PROVIDER_AR = {"sim": "محاكاة [SIM]", "clictopay": "ClicToPay", "konnect": "Konnect"}
ROW_LIMIT = 5000


@dataclass(slots=True)
class Row:
    id: uuid.UUID
    created_at: datetime
    paid_at: datetime | None
    org_id: uuid.UUID
    org_name: str
    org_identifier: str
    gouvernorat_code: int | None
    gouvernorat_name: str | None
    request_id: uuid.UUID
    request_state: str
    devices: int
    # The request carries the institution's bridge (its first purchase).
    bridge: bool
    months: list[int]
    provider: str
    provider_ref: str | None
    amount_millimes: int
    state: str
    # The auditor's checks.
    amount_matches: bool
    issued: bool
    flags: list[str]


@dataclass(slots=True)
class PriceChange:
    at: datetime
    actor: str
    reason: str | None
    before: Any
    after: Any


@dataclass(slots=True)
class Report:
    date_from: date
    date_to: date
    gouvernorat_code: int | None
    rows: list[Row]
    totals: dict[str, dict[str, int]]
    prices: dict[str, Any]
    prices_updated_by: str | None
    prices_updated_at: datetime | None
    price_changes: list[PriceChange] = field(default_factory=list)
    truncated: bool = False

    @property
    def flagged(self) -> int:
        return sum(1 for row in self.rows if row.flags)


async def auditor_roles(session: AsyncSession) -> frozenset[str]:
    value = await settings_service.get(session, settings_domain.PAYMENT_AUDITORS)
    default = settings_domain.DEFAULTS[settings_domain.PAYMENT_AUDITORS]
    return frozenset(value if isinstance(value, list) else default)


def _flags(payment: CameraPayment, request: CameraRequest) -> tuple[bool, bool, list[str]]:
    matches = payment.amount_millimes == request.amount_millimes
    issued = request.state == cameras.APPROVED
    flags: list[str] = []
    if not matches:
        flags.append("amount_differs")
    if payment.state == "paid" and not issued and request.state != cameras.PENDING:
        flags.append("paid_not_issued")
    if payment.state == "paid" and request.state == cameras.PENDING:
        flags.append("waiting_issuer")
    if payment.state == "refund_due":
        flags.append("refund_due")
    if payment.provider == "sim":
        flags.append("simulation")
    return matches, issued, flags


async def report(
    session: AsyncSession,
    date_from: date,
    date_to: date,
    gouvernorat_code: int | None,
    state: str | None = None,
    provider: str | None = None,
) -> Report:
    """Every payment opened between the two days (both included), in the gouvernorat when one is given."""
    start = datetime.combine(date_from, time.min, UTC)
    end = datetime.combine(date_to + timedelta(days=1), time.min, UTC)
    query = (
        select(CameraPayment, CameraRequest, Organization, Gouvernorat.name_ar)
        .join(CameraRequest, CameraRequest.id == CameraPayment.request_id)
        .join(Organization, Organization.id == CameraPayment.org_id)
        .outerjoin(Gouvernorat, Gouvernorat.code == Organization.gouvernorat_code)
        .where(CameraPayment.created_at >= start, CameraPayment.created_at < end)
    )
    if gouvernorat_code is not None:
        query = query.where(Organization.gouvernorat_code == gouvernorat_code)
    if state:
        query = query.where(CameraPayment.state == state)
    if provider:
        query = query.where(CameraPayment.provider == provider)
    # The auditor's roles are checked by the caller; the rows of every institution are read in the system's scope.
    async with as_system(session):
        found = (await session.execute(query.order_by(CameraPayment.created_at).limit(ROW_LIMIT + 1))).all()
        changes = (
            await session.scalars(
                select(AuditLog)
                .where(
                    AuditLog.action == "settings.update",
                    AuditLog.target == f"setting:{settings_domain.CAMERA_PRICES}",
                )
                .order_by(AuditLog.at.desc())
                .limit(100)
            )
        ).all()
    rows: list[Row] = []
    totals: dict[str, dict[str, int]] = {s: {"count": 0, "millimes": 0} for s in STATES}
    for payment, request, org, g_name in found[:ROW_LIMIT]:
        matches, issued, flags = _flags(payment, request)
        rows.append(
            Row(
                id=payment.id,
                created_at=payment.created_at,
                paid_at=payment.paid_at,
                org_id=org.id,
                org_name=org.name,
                org_identifier=org.identifier,
                gouvernorat_code=org.gouvernorat_code,
                gouvernorat_name=g_name,
                request_id=request.id,
                request_state=request.state,
                devices=cameras.devices(request.lines),
                bridge=request.bridge,
                months=sorted({int(line.get("months", 12)) for line in request.lines}),
                provider=payment.provider,
                provider_ref=payment.provider_ref,
                amount_millimes=payment.amount_millimes,
                state=payment.state,
                amount_matches=matches,
                issued=issued,
                flags=flags,
            )
        )
        bucket = totals.setdefault(payment.state, {"count": 0, "millimes": 0})
        bucket["count"] += 1
        bucket["millimes"] += payment.amount_millimes
    stored = next((r for r in await settings_service.rows(session) if r.key == settings_domain.CAMERA_PRICES), None)
    return Report(
        date_from=date_from,
        date_to=date_to,
        gouvernorat_code=gouvernorat_code,
        rows=rows,
        totals=totals,
        prices=await cameras.prices(session),
        prices_updated_by=stored.updated_by_name or stored.updated_by if stored is not None else None,
        prices_updated_at=stored.updated_at if stored is not None and stored.version else None,
        price_changes=[
            PriceChange(
                at=c.at,
                actor=c.actor,
                reason=c.reason,
                before=(c.details or {}).get("before"),
                after=(c.details or {}).get("after"),
            )
            for c in changes
        ],
        truncated=len(found) > ROW_LIMIT,
    )


# ---------------------------------------------------------------- exports


def dinars(millimes: int) -> str:
    return f"{millimes / 1000:,.3f}"


def _when(value: datetime | None) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M") if value else ""


def price_lines(prices: dict[str, Any]) -> list[tuple[str, str]]:
    out = [
        (
            f"{tier['devices']} جهاز لسنة" if tier["devices"] == 1 else f"{tier['devices']} أجهزة لسنة",
            f"{tier['year_tnd']:.3f}",
        )
        for tier in prices.get("tiers", [])
    ]
    out.append(("كل جهاز إضافي لسنة", f"{float(prices.get('extra_device_year_tnd', 0)):.3f}"))
    out.append(("الجسر (مرة واحدة مع أول اقتناء)", f"{float(prices.get('bridge_tnd', 0)):.3f}"))
    return out


def _tiers_text(value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    return "، ".join(f"{a}: {b}" for a, b in price_lines(value))


FLAG_AR = {
    "amount_differs": "المبلغ يخالف مبلغ الطلب",
    "paid_not_issued": "مدفوع ولم تصدر رموزه",
    "waiting_issuer": "مدفوع وينتظر المكلّف بالإصدار",
    "refund_due": "يجب استرداده",
    "simulation": "محاكاة [SIM]",
}


def title(report_: Report) -> str:
    return f"تدقيق الدفع الإلكتروني لكاميرات الإنذار المبكر، من {report_.date_from} إلى {report_.date_to}"


_CSS = """
@page { size: A4 landscape; margin: 12mm 10mm 14mm 10mm; }
body { font-family: "Noto Naskh Arabic", "Noto Sans Arabic", "DejaVu Sans", sans-serif; font-size: 8.5pt;
  color: #1b1b1b; direction: rtl; text-align: right; }
.brand { font-size: 10pt; color: #555; border-bottom: 3px solid #b71c1c; padding-bottom: 5px; }
h1 { font-size: 16pt; color: #b71c1c; margin: 6mm 0 3mm; }
h3 { font-size: 10pt; margin: 8px 0 3px; }
.sim { margin: 3mm 0; padding: 5px 9px; border: 2px solid #b45309; background: #fff7e6; color: #92400e;
  font-weight: bold; }
table { width: 100%; border-collapse: collapse; margin-top: 3px; }
tr { page-break-inside: avoid; }
th, td { border: 1px solid #bbb; padding: 2px 4px; }
th { background: #f1f1f1; font-weight: bold; text-align: center; }
td.num { text-align: center; direction: ltr; unicode-bidi: isolate; }
tr.flag td { background: #fff4e5; }
.small { font-size: 7.5pt; color: #555; }
"""


def render_html(report_: Report) -> str:
    e = html.escape
    sim = (
        '<div class="sim">[SIM] في هذه الفترة دفعات محاكاة، لا مال حقيقي فيها</div>'
        if any(r.provider == "sim" for r in report_.rows)
        else ""
    )
    totals = "".join(
        f"<tr><td>{e(STATE_AR[s])}</td><td class='num'>{t['count']}</td>"
        f"<td class='num'>{dinars(t['millimes'])}</td></tr>"
        for s, t in report_.totals.items()
        if t["count"]
    )
    prices = "".join(f"<tr><td>{e(k)}</td><td class='num'>{e(v)}</td></tr>" for k, v in price_lines(report_.prices))
    changes = "".join(
        f"<tr><td class='num'>{_when(c.at)}</td><td>{e(c.actor)}</td><td>{e(_tiers_text(c.before))}</td>"
        f"<td>{e(_tiers_text(c.after))}</td><td>{e(c.reason or '')}</td></tr>"
        for c in report_.price_changes
    )
    rows = "".join(
        f"<tr{' class=flag' if r.flags else ''}><td class='num'>{_when(r.created_at)}</td>"
        f"<td class='num'>{_when(r.paid_at)}</td><td>{e(r.org_name)}</td><td class='num'>{e(r.org_identifier)}</td>"
        f"<td>{e(r.gouvernorat_name or '')}</td><td class='num'>{r.devices}{' + جسر' if r.bridge else ''}</td>"
        f"<td class='num'>{', '.join(str(m) for m in r.months)}</td>"
        f"<td>{e(PROVIDER_AR.get(r.provider, r.provider))}</td>"
        f"<td class='num'>{e(r.provider_ref or '')}</td><td class='num'>{dinars(r.amount_millimes)}</td>"
        f"<td>{e(STATE_AR.get(r.state, r.state))}</td><td>{e('، '.join(FLAG_AR[f] for f in r.flags))}</td></tr>"
        for r in report_.rows
    )
    cut = f"<p class='small'>القائمة مقتصرة على أول {ROW_LIMIT} دفعة: ضيّق الفترة.</p>" if report_.truncated else ""
    updated = (
        f"<p class='small'>آخر تعديل: {e(report_.prices_updated_by or '')} في {_when(report_.prices_updated_at)}</p>"
        if report_.prices_updated_at
        else "<p class='small'>الأسعار الافتراضية، لم تُعدَّل بعد.</p>"
    )
    head = title(report_)
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{e(head)}</title>
<style>{_CSS}</style></head><body>
<div class="brand">منصة ء-حماية · الديوان الوطني للحماية المدنية · كاميرات الإنذار المبكر</div>
<h1>{e(head)}</h1>{sim}
<h3>المجاميع حسب الحالة (بالدينار)</h3>
<table><tr><th>الحالة</th><th>العدد</th><th>المبلغ</th></tr>{totals}</table>
<h3>الأسعار السارية (بالدينار)</h3>
<table><tr><th>البند</th><th>السعر</th></tr>{prices}</table>{updated}
<h3>تعديلات الأسعار</h3>
<table><tr><th>التاريخ</th><th>من</th><th>قبل</th><th>بعد</th><th>السبب</th></tr>{changes}</table>
<h3>الدفعات ({len(report_.rows)}، منها {report_.flagged} بملاحظة)</h3>{cut}
<table><tr><th>فُتح</th><th>دُفع</th><th>المؤسسة</th><th>المعرّف</th><th>الولاية</th><th>الأجهزة</th><th>الأشهر</th>
<th>المزوّد</th><th>مرجع المزوّد</th><th>المبلغ</th><th>الحالة</th><th>ملاحظات التدقيق</th></tr>{rows}</table>
<p class="small">الأوقات بالتوقيت العالمي (UTC). المبلغ المدفوع يُقارَن بمبلغ الطلب الذي حسبته المنظومة
عند تقديم الاستمارة.</p>
</body></html>"""


def render_pdf(report_: Report) -> bytes:
    from weasyprint import HTML

    page = print_footer.apply(
        render_html(report_),
        ["منصة ء-حماية · الديوان الوطني للحماية المدنية", title(report_)],
        f"e-Himaya camera payments audit {report_.date_from} {report_.date_to}",
    )
    pdf: bytes = HTML(string=page).write_pdf()
    return pdf


def render_xlsx(report_: Report) -> bytes:
    """Three sheets: the payments (one row each, amounts in dinars as numbers), the totals, the prices and changes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    bold = Font(bold=True)
    grey = PatternFill("solid", fgColor="EEEEEE")
    amber = PatternFill("solid", fgColor="FFF4E5")
    wb = Workbook()
    ws = wb.active
    ws.title = "PAIEMENTS"
    ws.sheet_view.rightToLeft = True
    head = [
        "فُتح (UTC)",
        "دُفع (UTC)",
        "المؤسسة",
        "المعرّف",
        "الولاية",
        "الأجهزة",
        "الجسر",
        "الأشهر",
        "المزوّد",
        "مرجع المزوّد",
        "المبلغ (د.ت)",
        "الحالة",
        "حالة الطلب",
        "المبلغ يطابق الطلب",
        "ملاحظات التدقيق",
        "معرّف الدفعة",
        "معرّف الطلب",
    ]
    ws.append(head)
    for cell in ws[1]:
        cell.font, cell.fill = bold, grey
    for r in report_.rows:
        ws.append(
            [
                _when(r.created_at),
                _when(r.paid_at),
                r.org_name,
                r.org_identifier,
                r.gouvernorat_name or "",
                r.devices,
                "نعم" if r.bridge else "",
                ", ".join(str(m) for m in r.months),
                PROVIDER_AR.get(r.provider, r.provider),
                r.provider_ref or "",
                r.amount_millimes / 1000,
                STATE_AR.get(r.state, r.state),
                r.request_state,
                "نعم" if r.amount_matches else "لا",
                "، ".join(FLAG_AR[f] for f in r.flags),
                str(r.id),
                str(r.request_id),
            ]
        )
        if r.flags:
            for cell in ws[ws.max_row]:
                cell.fill = amber
        ws.cell(ws.max_row, 11).number_format = "#,##0.000"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col, width in zip(
        "ABCDEFGHIJKLMNOPQ", (17, 17, 32, 14, 12, 8, 6, 8, 14, 22, 12, 10, 12, 10, 34, 38, 38), strict=True
    ):
        ws.column_dimensions[col].width = width

    tot = wb.create_sheet("SYNTHESE")
    tot.sheet_view.rightToLeft = True
    tot.append([title(report_)])
    tot["A1"].font = Font(bold=True, size=13)
    tot.append(["الحالة", "العدد", "المبلغ (د.ت)"])
    for cell in tot[2]:
        cell.font, cell.fill = bold, grey
    for s, t in report_.totals.items():
        tot.append([STATE_AR.get(s, s), t["count"], t["millimes"] / 1000])
        tot.cell(tot.max_row, 3).number_format = "#,##0.000"
    tot.append([])
    tot.append(["دفعات بملاحظة", report_.flagged])
    if report_.truncated:
        tot.append([f"القائمة مقتصرة على أول {ROW_LIMIT} دفعة"])
    tot.column_dimensions["A"].width = 28

    pr = wb.create_sheet("TARIFS")
    pr.sheet_view.rightToLeft = True
    pr.append(["البند", "السعر (د.ت)"])
    for cell in pr[1]:
        cell.font, cell.fill = bold, grey
    for k, v in price_lines(report_.prices):
        pr.append([k, float(v)])
    pr.append([])
    pr.append(["آخر تعديل", report_.prices_updated_by or "", _when(report_.prices_updated_at)])
    pr.append([])
    pr.append(["تعديلات الأسعار"])
    pr.append(["التاريخ (UTC)", "من", "قبل", "بعد", "السبب"])
    for cell in pr[pr.max_row]:
        cell.font, cell.fill = bold, grey
    for c in report_.price_changes:
        pr.append([_when(c.at), c.actor, _tiers_text(c.before), _tiers_text(c.after), c.reason or ""])
    for col, width in zip("ABCDE", (24, 22, 48, 48, 30), strict=True):
        pr.column_dimensions[col].width = width

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
