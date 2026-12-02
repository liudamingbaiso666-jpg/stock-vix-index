"""Independent OHLCV pilot. No P/R calculation or modification."""
import argparse
import time
from pathlib import Path
import pandas as pd
import akshare as ak

CODES="002466 002460 601899 603993 601088 601225 600900 601991 600036 601398 601318 600519 000858 600276 300760 600031 000425 300750 002594 000725".split()
FIELDS=["date","open","high","low","close","volume"]
def fetch(code,start,end):
    errors=[]
    for provider in ("sina","eastmoney"):
        for attempt in range(2):
            try:
                if provider=="sina":
                    prefix="sh" if code.startswith("6") else "sz"
                    d=ak.stock_zh_a_daily(symbol=prefix+code,start_date=start,end_date=(pd.Timestamp(end)+pd.Timedelta(days=1)).strftime("%Y%m%d"),adjust="qfq")
                else:
                    d=ak.stock_zh_a_hist(symbol=code,period="daily",start_date=start,end_date=end,adjust="qfq").rename(columns={"日期":"date","开盘":"open","最高":"high","最低":"low","收盘":"close","成交量":"volume","换手率":"turnover_pct"})
                d=d.copy()
                d["date"]=pd.to_datetime(d.date,errors="raise").dt.normalize()
                d=d[d.date.between(pd.Timestamp(start),pd.Timestamp(end))]
                if d.date.duplicated().any(): raise ValueError("duplicate dates")
                for c in FIELDS[1:]: d[c]=pd.to_numeric(d[c],errors="raise")
                if d[FIELDS].isna().any().any(): raise ValueError("missing OHLCV")
                if len(d)<312 or d.date.max()!=pd.Timestamp(end): raise ValueError("insufficient or stale history")
                if (d[FIELDS[1:5]]<=0).any().any() or (d.volume<0).any(): raise ValueError("invalid prices or volume")
                if (d.high<d[["open","close","low"]].max(axis=1)).any() or (d.low>d[["open","close","high"]].min(axis=1)).any(): raise ValueError("inconsistent OHLC")
                if "turnover_pct" not in d: d["turnover_pct"]=float("nan")
                return d.sort_values("date")[FIELDS+["turnover_pct"]],provider
            except Exception as e:
                errors.append(provider+":"+str(e)[:150])
                time.sleep(2)
    raise RuntimeError("; ".join(errors))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",default="20241201")
    p.add_argument("--end",default="20261201")
    p.add_argument("--output",default="v4_pr_history/data/pilot")
    a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    cal=pd.to_datetime(ak.tool_trade_date_hist_sina()["trade_date"]).dt.normalize()
    sessions=pd.DatetimeIndex(cal[(cal>=pd.Timestamp(a.start))&(cal<=pd.Timestamp(a.end))].unique()).sort_values()
    if len(sessions)<312 or sessions[-1]!=pd.Timestamp(a.end): raise ValueError("calendar incomplete or end not trading day")
    pd.DataFrame({"date":sessions}).to_csv(out/"calendar.csv",index=False)
    rows=[]
    for code in CODES:
        try:
            d,provider=fetch(code,a.start,a.end)
            dates=pd.DatetimeIndex(d.date)
            if len(dates.difference(sessions)): raise ValueError("bars outside calendar")
            missing=sessions.difference(dates)
            eligible=sum((dates<=day).sum()>=253 and day in dates for day in sessions[-60:])
            d.to_csv(out/f"{code}.csv",index=False)
            row=dict(code=code,provider=provider,bars=len(d),first=str(d.date.min().date()),last=str(d.date.max().date()),missing_sessions=len(missing),eligible_days=eligible,status="ok" if eligible==60 else "partial",error="")
        except Exception as e:
            row=dict(code=code,status="failed",error=str(e)[:500])
        rows.append(row)
        print(row,flush=True)
        pd.DataFrame(rows).to_csv(out/"audit.csv",index=False)
        time.sleep(1)
    if any(r["status"]!="ok" for r in rows): raise SystemExit("Pilot incomplete; inspect audit.csv")
if __name__=="__main__": main()
