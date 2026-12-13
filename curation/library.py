"""按需归档出版物，记录馆藏信息，绑定逐字定位。日常出卷与评分不导入本模块。"""
from __future__ import annotations

import gzip
import os
import re
import shutil
from functools import lru_cache
from urllib.parse import quote
from support import ROOT, file_hash, digest, rows, write_lines, atomic_write

WORK = ROOT / "work"
CACHE = WORK / "cache"
ARCHIVE = ROOT / "archive"
REGISTRY = ARCHIVE / "manifest.jsonl"
SOURCES = {r["source_id"]: r for r in rows(REGISTRY)} if REGISTRY.exists() else {}
USED = set()
SERIES = {
    "xt": "新唐書/卷",
    "jt": "舊唐書/卷",
    "zz": "資治通鑑/卷",
    "gt": "太平廣記/卷第",
    "tq": "太清神鑑 (四庫全書本)/卷",
    "ss": "宋史/卷",
    "ms": "明史/卷",
    "ys": "元史/卷",
}


def title(short):
    if short.isdigit():
        return f"欽定古今圖書集成/博物彙編/藝術典/第{short}卷"
    for k, prefix in SERIES.items():
        if short.startswith(k) and short[len(k):].isdigit():
            return prefix + short[len(k):]
    return short


@lru_cache(maxsize=1)
def retrievals():
    return {r["key"]: r for r in rows(WORK / "fetch.log")}


@lru_cache(maxsize=1)
def versions():
    return {r["title"]: r for r in rows(WORK / "wiki.log")}


def original(key):
    record = retrievals()[key]
    if file_hash(CACHE / key) != record["sha256"]:
        raise ValueError(f"获取后内容变化 {key}")
    return {k: record[k] for k in ("url", "sha256", "size", "retrieved")}


def text_source(short):
    name = title(short)
    sid = "ws/" + name
    USED.add(sid)
    if sid not in SOURCES:
        record = versions()[name]
        key, rev = record["key"], record["rev"]
        src = original(key)
        plain = (CACHE / key).with_suffix(".txt").read_text(encoding="utf8")
        if digest(plain.encode()) != record["plain_sha256"]:
            raise ValueError(f"底本处理文本变化 {name}")
        simple = re.sub(r"[\s\u200b]+", "", plain)
        saved = ARCHIVE / "text" / f"{rev}.txt"
        saved.parent.mkdir(parents=True, exist_ok=True)
        if not simple:
            raise ValueError(f"底本正文为空 {name}")
        atomic_write(saved,simple.encode())
        html = ARCHIVE / "web" / f"{rev}.html.gz"
        html.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(html,gzip.compress((CACHE / key).read_bytes(), compresslevel=6, mtime=0))
        SOURCES[sid] = {
            "source_id": sid, "title": name, "kind":"public_domain_text_transcription", **src,
            "stable":"https://zh.wikisource.org/w/index.php?oldid=" + rev,
            "revision":rev, "archive":html.relative_to(ROOT).as_posix(),
            "archive_sha256":file_hash(html), "normalized":saved.relative_to(ROOT).as_posix(),
            "normalized_sha256":file_hash(saved), "credit": name + "，维基文库各版贡献者",
            "history":"https://zh.wikisource.org/w/index.php?title=" + quote(name.replace(" ", "_")) + "&action=history",
            "license":"古籍原文公版。电子录文按 CC BY-SA 4.0 署名并相同方式共享。网页快照仅供本地校核。",
            "rights_url":"https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans",
            "transform":"取最长 .mw-parser-output，去编辑控件、导航、脚本、样式、空白及零宽空格。定位按 Unicode 码位从零起、右端不含。",
        }
    return sid


@lru_cache(maxsize=24)
def get_text(sid):
    return (ROOT / SOURCES[sid]["normalized"]).read_text(encoding="utf8")


def cite(short, anchor, context="", role="input", occurrence=None):
    sid = text_source(short)
    text = get_text(sid)
    count = text.count(anchor)
    if not count or (count != 1 and occurrence is None):
        raise ValueError(f"{short} 命中 {count} 处，定位需唯一 {anchor!r}")
    start = -1
    for _ in range(1 if occurrence is None else occurrence):
        start = text.index(anchor, start + 1)
    return {"source_id":sid, "anchor":anchor, "start":start, "end":start + len(anchor),
            "locator":context or title(short), "role":role}


def register(key, book, stable, credit, license_note, rights_url, kind="bibliographic_check",
             save=False, accession=None, **extra):
    sid = "src/" + key
    USED.add(sid)
    if sid not in SOURCES:
        record = {"source_id":sid, **original(key), "title":book, "stable":stable,
                  "credit":credit, "license":license_note, "rights_url":rights_url, "kind":kind,
                  "accession":accession, **extra}
        if save:
            dest = ARCHIVE / "originals" / key
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                if record["size"]>=1024*1024:
                    # 工作缓存只按临时文件原子替换写入。NTFS 的同内容链接不重复占用大块磁盘。
                    os.link(CACHE / key,dest)
                else:
                    shutil.copyfile(CACHE / key,dest)
            if file_hash(dest) != record["sha256"]:
                raise ValueError(f"原始档案不匹配 {key}")
            record["archive"] = dest.relative_to(ROOT).as_posix()
            record["archive_sha256"] = record["sha256"]
        SOURCES[sid] = record
    return sid


def reference(key, locator, role, page=None, **more):
    sid = "src/" + key
    if sid not in SOURCES:
        raise ValueError(f"尚未收录 {key}")
    ref = {"source_id":sid, "locator":locator, "role":role, **more}
    if page is not None:
        ref["pdf_page"] = page
    USED.add(sid)
    return ref


def manual(key,filename,credit,license_note):
    from support import read_json
    path = ROOT/"research"/"verifications"/filename
    rec = read_json(path)
    sid="src/"+key
    USED.add(sid)
    if sid in SOURCES:
        if (SOURCES[sid].get("kind")!="verification_note"
            or SOURCES[sid]["sha256"]!=file_hash(path)
            or SOURCES[sid]["url"]!=rec["url"]):
            raise ValueError("查阅笔记与已锁定的登记不符 "+sid)
        return sid
    SOURCES[sid] = {"source_id":sid,"title":rec["title"],"url":rec["url"],"stable":rec["url"],
                    "retrieved":rec["accessed"],"credit":credit,"license":license_note,
                    "accession":rec["source_id"],"rights_url":rec["url"],"kind":"verification_note",
                    "sha256":file_hash(path),"size":path.stat().st_size,
                    "archive":path.relative_to(ROOT).as_posix(),"archive_sha256":file_hash(path),
                    "hash_scope":"本地查阅笔记。未取得外部原始字节，不能作网页指纹。"}


def finish():
    write_lines(REGISTRY, [SOURCES[k] for k in sorted(USED)])

