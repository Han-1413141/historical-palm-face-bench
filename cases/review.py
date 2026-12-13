"""主持人在首试和补测之外核对未匹配的开放回答。每份决定独立封存，绝不改分。"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
from datetime import date

from bench import verified_run, exclusive, local_file
from support import (VERSION, atomic_write, rows, read_json, write_json, write_lines,
                     frozen, file_hash, path_for, now)

CATEGORIES = ("同义表达", "年龄不符", "重复事件", "另有实据", "与史料矛盾", "依据不足")
FIELDS = {"ref", "outcome", "source", "locator", "accessed", "note"}


def pending(run):
    directory, manifest = verified_run(run)
    report = read_json(directory / "report.json")
    if report["track"] != "cases" or manifest["version"] != VERSION:
        raise ValueError("只可核查当前版本的经历卷")
    if report["control"] != "observed":
        raise ValueError("不将调图或无图对照当作本人经历核查")
    key = read_json(directory / "frozen_private_key.json")
    if frozen(key) != manifest["paper_sha256"]:
        raise ValueError("密封真值不符")
    work = {}
    for item in rows(directory / "per_item.jsonl"):
        meta = key["index"][item["id"]]["meta"]
        for mismatch in item["unmatched_details"]:
            index = mismatch["submitted"]
            ref = item["id"] + "." + str(index + 1)
            work[ref] = dict(ref=ref, item=item["item"], subject=meta["entity"],
                             birth=meta["birth"], cutoff=meta["event_cutoff"],
                             proposal=item["answer"][index], rule=mismatch,
                             records=meta["milestones"])
    return frozen(manifest), work


def validate(decisions, work):
    received = set()
    for row in decisions:
        if set(row) != FIELDS or not all(isinstance(v, str) for v in row.values()):
            raise ValueError("复核字段或类型错误")
        label = row["outcome"]
        if row["ref"] not in work or row["ref"] in received or label not in CATEGORIES:
            raise ValueError("复核编号重复、范围不符或裁定无效")
        if not row["note"].strip() or not row["locator"].strip():
            raise ValueError("需要核验理由和定位，依据不足时注明查找范围")
        date.fromisoformat(row["accessed"])
        source = row["source"]
        url = urlparse(source)
        if label != "依据不足" or source:
            in_bank = any(n["source_id"] == source for node in work[row["ref"]]["records"]
                          for n in [node, *node.get("repeats", [])])
            if not in_bank and not (url.scheme == "https" and url.netloc and not url.username):
                raise ValueError("须给该案事件来源编号或独立证据 HTTPS 地址")
        received.add(row["ref"])
    if set(work) != received:
        raise ValueError("需逐项留痕。未能确定者标依据不足")


def process(run, name, decision_file=None):
    digest, work = pending(run)
    if not work:
        raise ValueError("本测次无待核项目")
    target = path_for("reviews", name)
    extra = {}
    if decision_file:
        path = local_file(decision_file)
        if path.stat().st_size > 4*1024*1024:
            raise ValueError("人工核查记录过大，请按测次保存")
        raw = path.read_bytes()
        records = list(rows(path))
        validate(records, work)
        if sha256(raw).hexdigest() != file_hash(path):
            raise ValueError("核查文件在读取时发生变化")
        extra["decisions_sha256"] = sha256(raw).hexdigest()
        extra["counts"] = dict(Counter(r["outcome"] for r in records))
    exclusive(target)
    write_lines(target/"pending.jsonl", list(work.values()))
    if decision_file:
        atomic_write(target/"decisions.jsonl", raw)
    else:
        write_lines(target/"template.jsonl", [
            {field:(ref if field == "ref" else "") for field in sorted(FIELDS)} for ref in work
        ])
    write_json(target/"receipt.json", {
        "created":now(), "run":run, "version":VERSION, "run_manifest":digest,
        "pending_sha256":file_hash(target/"pending.jsonl"), "n":len(work),
        "status":"decisions_recorded" if decision_file else "unreviewed",
        "program_sha256":file_hash(Path(__file__)), "affects_primary":False, **extra
    })
    print(target, "待核范围", len(work), "项，主分不变。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("name")
    parser.add_argument("--decisions")
    args = parser.parse_args()
    process(args.run, args.name, args.decisions)
