"""静态验证和原始存档检查。题数只从入卷题库取得，不扫描候选或夹具。"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path
import re, gzip, hashlib, json
from support import (ROOT,TRACKS,TRACK_PREFIX,VERSION,file_hash,bank,by_id,rows,json_text,
                     validate_row_types,write_json,frozen,now)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def child(path):
    dest = (ROOT / path).resolve()
    check(dest.is_relative_to(ROOT) and dest.is_file(), "文件缺失或越界 " + path)
    return dest


def inspect_sources(registry,archives):
    detached = json.loads((ROOT / "archive/distribution.json").read_text(encoding="utf8"))
    skipped = Counter()
    for sid, source in registry.items():
        for k in ("stable","url","credit","license","rights_url","retrieved","sha256","size"):
            check(source.get(k), "来源字段缺失 " + sid + " " + k)
        check(datetime.fromisoformat(source["retrieved"]).tzinfo is not None, "查阅日应带时区")
        check(re.fullmatch(r"[a-f0-9]{64}",source["sha256"]), "源哈希格式错误")
        if not source.get("archive"):
            if archives:
                # 查阅许可与本机缓存分别处理。只核对实际尚存的工作副本。
                key = sid.removeprefix("src/")
                candidate = ROOT/"work"/"cache"/key
                if Path(key).name==key and candidate.is_file():
                    check(not candidate.is_symlink() and candidate.stat().st_size==source["size"]
                          and file_hash(candidate)==source["sha256"],"研究缓存与登记不符 "+sid)
                    if source.get("provider_sha1"):
                        with candidate.open("rb") as fp:
                            check(hashlib.file_digest(fp,"sha1").hexdigest()==source["provider_sha1"],
                                  "研究缓存 SHA-1 与目录不符 "+sid)
            continue
        remote = detached.get(source["archive"])
        if remote and not (ROOT / source["archive"]).exists():
            check(remote["source"] == sid and remote["mode"] in {"release","external"},
                  "分发记录与原件不匹配 "+sid)
            if source.get("normalized"):
                check(file_hash(child(source["normalized"])) == source["normalized_sha256"],
                      "规范文本变更 "+sid)
            if remote["mode"] == "release":
                check(remote["sha256"] == source["archive_sha256"] and remote["size"] == source["size"],
                      "原刊附件信息变化 "+sid)
                if archives:
                    raise ValueError("请先运行 python -B fetch_archives.py 取回大文件 "+sid)
            skipped[remote["mode"]] += 1
            continue
        file = child(source["archive"])
        check(file.stat().st_size>0 and type(source["size"]) is int and source["size"]>0,
              "空档案或长度非法 "+sid)
        if file.suffix!=".gz":
            check(file.stat().st_size==source["size"],"原始长度变化 "+sid)
        if archives:
            check(file_hash(file)==source["archive_sha256"], "存档发生变动 " + sid)
            if source.get("provider_sha1"):
                with file.open("rb") as original:
                    check(hashlib.file_digest(original,"sha1").hexdigest()==source["provider_sha1"],
                          "提供方的 SHA-1 不符 "+sid)
            if file.suffix==".gz":
                with gzip.open(file,"rb") as f:
                    check(hashlib.file_digest(f,"sha256").hexdigest()==source["sha256"],
                          "解压后原网页不符 " + sid)
            else:
                check(source["sha256"]==source["archive_sha256"], "原件摘要不符 " + sid)
        if source.get("normalized"):
            check(file_hash(child(source["normalized"]))==source["normalized_sha256"],
                  "标准文本变化 " + sid)


    return dict(skipped)


def verify(archives=False):
    registry = by_id(rows(ROOT / "archive" / "manifest.jsonl"), "source_id")
    detached = inspect_sources(registry,archives)
    @lru_cache(maxsize=24)
    def text(sid):
        return child(registry[sid]["normalized"]).read_text(encoding="utf8")
    inputs,participants,signatures = {},set(),set()
    portraits = set()
    case_images = by_id(rows(ROOT/"research/case-image-log.jsonl"), "file")
    windows=by_id(rows(ROOT/"curation"/"windows.jsonl"),"plate")
    figures=by_id(rows(ROOT/"curation"/"figures.jsonl"),"asset")
    figures_seen=set()
    plate_seen=set()
    data = {"version":VERSION,"checked_at":now(),"originals_checked":archives,
            "sources":len(registry),"tracks":{}}
    for track in TRACKS:
        items,answers,metadata = bank(track)
        splits,task_tags = {},Counter()
        for key, q in items.items():
            answer,meta = answers[key],metadata[key]
            check(re.fullmatch(TRACK_PREFIX[track]+r"[0-9]{4,}",key),key+" 题号无效")
            check(set(q)<= {"id","observations","question","format","images"} and
                  q["observations"] and q["question"], key+" 非盲字段或空题面")
            prompt = {k:v for k,v in q.items() if k!="id"}
            serialized = json_text(prompt)
            check(not any(w in serialized for w in ("http://","https://","source_id","oldid=",
                  "sha256","truth","outcome","archive/","答案为","结局为")),key+" 检出题面泄漏")
            check(frozen(prompt) not in signatures,key+" 重复题面")
            signatures.add(frozen(prompt))
            for image in q.get("images",[]):
                p = child(f"{track}/assets/{image}")
                check(p.is_relative_to(ROOT/track/"assets"),key+" 题图路径越界")
                check(meta.get("image_hashes",{}).get(image)==file_hash(p), key+" 题图已变化")
            all_answers = [answer["answer"], *answer.get("variants",[])]
            check(len({frozen(a) for a in all_answers})==len(all_answers),key+" 答案重复")
            for gold in all_answers:
                check(validate_row_types({"answer":gold},q["format"]),key+" 标准答案不符合格式")
            if q["format"]["type"]=="enum":
                vals = q["format"]["values"]
                check(len(vals)==len(set(vals)) and len(vals)>1,key+" 选项重复或不足")
            for field in ("family","unit","task","refs","reason","level","tags","origin"):
                check(meta.get(field),key+" 证据缺失 "+field)
            check(meta["split"] in ("dev","holdout"),key+" 分组错误")
            for field in ("unit","family"):
                group = (field,meta[field])
                check(splits.setdefault(group,meta["split"])==meta["split"],key+" 组跨分区")
            task_tags.update(set(meta["tags"]))
            roles = set()
            for ref in meta["refs"]:
                sid,role = ref["source_id"],ref["role"]
                check(sid in registry and ref.get("locator"),key+" 来源未注册 "+sid)
                roles.add(role)
                if role in ("input","basis"):
                    expected = (track,meta["split"])
                    check(inputs.setdefault(sid,expected)==expected,key+" 输入底本跨卷 "+sid)
                if "anchor" in ref:
                    check(text(sid)[ref["start"]:ref["end"]]==ref["anchor"],key+" 锚点变化")
                if "pdf_page" in ref:
                    check(ref["pdf_page"]>0 and "archive" in registry[sid],key+" 刊页未归档")
            if track=="cases":
                from curation.real_cases import bounds,interval
                from cases.score import accepted
                person = meta["entity"]
                check(person not in participants and person not in serialized,key+" 同人或题面泄漏")
                participants.add(person)
                check({"input","outcome","date"}<=roles and meta["cutoff"] and meta["truth"],key+" 缺失证明")
                check(len(q.get("images",[]))==1 and len(meta["image_hashes"])==1,key+" 一案给一份完整材料")
                image = q["images"][0]
                encoding = case_images[image]
                sig = encoding["sha256"]
                check(sig not in portraits and meta["image_hashes"][image]==sig,key+" 重复或图像来源不明")
                portraits.add(sig)
                ref = [r for r in meta["refs"] if r["role"]=="input"]
                check(len(ref)==1 and ref[0].get("extraction")==encoding
                      and ref[0]["source_id"]=="src/"+encoding["source"],key+" 提取记录与图像出处不合")
                from cases.picture import check_material
                base = registry[ref[0]["source_id"]]
                check("archive" in base and base["size"] > 0 and
                      base["sha256"] == base["archive_sha256"] == ref[0]["original_sha256"]
                      and encoding.get("original_sha256", base["sha256"]) == base["sha256"],
                      key + " 原图未归档或提取底本有变化")
                check_material(child(f"cases/assets/{image}"), encoding)
                check(meta["control_stratum"], key + " 缺配对分层")
                if meta["task"]=="published_reading":
                    check({"protocol","reveal"}<=roles,key+" 原问或揭晓未核实")
                else:
                    check(not {"protocol","reveal"}&roles,key+" 禁止将档案另编充作征答")
                check(len(answer["answer"])==len(meta["milestones"]) and
                      3<=len(meta["milestones"])<=4,key+" 事件不足或过多")
                seen = set()
                cutoff = bounds(meta["event_cutoff"])[0]
                check(cutoff <= bounds(meta["cutoff_date"])[0], key + " 事件截止不得迟于照片时点")
                times = []
                for node,canonical in zip(meta["milestones"],answer["answer"]):
                    times.append(bounds(node["occurred"]))
                    low,high = interval(meta["birth"],node["occurred"])
                    check(times[-1][1] < cutoff and 0<=low<=node["low"]<=node["high"]<=high<=120
                          and canonical["age"]==node["high"] and canonical["event"]==node["event"]
                          and node["age_evidence"],key+" 时间截点、周岁或规范答案不符")
                    assert_ref = any(r["role"]=="outcome" and r["source_id"]==node["source_id"]
                                     and r["locator"]==node["evidence"] for r in meta["refs"])
                    check(assert_ref and node["evidence"],key+" 缺事件依据")
                    occurrences = [times[-1]]
                    for extra in node.get("repeats", []):
                        extra_range = bounds(extra["occurred"])
                        minimum, maximum = interval(meta["birth"], extra["occurred"])
                        check(extra_range[1] < cutoff and
                              all(extra_range[1] < a or b < extra_range[0] for a,b in occurrences)
                              and 0 <= minimum <= extra["low"] <= extra["high"] <= maximum <= 120
                              and extra["age_evidence"] and extra["evidence"], key + " 重复事件时序或年龄不符")
                        check(any(r["role"] == "outcome" and r["source_id"] == extra["source_id"]
                                  and r["locator"] == extra["evidence"] for r in meta["refs"]),
                              key + " 重复事件缺证据")
                        occurrences.append(extra_range)
                    names = accepted(node)
                    check(len(names)==len(node["aliases"])+1 and not seen.intersection(names)
                          and all(x and len(x)<=32 and x not in serialized for x in names),
                          key+" 别名冲突或泄漏 "+node["event"])
                    seen.update(names)
                check(times==sorted(times),key+" 事件排序有误")
            if track=="restoration":
                from restoration.codec import points,FIRST,GAP
                from curation.restore import blind_image
                window=windows[meta["entity"]]
                check(window["binary_sha256"] not in plate_seen,key+" 实测栅格重复")
                plate_seen.add(window["binary_sha256"])
                check("input" in roles and meta["outcome_type"]=="实测像素",key+" 图源错误")
                check(len(points(answer["answer"]))==window["ink"]>0,key+" 墨色计数不符")
                check(window["columns"][FIRST:FIRST+GAP]==answer["answer"],key+" 像素真值不符")
                altered=window["columns"][:]
                altered[FIRST:FIRST+GAP]=["1-56"]*GAP
                check(blind_image(altered)==child(f"{track}/assets/{q['images'][0]}").read_bytes(),
                      key+" 遮挡泄漏或图像编码异常")
            if track=="observer":
                check({"input","outcome","protocol"}<=roles and meta["cutoff"],key+" 缺观察、判定或原试验")
                check(meta["truth"]==answer["answer"] and 0<meta["top_votes"]<meta["responses"],key+" 问卷票数不合")
                check(meta["outcome_type"]=="人类选择复现",key+" 观察任务不得混入事件")
            if track=="knowledge":
                check("basis" in roles and meta["skill"] and meta["bounds"],key+" 缺版本说明")
                check(meta["truth"]==answer["answer"],key+" 释义真值与答案不一致")
                for image in q.get("images",[]):
                    row=figures[image]
                    check(image not in figures_seen and row["sha256"]==meta["image_hashes"][image],
                          key+" 图版重复或摘要变化")
                    figures_seen.add(image)
                    check(any(ref.get("asset")==image and ref.get("source_id")=="src/"+row["source"]
                              and ref.get("box")==row["box"] for ref in meta["refs"]),key+" 图源未定位")
        for person in participants:
            check(not any(person in json_text(i) for i in items.values()),"盲面出现实测对象 "+person)
        summary = {"n":len(items),"units":len({r["unit"] for r in metadata.values()}),
                   "tags":dict(task_tags)}
        for field in ("family","task","split","level","origin"):
            summary[field] = dict(Counter(r[field] for r in metadata.values()))
        summary["files"] = {name:file_hash(ROOT/track/name) for name in
                            ("items.jsonl","answers.jsonl","evidence.jsonl","score.py","baseline.py","instructions.md")}
        data["tracks"][track] = summary
        print(track,len(items),"题",summary["units"],"组",summary["split"],summary["task"])
    check(len(plate_seen)==len(windows) and set(figures)==figures_seen, "有注册图版未按原计划入卷")
    data["not_archived_in_this_copy"] = detached
    data["registry_sha256"]=file_hash(ROOT/"archive"/"manifest.jsonl")
    write_json(ROOT / "reports" / VERSION / "public-check.json",data)
    print("已检查",len(registry),"条来源。核对可用原件摘要",archives,"。外部快照或未下载附件",detached)

