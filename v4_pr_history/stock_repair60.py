"""Replay original R/exhaustion/V1.1 functions for one stock; no P estimation."""
import argparse
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"v2"))
from repair_score import repair_features
from exhaustion_signals import exhaustion_features
from experimental_indicators_v11 import experimental_indicators

def replay(code, root, output, days=60):
    root=Path(root)
    calendar=pd.read_csv(root/"calendar.csv")
    sessions=pd.DatetimeIndex(pd.to_datetime(calendar.date,errors="raise")).sort_values()
    if sessions.has_duplicates or len(sessions)<days+252:
        raise ValueError("Incomplete or duplicate trading calendar")
    d=pd.read_csv(root/f"{code}.csv")
    d["date"]=pd.to_datetime(d.date,errors="raise")
    d=d.sort_values("date")
    if d.date.duplicated().any() or not d.date.isin(sessions).all():
        raise ValueError("Duplicate or off-calendar OHLCV")
    fields=["open","high","low","close","volume"]
    for c in fields: d[c]=pd.to_numeric(d[c],errors="raise")
    if d[fields].isna().any().any(): raise ValueError("Missing OHLCV")
    rows=[]
    for day in sessions[-days:]:
        row={"code":code,"date":day.strftime("%Y-%m-%d"),"status":"missing","pressure_score":None}
        w=d[d.date<=day].tail(253).copy()
        if len(w)==253 and w.date.iloc[-1]==day:
            r=repair_features(w)
            e=exhaustion_features(w)
            row.update(status="ok",close=float(w.close.iloc[-1]),volume=float(w.volume.iloc[-1]),
                       repair_score=r["repair_score"],repair_stage=r["repair_stage"],
                       selloff_context=r["selloff_context"],early_window=r["early_window"],
                       distance_52week_low_pct=r["distance_52week_low_pct"],
                       drawdown_25d_pct=r["drawdown_25d_pct"],
                       exhaustion_watch=e["exhaustion_watch"],exhaustion_evidence_count=e["evidence_count"])
            row.update({"repair_"+k:v for k,v in r["repair_flags"].items()})
            row.update({"exhaustion_"+k:v for k,v in e["flags"].items()})
            row.update(experimental_indicators(w))
        rows.append(row)
    result=pd.DataFrame(rows)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(output,index=False,encoding="utf-8-sig")
    print(f"{code}: valid={(result.status=='ok').sum()}/{days}; P unavailable in single-stock replay",flush=True)
    if not (result.status=="ok").all(): raise SystemExit("Incomplete replay; inspect missing dates")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--code",default="002466")
    p.add_argument("--data",default="v4_pr_history/data/pilot")
    p.add_argument("--output",default="v4_pr_history/reports/repair_002466.csv")
    p.add_argument("--days",type=int,default=60)
    a=p.parse_args()
    if len(a.code)!=6 or not a.code.isdigit() or a.days<1: p.error("Invalid code or days")
    replay(a.code,a.data,a.output,a.days)
