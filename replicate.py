"""顺序复现实测和知识程序基线，每次发卷与归档都使用全新名称。"""
from __future__ import annotations
import argparse, contextlib, io, sys
from pathlib import Path
import bench, checks
from support import ROOT,VERSION,TRACKS,read_json,write_json,now,path_for

def command(*words):
    previous = sys.argv
    sys.argv = ["bench.py", *words]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = bench.main()
        if code:
            raise ValueError("命令返回非零状态 " + " ".join(words))
    finally:
        sys.argv = previous


def run(tag,track,seed,controls):
    short = track[0]
    base = tag+"_"+short
    experiments = [("main",seed,"observed",0), ("blank",seed,"blank",0),("order",seed+13,"observed",0)]
    if track == "knowledge":
        experiments.append(("rotate",seed,"observed",1))
    if track == "cases" and controls:
        from support import bank
        meta = bank(track)[2]
        if bench.swap_partners(list(meta),meta,seed):
            experiments.append(("swapped",seed,"swapped",0))
    if not controls:
        experiments = experiments[:1]
    report = {"track":track,"version":VERSION,"created":now(),"experiments":[]}
    for suffix,order,control,shift in experiments:
        paper = base+"_"+suffix
        command("issue",track,paper,"--seed",str(order),"--control",control,
                "--id-seed",str(seed),"--choices-seed",str(seed),"--rotate",str(shift))
        methods = ("uniform","fixed")
        if track=="knowledge":
            methods = ("uniform","first","literal")
        if track=="cases":
            methods = ("uniform","fixed","abstain")
        if track=="restoration":
            methods=("empty","copy","linear","directional")
        for method in methods:
            name = paper+"_"+method
            command("baseline",paper,name,"--method",method,"--seed",str(seed))
            command("score",paper,name,"--out",name)
            rep = read_json(path_for("runs",name)/"report.json")
            stats = rep["overall"]
            print(name,stats["correct"],"/",stats["n"],"作答",stats["answered"],"组宏",rep.get("event_scores",rep.get("pixels",{})).get("unit_f1_macro",stats["unit_macro"]),flush=True)
            report["experiments"].append({
                "procedure":method,"input":control,"form":suffix,"order_seed":order,"baseline_seed":seed,
                "choices_seed":seed,"rotation":shift,"id_seed":seed,
                "paper":paper,"run":name,"metrics":stats, "split":rep["groups"]["split"],"task":rep["groups"]["task"],
                "details":"runs/"+name+"/report.json", "pixels":rep.get("pixels"),
                "event_scores":rep.get("event_scores"),
                "by_origin":rep.get("event_groups",{}).get("origin"),
                "pixels_by_source":rep.get("pixel_groups",{}).get("family")})
    if controls:
        report["paired"]=paired_controls(report["experiments"],track)
    write_json(ROOT/"reports"/VERSION/(base+".json"),report)


def paired_controls(experiments,track):
    from support import rows,by_id,ratio
    pairs=[]
    originals={}
    metric={"cases":"event_f1","restoration":"ink_f1"}.get(track,"correct")
    for item in experiments:
        group=by_id(rows(path_for("runs",item["run"])/"per_item.jsonl"))
        method=item["procedure"]
        if item["form"]=="main":
            originals[method]=group
            continue
        main=originals[method]
        if item["form"] == "swapped":
            main={k:v for k,v in main.items() if v["swap_status"]=="可调换"}
            if {r["material_id"] for r in group.values()} != {r["item"] for r in main.values()}:
                raise ValueError("调图对照卷未重排同一批图像")
        if set(main)!=set(group) or any(main[k]["item"]!=group[k]["item"] for k in main):
            raise ValueError("对照卷不是同一批样本")
        delta=sum(main[k][metric]-group[k][metric] for k in main)
        pairs.append({"method":method,"control":item["form"],"n":len(main),"metric":metric,
                      "changed":sum(main[k]["answer"]!=group[k]["answer"] for k in main),
                      "main_minus_control_micro":ratio(delta,len(main))})
    return pairs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tag")
    cli.add_argument("--seed",type=int,default=20261212)
    cli.add_argument("--controls",action="store_true")
    cli.add_argument("--archives",action="store_true")
    cli.add_argument("--track",choices=(*TRACKS,"all"),default="all")
    args = cli.parse_args()
    from work.guard import enough
    enough(64*1024**2)
    checks.verify(args.archives)
    for track in TRACKS:
        if args.track in (track,"all"):
            run(args.tag,track,args.seed,args.controls)

if __name__=="__main__":
    main()

