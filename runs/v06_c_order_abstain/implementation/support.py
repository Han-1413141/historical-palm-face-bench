"""本地出卷、归档、严格读取。四套题库只共享文件格式与通用工具。"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from io import BytesIO
from typing import Any

ROOT = Path(__file__).resolve().parent
TRACKS = ("cases", "observer", "restoration", "knowledge")
TRACK_PREFIX = {"cases": "C", "observer": "H", "restoration": "R", "knowledge": "K"}
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="microseconds")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def json_text(data: Any, pretty: bool = False) -> str:
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      indent=2 if pretty else None, separators=None if pretty else (",", ":"))


def frozen(data: Any) -> str:
    return digest(json_text(data).encode("utf-8"))


def atomic_write(path: Path, content: bytes) -> None:
    """在相同目录写入并同步后换名。运行日志允许零行，原始档案另有非空校验。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".new-", suffix=".partial", delete=False) as tmp:
        if tmp.write(content) != len(content):
            raise OSError("写入长度与预期不符")
        tmp.flush()
        os.fsync(tmp.fileno())
    Path(tmp.name).replace(path)


def write_json(path: Path, data: Any) -> None:
    atomic_write(path,(json_text(data, True) + "\n").encode("utf-8"))


def write_lines(path: Path, rows: list[dict]) -> None:
    atomic_write(path,"".join(json_text(r) + "\n" for r in rows).encode("utf-8"))


def unique_fields(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("同一对象存在重名字段")
        out[key] = value
    return out


def reject_number(value):
    raise ValueError("出现了非有限数字")


def parse(raw: bytes | str):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="strict")
    obj = json.loads(raw, object_pairs_hook=unique_fields, parse_constant=reject_number)
    # 同时拒绝 1e999、无法编码的代理码等会破坏归档的值。
    json_text(obj).encode("utf-8")
    return obj


def read_json(path: Path):
    return parse(path.read_bytes())


def rows(path: Path):
    with path.open("rb") as source:
        return [parse(s) for s in source if s.strip()]


def by_id(seq: list[dict], field: str = "id") -> dict:
    out = {}
    for row in seq:
        key = row[field]
        if key in out:
            raise ValueError(f"{field} 重复 {key}")
        out[key] = row
    return out


def path_for(folder: str, name: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,69}", name):
        raise ValueError("名称限 1 至 70 个字母、数字、短横和下划线")
    target = ROOT / folder / name
    if not target.resolve().is_relative_to(ROOT):
        raise ValueError("输出目录超出项目")
    return target


def bank(track: str):
    if track not in TRACKS:
        raise ValueError("未知题库")
    directory = ROOT / track
    prompts = by_id(rows(directory / "items.jsonl"))
    answers = by_id(rows(directory / "answers.jsonl"))
    evidence = by_id(rows(directory / "evidence.jsonl"))
    if not prompts or set(prompts) != set(answers) or set(prompts) != set(evidence):
        raise ValueError(f"{track} 的题面、真值、证据未能逐项对应")
    return prompts, answers, evidence


def ratio(numer, denom):
    return round(numer / denom, 8) if denom else None


def group_summary(scored: list[dict], key: str, multiple: bool = False):
    grouped = {}
    for item in scored:
        for label in item[key] if multiple else [item[key]]:
            grouped.setdefault(label, []).append(item)
    return {label: counts(group) for label, group in sorted(grouped.items())}


def counts(scored: list[dict]) -> dict:
    n = len(scored)
    n_answered = sum(s["status"] == "answered" for s in scored)
    correct = sum(s["correct"] for s in scored)
    return {
        "n": n,
        "units": len({s["unit"] for s in scored}),
        "families": len({s["family"] for s in scored}),
        "answered": n_answered,
        "abstained": sum(s["status"] == "abstain" for s in scored),
        "missing": sum(s["status"] == "missing" for s in scored),
        "error": sum(s["status"] == "error" for s in scored),
        "invalid": sum(s["status"] == "invalid" for s in scored),
        "correct": correct,
        "accuracy_all": ratio(correct, n),
        "coverage": ratio(n_answered, n),
        "accuracy_answered": ratio(correct, n_answered),
    }


def common_report(scored: list[dict]) -> dict:
    stats = counts(scored)
    groups = {}
    for key in ("family", "unit", "split", "task", "origin", "level", "tags", "medium",
                "time_grade","temporal_basis","outcome_type","signal"):
        if all(key in item for item in scored):
            groups[key] = group_summary(scored, key, multiple=(key == "tags"))
    for key in ("family", "unit"):
        rates = [g["correct"]/g["n"] for g in groups[key].values()]
        stats[key + "_macro"] = round(sum(rates)/len(rates), 8) if rates else None
    return {"overall": stats, "groups": groups, "sensitivity":leave_one_out(scored)}


