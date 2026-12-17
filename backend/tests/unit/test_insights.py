from datetime import date

from app.domain.insights import (
    InsightTransaction,
    category_breakdown,
    detect_anomalies,
    detect_recurring,
    monthly_totals,
)


def tx(i:str,day:int,amount:int,merchant:str,category:str|None=None)->InsightTransaction:return InsightTransaction(i,date(2026,day//30+1,day%30+1),amount,merchant,category)
def test_monthly_totals_exclude_transfers_and_track_fees()->None:
    items=[tx("1",1,200000,"Salary","income"),tx("2",2,-50000,"Rent","housing"),tx("3",3,-1000,"Fee","bank-fees"),tx("4",4,-5000,"Move","transfers")]
    assert monthly_totals(items)=={"money_in_cents":200000,"money_out_cents":51000,"net_cents":149000,"fees_cents":1000}
def test_category_breakdown_descending()->None:
    result=category_breakdown([tx("1",1,-100,"A","dining"),tx("2",2,-500,"B","housing")]);assert result[0]["category"]=="housing"
def test_recurring_monthly_detection()->None:
    items=[InsightTransaction(str(i),date(2026,i,1),-9900,"NETFLIX","subscriptions") for i in range(1,5)]
    result=detect_recurring(items);assert len(result)==1 and result[0].occurrence_count==4
def test_anomaly_explains_large_charge()->None:
    items=[InsightTransaction("1",date(2026,1,1),-10000,"SHOP"),InsightTransaction("2",date(2026,2,1),-11000,"SHOP"),InsightTransaction("3",date(2026,3,1),-30000,"SHOP")]
    result=detect_anomalies(items);assert result and "usual" in result[0].explanation
