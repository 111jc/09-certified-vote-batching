"""Rebuild the pilot paper and the independent confirmation supplement."""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from study.report import report
from study.backlog import analyze as analyze_backlog

def build(destination, pilot_only=False):
    tables=destination/"results"
    extra=None
    if not pilot_only and (ROOT/"logs/expanded/live/test").is_dir():
        extra=report(ROOT/"logs/expanded",tables/"expanded",destination/"paper/CONFIRMATION.md",
                     ROOT/"config/expanded.json",ROOT/"data/expanded")
    backlog_note=analyze_backlog(ROOT/"logs/backlog8",tables) if (ROOT/"logs/backlog8").is_dir() else None
    report(ROOT/"logs/pilot-stable",tables,destination/"PAPER.md",
           ROOT/"config/pilot-stable.json",ROOT/"data",confirmation=extra,backlog_note=backlog_note)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--destination",type=Path,default=ROOT)
    p.add_argument("--pilot-only",action="store_true")
    args=p.parse_args()
    build(args.destination,args.pilot_only)
