import argparse,json
from lesson_io import read,pair_paths
from release_policy import evaluate_gate
from release_pipeline import release

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--pair',required=True);parser.add_argument('--rules',required=True)
    parser.add_argument('--root',default='classroom_state')
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--approve',action='store_true')
    parser.add_argument('--purpose',choices=['rehearsal','measured'],default='rehearsal')
    args=parser.parse_args()
    if args.check_only:
        a,b=pair_paths(args.pair);result=evaluate_gate(read(a),read(b),read(args.rules))
    else:result=release(args.pair,args.rules,args.root,args.approve,args.purpose)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['ok'] else 1)
