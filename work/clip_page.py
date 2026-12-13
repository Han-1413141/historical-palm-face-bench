"""在只读馆藏 PDF 的内存页副本上遮住题名、签字和日期，直接输出匿名引图区。"""
import sys
import re
import json
import hashlib
from pathlib import Path
from guard import enough, ROOT


def excerpt(name, source, page, frame, stamps, reference=760, scale=2):
    enough(6*1024**2)
    if (not re.fullmatch(r"[a-z0-9_-]+",name)
            or not re.fullmatch(r"[a-zA-Z0-9_-]+\.pdf",source)):
        raise ValueError("无效的材料编号")
    import fitz
    path = ROOT / "archive/originals" / source
    dest = ROOT / "cases/assets" / (name + ".png")
    log = ROOT / "research/case-image-log.jsonl"
    temp = dest.with_name(name + ".png.partial")
    if (not path.is_file() or path.is_symlink() or not path.stat().st_size
            or dest.exists() or temp.exists()):
        raise ValueError("须有原件，不允许覆盖")
    with fitz.open(path) as pdf:
        docpage = pdf[page-1]
        unit = max(docpage.rect.width,docpage.rect.height) / reference
        def box(coords):
            result = fitz.Rect([n*unit for n in coords])
            if result.is_empty or not docpage.rect.contains(result):
                raise ValueError("文献定位越界")
            return result
        clip = box(frame)
        # 仅在本次取页的内存中加入不透明遮签区域，不写回原书。
        for region in stamps:
            docpage.draw_rect(box(region), color=None, fill=(0,0,0), width=0, overlay=True)
        zoom = scale/unit
        pix = docpage.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=clip,alpha=False)
        if pix.width<100 or pix.height<100 or max(pix.width,pix.height)>2700:
            raise ValueError("取页尺寸不合理")
        data = pix.tobytes("png")
        width, height = pix.width,pix.height
        del pix
    enough(len(data))
    checksum = hashlib.sha256(data).hexdigest()
    with temp.open("xb") as out:
        if out.write(data)!=len(data):
            raise OSError("取页未写全")
    if hashlib.sha256(temp.read_bytes()).hexdigest()!=checksum:
        raise OSError("文件写入后有变化")
    temp.rename(dest)
    record = dict(file=dest.name, source=source, page=page, program="PyMuPDF",
                  version=fitz.VersionBind, frame=frame, redactions=stamps,
                  reference=reference, scale=scale, size=[width,height], sha256=checksum)
    with log.open("a",encoding="utf8") as handle:
        handle.write(json.dumps(record,ensure_ascii=False)+"\n")
    print(dest.name, len(data), width, height, checksum,flush=True)


if __name__=="__main__":
    excerpt(sys.argv[1],sys.argv[2],int(sys.argv[3]),
            json.loads(sys.argv[4]),json.loads(sys.argv[5]))
