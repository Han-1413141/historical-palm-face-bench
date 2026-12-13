"""本地盲卷与成绩归档。运行时不联网，不调用模型。"""
from __future__ import annotations

import argparse
import hmac
import os
import secrets
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path
import platform
import random
import shutil
import sys

from support import (ROOT, TRACKS, TRACK_PREFIX, VERSION, bank, by_id, file_hash,
                     frozen, json_text, now, path_for, read_json, rows,
                     parse_stream, write_json, write_lines, counts)


def inventory(directory):
    return {p.relative_to(directory).as_posix(): file_hash(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}


def exclusive(path):
    if path.exists():
        raise ValueError(f"已有同名目录，原记录保留。请用其他名称 {path.name}")
    path.mkdir(parents=True, exist_ok=False)


def asset_path(track, name):
    path = (ROOT / track / "assets" / name).resolve()
    if not path.is_relative_to((ROOT / track / "assets").resolve()) or not path.is_file():
        raise ValueError("题图缺失或越界")
    return path


def swap_partners(ids, evidence, seed):
    """同分区、同原始来源家族、同图种的不同组间调换，不能换的题从对照卷移除。"""
    strata = defaultdict(lambda: defaultdict(list))
    for key in ids:
        meta = evidence[key]
        stratum = (meta["split"], meta["family"], meta["medium"], meta.get("control_stratum", ""))
        strata[stratum][meta["unit"]].append(key)
    partners = {}
    for stratum, units in sorted(strata.items()):
        if len(units) < 2:
            continue
        rng = random.Random(str(seed) + "|" + "|".join(stratum))
        blocks = [sorted(units[u]) for u in sorted(units)]
        for group in blocks:
            rng.shuffle(group)
        rng.shuffle(blocks)
        blocks.sort(key=len, reverse=True)
        remaining = sum(len(block) for block in blocks[1:])
        blocks[0] = blocks[0][:remaining]
        shift = len(blocks[0])
        order = [key for block in blocks for key in block]
        for key, other in zip(order, order[shift:] + order[:shift]):
            if evidence[key]["unit"] == evidence[other]["unit"]:
                raise ValueError("同人或近亲不得调换")
            partners[key] = other
    return partners


def store_input(source, target):
    """盲面可另行分发。仅在主持人归档区内复用已校验的相同题图。"""
    src, dst = Path(source), Path(target)
    if src.parent.name != "images" or src.stat().st_size < 65536:
        return shutil.copyfile(src, dst)
    checksum = file_hash(src)
    store = dst.parents[3] / ".images" / checksum[:2] / checksum
    store.parent.mkdir(exist_ok=True, parents=True)
    if not store.exists():
        staging = store.with_name(checksum + "." + secrets.token_hex(6) + ".partial")
        shutil.copyfile(src, staging)
        if file_hash(staging) != checksum:
            raise ValueError("图片归档写入不完整")
        staging.replace(store)
    if file_hash(store) != checksum:
        raise ValueError("归档区有被改动的题图，停止复用")
    try:
        os.link(store, dst)
    except OSError:
        shutil.copyfile(src, dst)
    return str(dst)


def issue(args):
    prompts, answers, evidence = bank(args.track)
    ids = sorted(key for key, row in evidence.items()
                 if (args.split == "all" or row["split"] == args.split)
                 and (not args.task or row["task"] in args.task))
    if not ids:
        raise ValueError("指定条件下没有题目")
    order_seed = args.seed if args.seed is not None else secrets.randbits(128)
    names = args.id_seed if args.id_seed is not None else order_seed
    choices = args.choices_seed if args.choices_seed is not None else order_seed
    partners = swap_partners(ids, evidence, names) if args.track == "cases" else {}
    # 先打乱全卷再取配对子集，调图后各题相对顺序不变。
    random.Random(order_seed).shuffle(ids)
    if args.control == "swapped":
        if not partners:
            raise ValueError("仅同来源、同材料分层的不同组之间可互换")
        ids = [key for key in ids if key in partners]
    directory = path_for("papers", args.paper)
    exclusive(directory)
    blind = directory / "blind"
    blind.mkdir()
    public, private = [], {}
    for key in ids:
        row = prompts[key]
        # 顺序、别名、候选项排列使用各自的随机流。对照卷可只改变其中的一项。
        raw_id = hmac.digest(str(names).encode(), f"{VERSION}|{args.track}|{key}".encode(), "sha256")
        alias = TRACK_PREFIX[args.track] + "-" + raw_id[:12].hex()
        if alias in private:
            raise ValueError("试卷别名碰撞")
        fmt = dict(row["format"])
        if fmt["type"] == "enum":
            values = list(fmt["values"])
            random.Random(f"{choices}|{key}").shuffle(values)
            n = args.rotate % len(values)
            fmt["values"] = values[n:] + values[:n]
        case = {"id":alias, "question":row["question"], "format":fmt}
        source_key = partners[key] if args.control == "swapped" else key
        material = prompts[source_key]
        case["observations"] = [] if args.control == "blank" else material["observations"]
        if args.control != "blank" and material.get("images"):
            case["images"] = []
            for index, filename in enumerate(material["images"]):
                src = asset_path(args.track, filename)
                if evidence[source_key]["image_hashes"][filename] != file_hash(src):
                    raise ValueError("题图和编目摘要不符")
                dest = blind / "images" / f"{alias}_{index}{src.suffix}"
                dest.parent.mkdir(exist_ok=True)
                shutil.copyfile(src, dest)
                case["images"].append(dest.relative_to(blind).as_posix())
        public.append(case)
        meta = dict(evidence[key])
        if args.track == "cases":
            meta["swap_status"] = "可调换" if key in partners else "无同层搭档"
            meta["material_id"] = None if args.control == "blank" else source_key
        private[alias] = {"item":key, "key":answers[key], "meta":meta}
    write_lines(blind / "questions.jsonl", public)
    shutil.copyfile(ROOT / args.track / "instructions.md", blind / "instructions.md")
    manifest = {"version":VERSION, "track":args.track, "seed":order_seed, "split":args.split,
                "id_seed":names, "choices_seed":choices, "rotate":args.rotate,
                "sources_sha256":file_hash(ROOT/"archive"/"manifest.jsonl"),
                "control":args.control, "tasks":args.task or [], "blind_files":inventory(blind),
                "index":private}
    write_json(directory / "private" / "key.json", manifest)
    write_json(directory / "private" / "receipt.json",
               {"created":now(), "sha256":frozen(manifest), "argv":sys.argv})
    print(f"{args.track} 盲卷 {len(public)} 题，{len({evidence[k]['unit'] for k in ids})} 组。仅交付 {blind}")


def read_paper(name):
    directory = path_for("papers", name)
    key = read_json(directory / "private" / "key.json")
    receipt = read_json(directory / "private" / "receipt.json")
    if receipt["sha256"] != frozen(key) or key["version"] != VERSION:
        raise ValueError("版本或封存的答案摘要不符")
    if inventory(directory / "blind") != key["blind_files"]:
        raise ValueError("盲卷文件自出卷后发生变化")
    prompts = by_id(rows(directory / "blind" / "questions.jsonl"))
    if set(prompts) != set(key["index"]):
        raise ValueError("题面与密钥不一致")
    for entry in key["index"].values():
        if entry["key"]["id"] != entry["item"] or entry["meta"]["id"] != entry["item"]:
            raise ValueError("题号错配")
    return directory, key, prompts


def run_baseline(args):
    # 基线只接收公开请求。这里没有读取私有目录的逻辑。
    directory = path_for("papers", args.paper)
    prompts = rows(directory / "blind" / "questions.jsonl")
    track = next(t for t in TRACKS if all(q["id"].startswith(TRACK_PREFIX[t] + "-") for q in prompts))
    procedure = import_module(f"{track}.baseline")
    method = args.method or ("linear" if track=="restoration" else "uniform")
    run = path_for("outputs", args.out)
    start = now()
    replies, tools = [], []
    for q in prompts:
        answer = procedure.predict(q, method, args.seed)
        record = {"id":q["id"], "answer":answer}
        replies.append(record)
        tools.append({"id":q["id"], "time":now(), "request":q, "response":record,
                      "tool_calls":[], "error":None, "raw_input_sha256":frozen(q)})
    exclusive(run)
    write_lines(run / "responses.jsonl", replies)
    write_lines(run / "trace.jsonl", tools)
    write_json(run / "config.json", {"kind":"offline_program", "method":method,
               "blind_files":inventory(directory / "blind"),
               "version":VERSION, "seed":args.seed, "track":track, "start":start, "end":now(),
               "python":platform.python_version(), "argv":sys.argv,
               "input_sha256":file_hash(directory / "blind" / "questions.jsonl"),
               "program_sha256":file_hash(Path(procedure.__file__))})
    write_json(run/"record.json", {"files":inventory(run),"created":now()})
    print(f"程序输出与轨迹已保留在 {run}")


def local_file(path):
    path=Path(path)
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT) or not path.is_file():
        raise ValueError("提交与轨迹限本项目内的普通文件")
    return path


