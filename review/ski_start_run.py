"""Reuse the measured live-v2 recorder runner for a pre-registered ski-start flow."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from racevision.live_config import load
import racevision.live as live_module
import live_v2_run
from ski_start_flow import SkiStartFlow,MaskedV7


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    args=parser.parse_args()
    config=load(args.config)
    output=Path(config.storage.dir)
    class RecordedStartFlow(SkiStartFlow):
        def __init__(self,*a,**kw):super().__init__(*a,output=output,**kw)
    live_module.BibFlow=RecordedStartFlow
    live_v2_run.V7=MaskedV7
    sys.argv=['live_v2_run','--config',args.config,'--variant','v7-v3']
    return live_v2_run.main()


if __name__=='__main__':raise SystemExit(main())
