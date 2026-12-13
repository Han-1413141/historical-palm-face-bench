"""归档机构已发布的 JPEG。去掉文件级署名和元数据段，保留原始扫描码流。"""
from pathlib import Path
import json, sys, hashlib, re, struct
from guard import ROOT, CACHE, enough


def scan_only(data):
    if data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":
        raise ValueError("JPEG 不完整")
    clean = bytearray(data[:2])
    start = 2
    removed = []
    size = None
    while data[start:start+1] == b"\xff":
        marker = data[start+1]
        if marker == 0xda:
            if not size:
                raise ValueError("无尺寸")
            clean.extend(data[start:])
            return bytes(clean), removed, size
        length = int.from_bytes(data[start+2:start+4],"big")
        if length<2 or start+2+length>len(data):
            raise ValueError("无效 JPEG 段")
        if marker in (0xc0,0xc1,0xc2):
            height,width = struct.unpack(">HH",data[start+5:start+9])
            size = [width, height]
        if marker in {0xe1,0xec,0xed,0xfe}:
            removed.append([hex(marker),length])
        else:
            clean.extend(data[start:start+2+length])
        start += 2+length
    raise ValueError("未找到图像码流")


def record(name, key):
    if not re.fullmatch(r"[a-z0-9-]+",name) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.jpg",key):
        raise ValueError("材料名称不合要求")
    enough(2*1024**2)
    dest = ROOT/"cases/assets"/(name+".jpg")
    tmp = dest.with_suffix(".partial")
    orig = CACHE/key
    if dest.exists() or tmp.exists() or not orig.stat().st_size or orig.stat().st_size > 1500000:
        raise ValueError("只允许新增已核对的小幅馆藏照片")
    data = orig.read_bytes()
    clean, removed, size = scan_only(data)
    digest = hashlib.sha256(clean).hexdigest()
    if min(size)<160 or not clean or scan_only(clean)[1]:
        raise ValueError("核对题图尺寸和元数据")
    with tmp.open("xb") as handle:
        if handle.write(clean)!=len(clean):
            raise ValueError("写入不完整")
    if hashlib.sha256(tmp.read_bytes()).hexdigest()!=digest:
        raise ValueError("题图校验失败")
    info = dict(file=dest.name,program="work/jpeg_record.py",source=key,sha256=digest,
                original_sha256=hashlib.sha256(data).hexdigest(),size=size,removed_metadata=removed)
    tmp.rename(dest)
    with (ROOT/"research/case-image-log.jsonl").open("a",encoding="utf8") as log:
        log.write(json.dumps(info)+"\n")
    print(info)


if __name__=="__main__":
    record(*sys.argv[1:])