def copy_optional(src, dest):
    if src is not None:
        shutil.copyfile(local_file(src), dest)


def verified_run(name):
    directory = path_for("runs", name)
    manifest = read_json(directory / "manifest.json")
    observed = inventory(directory)
    observed.pop("manifest.json", None)
    if observed != manifest["files"]:
        raise ValueError("首试档案校验失败")
    return directory, manifest


def previous_attempt(name, key, scope):
    directory, receipt = verified_run(name)
    if receipt["paper_sha256"] != frozen(key) or receipt["attempt"] != "first":
        raise ValueError("补测必须关联相同题面的首试")
    first=by_id(rows(directory / "per_item.jsonl"))
    if scope=="unresolved":
        first={i:r for i,r in first.items() if r["status"] in ("missing","error","invalid")}
    if not first:
        raise ValueError("首试中没有符合所选补测范围的记录")
    return {"run":name,"scope":scope,"receipt":frozen(receipt)},first


def retry_delta(first, results):
    events=Counter()
    for r in results:
        prior=first[r["id"]]
        before="correct" if prior["correct"] else prior["status"]
        after="correct" if r["correct"] else r["status"]
        events[f"{before}->{after}"]+=1
    paired = {"before":counts(list(first.values())), "after":counts(results),
              "status_transitions":dict(events), "note":"按补测范围成对比较，不替换首试，也不取较优答案。"}
    if results and "event_f1" in results[0]:
        from cases.score import events as event_summary
        if set(first) != {r["id"] for r in results} or len(first) != len(results):
            raise ValueError("补测范围和首试记录不符")
        changes = []
        fields = ("event_f1", "exact_age_f1", "wide_age_f1", "event_only_f1")
        for r in results:
            prior = first[r["id"]]
            changes.append({
                "id":r["id"], "item":r["item"], "previous":prior["event_f1"],
                "current":r["event_f1"], "hit_change":r["hits"] - prior["hits"],
                "delta":{metric:r[metric] - prior[metric] for metric in fields}
            })
        before = event_summary(list(first.values()))
        after = event_summary(results)
        paired["life_events"] = {
            "before":before, "after":after, "cases":changes,
            "delta":{metric:after[metric]-before[metric] for metric in fields},
            "improved":sum(c["delta"]["event_f1"]>0 for c in changes),
            "declined":sum(c["delta"]["event_f1"]<0 for c in changes)
        }
    return paired