def leave_one_out(items, metric="correct", field="unit"):
    """每次去掉一个完整组后的组等权均值范围。它不是置信区间。"""
    totals = {}
    for item in items:
        total, n = totals.get(item[field], (0,0))
        totals[item[field]] = total + item[metric], n + 1
    means = [total / n for total,n in totals.values()]
    n = len(means)
    total = sum(means)
    return {"metric":metric, "by":field, "count":n, "macro":ratio(total,n),
            "min_without_one":ratio(total-max(means),n-1) if n>1 else None,
            "max_without_one":ratio(total-min(means),n-1) if n>1 else None}


def validate_row_types(record: dict, rule: dict) -> bool:
    value = record["answer"]
    kind = rule["type"]
    if kind == "life_events":
        return (type(value) is list and 1 <= len(value) <= rule["max_events"]
                and all(type(row) is dict and set(row) == {"age","event"}
                        and type(row["age"]) is int and 0 <= row["age"] <= 120
                        and type(row["event"]) is str and 0 < len(row["event"]) <= 32
                        and row["event"].strip() == row["event"]
                        and row["event"].isprintable() for row in value))
    if kind == "ink_runs":
        from restoration.codec import valid
        return valid(value)
    if kind == "enum":
        return type(value) is str and value in rule["values"]
    if kind == "integer_or_none":
        return (type(value) is int and rule["min"] <= value <= rule["max"]) or value == "未发生"
    if kind == "integer":
        return type(value) is int and rule["min"] <= value <= rule["max"]
    if kind == "short_text":
        return type(value) is str and 0 < len(value) <= rule["limit"] and value.strip() == value
    if kind == "array":
        return (type(value) is list and len(value) == rule["length"]
                and all(type(v) is str and 0 < len(v) <= rule["limit"] and v.strip() == v for v in value))
    raise ValueError("未知作答格式")


def split_response(raw: bytes, prompts: dict) -> tuple[dict, list]:
    return parse_stream(BytesIO(raw), prompts)


def bounded_lines(stream, maximum=1024*1024):
    """只在解析时限长。原件照存，也不将过长行拆成多个答案。"""
    while True:
        line=stream.readline(maximum+1)
        if not line:
            return
        if len(line)>maximum:
            while line and not line.endswith(b"\n"):
                line=stream.readline(maximum+1)
            yield None
        else:
            yield line


def parse_stream(stream, prompts: dict) -> tuple[dict, list]:
    """留存坏行。重号使该题所有回答作废，绝不挑选最后一条或最优一条。"""
    parsed, issues, seen = {}, [], set()
    for no, line in enumerate(bounded_lines(stream), 1):
        if line is None:
            issues.append({"line":no,"error":"oversize_line"})
            continue
        if not line.strip():
            continue
        try:
            row = parse(line)
        except (ValueError, UnicodeError, RecursionError, OverflowError):
            issues.append({"line": no, "error": "bad_json"})
            continue
        if type(row) is not dict or type(row.get("id")) is not str or row["id"] not in prompts:
            issues.append({"line": no, "error": "unknown_or_missing_id"})
            continue
        opaque = row["id"]
        bad = None
        if opaque in seen:
            bad = "duplicate_id"
        elif set(row) == {"id","error"} and isinstance(row["error"], str) and row["error"].strip():
            parsed[opaque] = {"status":"error", "error":row["error"], "answer":None}
        elif set(row) != {"id", "answer"}:
            bad = "unexpected_fields"
        elif row["answer"] is None:
            parsed[opaque] = {"status":"abstain", "answer":None}
        elif not validate_row_types(row, prompts[opaque]["format"]):
            bad = "invalid_answer"
        else:
            parsed[opaque] = {"status":"answered","answer":row["answer"]}
        if bad:
            issues.append({"id": opaque,"line": no,"error":bad})
            parsed[opaque] = {"status":"invalid","answer":None,"error":bad}
        seen.add(opaque)
    for opaque in prompts:
        if opaque not in parsed:
            parsed[opaque] = {"status":"missing","answer":None}
            issues.append({"id":opaque,"error":"missing_response"})
    return {opaque:parsed[opaque] for opaque in prompts}, issues

