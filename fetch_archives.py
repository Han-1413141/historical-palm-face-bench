"""取回 v0.6.0 的原刊附件。请先阅读 NOTICE.md 与 SOURCES.md 的使用条件。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
FILES = ("bl1.pdf", "bl2.pdf", "bl5.pdf", "bl6.pdf", "cheiro.pdf", "b28125721.pdf", "b3034167x.pdf")
BASE = "https://github.com/Han-1413141/historical-palm-face-bench/releases/download/v0.6.0/"
REGISTRY_SHA256 = "e02e0d3717dbafe409c3d77e44e42dc3ee201dcbb07fd8b7c1107d182379e4ab"


def attachment_list():
    raw = (ROOT / "archive/manifest.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != REGISTRY_SHA256:
        raise ValueError("原件索引与 0.6.0 版本不一致")
    sources = {s["source_id"]: s for s in map(json.loads, raw.splitlines())}
    with (ROOT / "archive/distribution.json").open(encoding="utf-8") as stream:
        distribution = json.load(stream)
    if {p for p, r in distribution.items() if r["mode"] == "release"} != {
        "archive/originals/" + name for name in FILES
    }:
        raise ValueError("附件列表变化")
    result = {}
    for name in FILES:
        relative = "archive/originals/" + name
        entry = distribution[relative]
        original = sources["src/" + name]
        if (original["source_id"] != entry["source"] or original["archive"] != relative
                or entry["sha256"] != original["archive_sha256"]
                or entry["size"] != original["size"] or entry["url"] != BASE + name):
            raise ValueError("分发信息与原始索引不一致 " + name)
        result[name] = entry
    return result


def verify_existing(path: Path, entry: dict):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != entry["size"]:
        raise ValueError("文件类型或长度不匹配，未覆盖 " + path.name)
    with path.open("rb") as source:
        if source.read(5) != b"%PDF-":
            raise ValueError("缺少 PDF 文件头 " + path.name)
        source.seek(0)
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != entry["sha256"]:
        raise ValueError("SHA-256 不一致，未覆盖 " + path.name)


def fetch(path: Path, entry: dict):
    req = Request(entry["url"], headers={"User-Agent": "Xiang-Historical-Bench/0.6.0"})
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".partial", delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        with urlopen(req, timeout=90) as source, partial.open("wb") as out:
            if source.status != 200 or not source.geturl().startswith("https://"):
                raise ValueError("未取得完整 HTTPS 响应 " + path.name)
            total = 0
            while chunk := source.read(256 * 1024):
                total += len(chunk)
                if total > entry["size"]:
                    raise ValueError("下载内容超过登记大小 " + path.name)
                out.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        verify_existing(partial, entry)
        # 已存在的文件始终由使用者决定如何处理。
        if os.name == "nt":
            partial.rename(path)
        else:
            os.link(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="离线列出七份原件和校验值")
    parser.add_argument("--check", action="store_true", help="只核对本地文件，不下载")
    parser.add_argument("files", nargs="*", help="可指定文件名，默认处理全部")
    args = parser.parse_args()
    records = attachment_list()
    targets = list(dict.fromkeys(args.files)) or FILES
    if not set(targets).issubset(FILES):
        parser.error("文件名须来自 --list")
    folder = ROOT / "archive/originals"
    if folder.resolve() != folder or not folder.is_dir():
        raise ValueError("请保留仓库中的 archive/originals 目录，不能用外部链接代替")
    missing = []
    for name in targets:
        entry = records[name]
        path = folder / name
        if args.list:
            print(name, entry["size"], entry["sha256"], entry["url"])
            continue
        if path.exists() or path.is_symlink():
            verify_existing(path, entry)
        elif args.check:
            missing.append(name)
            continue
        else:
            print("取回", name, entry["size"], "字节", flush=True)
            fetch(path, entry)
        print("已核对", name, entry["sha256"], flush=True)
    if missing:
        raise SystemExit("本地尚缺 " + ", ".join(missing))


if __name__ == "__main__":
    main()