def issue_retry(args):
    directory,key,prompts=read_paper(args.paper)
    _,first=previous_attempt(args.retry_of,key,"unresolved")
    targets=[q for name,q in prompts.items() if name in first]
    target=path_for("retries",args.subset)
    exclusive(target)
    write_lines(target/"questions.jsonl",targets)
    shutil.copyfile(directory/"blind"/"instructions.md",target/"instructions.md")
    for q in targets:
        for f in q.get("images",[]):
            if f not in key["blind_files"] or not (target/f).resolve().is_relative_to(target):
                raise ValueError("补测附件路径异常")
            (target/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(directory/"blind"/f,target/f)
    print(f"已导出 {len(targets)} 个缺答、格式无效或运行失败的请求。{target}")


def preserve_code(run,track):
    source=run/"implementation"
    (source/track).mkdir(parents=True)
    for rel in ["VERSION","support.py","bench.py",f"{track}/score.py",f"{track}/baseline.py"]:
        shutil.copyfile(ROOT/rel,source/rel)
    if track=="restoration":
        shutil.copyfile(ROOT/track/"codec.py",source/track/"codec.py")


def main_metric(track, report):
    section, field = {
        "cases": ("event_scores", "event_f1"),
        "restoration": ("pixels", "unit_f1_macro"),
        "knowledge": ("overall", "accuracy_all"),
        "observer": ("overall", "accuracy_all"),
    }[track]
    scores = report.get(section)
    value = scores.get(field) if isinstance(scores, dict) else None
    if type(value) not in (int, float) or not 0 <= value <= 1:
        value = None
    return {"name": f"{section}.{field}", "value": value}


def score(args):
    directory, key, prompts = read_paper(args.paper)
    run = path_for("runs", args.run)
    if args.out:
        source = path_for("outputs", args.out)
        files = inventory(source)
        files.pop("record.json",None)
        if files!=read_json(source/"record.json")["files"]:
            raise ValueError("基线程序输出已改变")
        config = read_json(source / "config.json")
        if config["input_sha256"] != key["blind_files"]["questions.jsonl"]:
            raise ValueError("基线使用的输入与当前盲卷不一致")
        if (config.get("blind_files")!=key["blind_files"] or config["track"]!=key["track"]
                or config["program_sha256"]!=file_hash(ROOT/key["track"]/"baseline.py")):
            raise ValueError("基线程序或输入附件和当前版本不符")
        rawfile = source / "responses.jsonl"
        trace, configfile = source / "trace.jsonl", source / "config.json"
        if args.trace or args.config or args.stderr:
            raise ValueError("基线使用自身封存的运行记录")
    else:
        rawfile = local_file(args.responses)
        trace, configfile = args.trace, args.config
    for name in (trace,configfile,args.stderr,args.exchange):
        if name is not None:
            local_file(name)
    parent,first = None,None
    if args.retry_of:
        parent,first=previous_attempt(args.retry_of,key,args.retry_scope)
        prompts={i:q for i,q in prompts.items() if i in first}
    elif args.retry_scope!="all":
        raise ValueError("首试不能限定补测范围")
    # 保留原字节，包括非法 UTF-8、重复行、工具错误及拒答。
    if not rawfile.is_file():
        raise ValueError("缺少原始作答文件")
    exclusive(run)
    preserve_code(run,key["track"])
    shutil.copytree(directory / "blind", run / "inputs", copy_function=store_input)
    if inventory(run/"inputs") != key["blind_files"]:
        raise ValueError("封存的试卷副本不完整")
    shutil.copyfile(directory / "private" / "receipt.json", run / "paper_receipt.json")
    shutil.copyfile(directory / "private" / "key.json", run / "frozen_private_key.json")
    if first:
        write_lines(run/"target_questions.jsonl",list(prompts.values()))
    rawdir = run / "raw"
    rawdir.mkdir()
    shutil.copyfile(rawfile, rawdir / "responses.jsonl")
    copy_optional(trace, rawdir / "trace.jsonl")
    copy_optional(configfile, rawdir / "config.json")
    copy_optional(args.stderr, rawdir / "stderr.bin")
    copy_optional(args.exchange, rawdir / "exchange.bin")
    with (rawdir/"responses.jsonl").open("rb") as stream:
        parsed, issues = parse_stream(stream, prompts)
    results = []
    for alias, outcome in parsed.items():
        record = key["index"][alias]
        meta = record["meta"]
        result = {"id":alias, "item":record["item"], **outcome,
                  "gold":record["key"]["answer"],"variants":record["key"].get("variants",[])}
        for field in ("unit","family","task","split","origin","tags","level","skill","medium",
                      "time_grade","temporal_basis","outcome_type","signal","edition_status",
                      "milestones","swap_status","material_id","identity_risk","control_stratum",
                      "name_resolution","printed_witness","edition_group","edition_year","target_year",
                      "publication_month","contest_year","contest_size","dispute","earlier_dated_imprint"):
            if field in meta:
                result[field] = meta[field]
        results.append(result)
    grader = import_module(f"{key['track']}.score")
    report = grader.evaluate(results)
    if first:
        report["paired_retry"]=retry_delta(first,results)
    report.update({"version":VERSION,"track":key["track"],"control":key["control"],
                   "attempt":"retry" if parent else "first","parent":parent,"paper":args.paper,
                   "valid_protocol":not issues, "issues":issues,
                   "trace_supplied":trace is not None, "grade_sha256":file_hash(Path(grader.__file__))})
    write_json(run / "report.json", report)
    write_lines(run / "per_item.jsonl", results)
    write_json(run / "manifest.json", {"attempt":report["attempt"],"parent":parent,
              "paper_sha256":frozen(key),"created":now(),"version":VERSION,
              "files":inventory(run),"argv":sys.argv,"python":platform.python_version()})
    overall = report.get("overall")
    print(json_text({**(overall if isinstance(overall, dict) else {}),
                     "track":key["track"], "report":str(run/"report.json"), "valid_protocol":not issues,
                     "main_metric":main_metric(key["track"], report)},True))
    return 2 if issues else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command",required=True)
    create = sub.add_parser("issue")
    create.add_argument("track",choices=TRACKS)
    create.add_argument("paper")
    create.add_argument("--seed",type=int,help="固定题序并作为两个子种子的默认值。省略时随机生成。")
    create.add_argument("--id-seed",type=int)
    create.add_argument("--choices-seed",type=int)
    create.add_argument("--rotate",type=int,default=0,help="将枚举答案候选按环形向前移动。")
    create.add_argument("--split",choices=("all","dev","holdout"),default="all")
    create.add_argument("--task",action="append")
    create.add_argument("--control",choices=("observed","blank","swapped"),default="observed")
    create.set_defaults(f=issue)
    offline = sub.add_parser("baseline")
    offline.add_argument("paper")
    offline.add_argument("out")
    offline.add_argument("--method")
    offline.add_argument("--seed",type=int,default=20261212)
    offline.set_defaults(f=run_baseline)
    evaluate = sub.add_parser("score")
    evaluate.add_argument("paper")
    evaluate.add_argument("run")
    select = evaluate.add_mutually_exclusive_group(required=True)
    select.add_argument("--out")
    select.add_argument("--responses")
    evaluate.add_argument("--trace")
    evaluate.add_argument("--config")
    evaluate.add_argument("--exchange")
    evaluate.add_argument("--stderr")
    evaluate.add_argument("--retry-of")
    evaluate.add_argument("--retry-scope",choices=("all","unresolved"),default="all")
    evaluate.set_defaults(f=score)
    retry=sub.add_parser("retry-input")
    retry.add_argument("paper")
    retry.add_argument("retry_of")
    retry.add_argument("subset")
    retry.set_defaults(f=issue_retry)
    validate = sub.add_parser("verify")
    validate.add_argument("--archives",action="store_true")
    validate.set_defaults(f=lambda args:import_module("checks").verify(args.archives))
    args = p.parse_args()
    return args.f(args) or 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, StopIteration) as exc:
        sys.exit(f"未执行完成。{exc}")

