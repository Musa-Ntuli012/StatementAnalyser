from calendar import monthrange
from datetime import date
from html import escape

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser
from app.db.session import get_session
from app.domain.insights import category_breakdown, monthly_totals
from app.services.audit import record_audit
from app.services.insights import load_insight_transactions

router=APIRouter(prefix="/reports",tags=["reports"])
def zar(cents:int)->str:
    sign="-" if cents<0 else "";value=abs(cents);return f"{sign}R {value//100:,.0f}.{value%100:02d}".replace(","," ")
@router.get("/monthly.html",response_class=HTMLResponse)
async def monthly_report(user:CurrentUser,month:str=Query(pattern=r"^\d{4}-\d{2}$"),db:AsyncSession=Depends(get_session))->HTMLResponse:
    try: year,number=map(int,month.split("-"));start=date(year,number,1);end=date(year,number,monthrange(year,number)[1])
    except ValueError as exc:raise HTTPException(422,"Month must be a valid YYYY-MM value") from exc
    items=await load_insight_transactions(db,user_id=user.id,date_from=start,date_to=end);totals=monthly_totals(items);categories=category_breakdown(items)
    rows="".join(f"<tr><td>{escape(str(item['category']).replace('-',' ').title())}</td><td>{zar(-int(item['amount_cents']))}</td></tr>" for item in categories)
    html=f'''<!doctype html><html><head><meta charset="utf-8"><title>Statement Analyser report — {escape(month)}</title><style>body{{font:16px system-ui;color:#222;max-width:850px;margin:50px auto;padding:20px}}h1{{font:42px Georgia}}.totals{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}.totals div{{border:1px solid #bbb;padding:15px}}small{{display:block;color:#666}}table{{width:100%;border-collapse:collapse;margin-top:30px}}td,th{{padding:10px;border-bottom:1px solid #ddd;text-align:left}}td:last-child,th:last-child{{text-align:right}}@media print{{body{{margin:0}}}}</style></head><body><small>STATEMENT ANALYSER · PRIVATE LOCAL REPORT</small><h1>Monthly report</h1><p>{escape(start.strftime('%B %Y'))}</p><section class="totals"><div><small>Money in</small><b>{zar(totals['money_in_cents'])}</b></div><div><small>Money out</small><b>{zar(-totals['money_out_cents'])}</b></div><div><small>Net</small><b>{zar(totals['net_cents'])}</b></div><div><small>Fees</small><b>{zar(-totals['fees_cents'])}</b></div></section><h2>Spending by category</h2><table><thead><tr><th>Category</th><th>Amount</th></tr></thead><tbody>{rows}</tbody></table><p><small>Transfers are excluded. Generated locally by Statement Analyser.</small></p></body></html>'''
    await record_audit(db,user_id=user.id,event_type="monthly_report_generated",metadata={"month":month});await db.commit();return HTMLResponse(html,headers={"Content-Disposition":f'attachment; filename="statement-report-{month}.html"',"Cache-Control":"no-store"})
