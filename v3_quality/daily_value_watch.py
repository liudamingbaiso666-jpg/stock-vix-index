"""Join existing daily scan with financial research universe; no new score."""
import csv
import argparse
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def index(rows):
    result = {}
    for r in rows:
        code = r["code"].strip()
        if not (len(code)==6 and code.isdigit()) or code in result:
            raise ValueError("Invalid or duplicate code: "+code)
        result[code] = r
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("scan", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args=p.parse_args()
    universe=index(read(ROOT/"quality_universe.csv"))
    scan=index(read(args.scan))
    if not scan or len(universe)!=796:
        raise ValueError("Empty scan or unexpected universe size")
    dates={r["date"] for r in scan.values()}
    if len(dates)!=1:
        raise ValueError("Expected one scan date")
    fields=["code","name","date","close","distance_pct","ret_5d_pct","ret_20d_pct","volume_ratio_20d","pressure_score","repair_stage","research_pool","quality_status","financial_year","match_status"]
    rows=[]
    for code in sorted(universe.keys() | scan.keys()):
        u=universe.get(code,{})
        s=scan.get(code,{})
        r={k:s.get(k,"") for k in fields}
        r.update(code=code,name=s.get("name") or u.get("name",""),date=next(iter(dates)),research_pool=u.get("research_pool","未分类"),quality_status=u.get("quality_status","待实质审核"),financial_year=u.get("financial_year",""),match_status="matched" if u and s else "missing_scan" if u else "missing_quality")
        rows.append(r)
    def distance(r):
        try: return float(r["distance_pct"])
        except (ValueError,TypeError): return float("inf")
    rows.sort(key=lambda r:(r["research_pool"]!="A",r["match_status"]!="matched",distance(r),r["code"]))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print("Scan date:",next(iter(dates)), "Rows:",len(rows),dict(Counter(r["match_status"] for r in rows)))
    print("Research priority only; no valuation or buy signal.")

if __name__=="__main__":
    main()
