"""从逐图核定的黑白栅格无损构造盲图。此模块只使用 Python 标准库。"""
from __future__ import annotations

import struct
import zlib
from support import ROOT,rows,digest
from restoration.codec import FIRST,GAP,HEIGHT,WIDTH,spans
from curation.library import register,reference

TASK=("这张历史掌图有一条竖向缺带。请恢复缺带内的墨迹。原图宽 84 列，高 56 行。"
      "缺带为第 39 至 46 列。坐标均从 1 起，列向右、行向下。"
      "按列从左到右填 8 个字符串，各列按升序给出墨色像素的连续行段。"
      "例如连续第 4 至 7 行和孤立第 15 行写成 4-7,15。全白列填英文句点。")
FORMAT={"type":"ink_runs","height":HEIGHT,"length":GAP,"range":"inclusive","start":1}

def register_prints():
    manuscript="https://wellcomecollection.org/works/fukvyaa3"
    for suffix,name in [("pdf","全书扫描"),("json","IIIF 目录")]:
        register("b3034167x."+suffix,"The book of palmestry and physiognomy，伦敦，1651，"+name,
                 manuscript,"John Indagine，Fabian Withers 英译，J. Cottrel 为 Edw. Blackmore 印，Wellcome Collection",
                 "IIIF 标注 Public Domain Mark 1.0。原 PDF 保留，题图为二值化后的局部遮挡。",
                 "https://creativecommons.org/publicdomain/mark/1.0/",kind="historical_print",save=True,
                 accession="Wellcome b3034167x / fukvyaa3")
    url="https://doi.org/10.11501/760697"
    for no in [None,10,11,12,13,14]:
        key="n760697.json" if no is None else f"nd760697_{no}.jpg"
        register(key,"墨色手筋人相独稽古 一名・指南秘訣集，下，明治十六年三月",
                 url,"手塚貞彦著，松田文書堂，国立国会図書館所蔵",
                 "NDL IIIF 元数据 Access Restrictions = PDM。利用时注明国立国会图书馆藏，已裁取局部、二值化并遮挡。",
                 "https://dl.ndl.go.jp/ja/help_iiif",kind="historical_print",save=True,
                 accession="特38-283 / 書誌 000000423568 / info:ndljp/pid/760697",canvas=no)


def expand(columns):
    if len(columns)!=WIDTH:
        raise ValueError("盲图列数异常")
    data=bytearray(b"\xff"*(WIDTH*HEIGHT))
    for x,col in enumerate(columns):
        for a,b in spans(col):
            for y in range(a-1,b):
                data[y*WIDTH+x]=0
    return bytes(data)


def blind_image(columns,scale=6):
    """绘制与输入等价的栅格，缺带位置填蓝，隐藏列不参与图像编码。"""
    masked=columns[:FIRST]+["."]*GAP+columns[FIRST+GAP:]
    pixels=expand(masked)
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    header=struct.pack(">IIBBBBB",WIDTH*scale,HEIGHT*scale,8,2,0,0,0)
    raw=bytearray()
    for y in range(HEIGHT):
        line=bytearray(b"\x00")
        for x in range(WIDTH):
            color=b"\x9c\xcc\xee" if FIRST<=x<FIRST+GAP else bytes([pixels[y*WIDTH+x]])*3
            line.extend(color*scale)
        raw.extend(line*scale)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+chunk(b"IDAT",zlib.compress(bytes(raw),9))+chunk(b"IEND",b"")


def restore(add):
    register_prints()
    dest=ROOT/"restoration"/"assets"
    dest.mkdir(parents=True,exist_ok=True)
    for row in rows(ROOT/"curation"/"windows.jsonl"):
        code=row["plate"]
        n=row["pdf_or_scan"]
        columns=row["columns"]
        if digest(expand(columns))!=row["binary_sha256"]:
            raise ValueError("栅格真值与原件处理摘要有差异 "+code)
        answer=columns[FIRST:FIRST+GAP]
        if code.startswith("EN"):
            split="dev"
            family="Indagine 伦敦 1651"
            # 同一对相邻页只计一组，不扩大重复版框的独立性。
            unit=f"IND-{n//2:02d}"
            refs=[reference("b3034167x.pdf",f"PDF 第 {n} 页单掌图，长边 1080，页内坐标见 box","input",n),
                  reference("b3034167x.json",f"IIIF canvas {n-1}，PDF 有另加封面","protocol")]
        else:
            split="holdout"
            family="手塚貞彦 松田文书堂 1883"
            unit=f"NDL-{n}"
            refs=[reference(f"nd760697_{n}.jpg",f"相册第 {n} 帧，标注图 {row['instance']}，以页内坐标为准","input"),
                  reference("n760697.json",f"canvas {n}（从 1 起）","protocol")]
        png=blind_image(columns)
        asset=code+".png"
        (dest/asset).write_bytes(png)
        observation={"left":columns[FIRST-1],"right":columns[FIRST+GAP],
                     "context_left":columns[FIRST-8:FIRST],"context_right":columns[FIRST+GAP:FIRST+GAP+8]}
        add("restoration","R"+("1" if code.startswith("EN") else "2")+code[2:],TASK,
            ["蓝带表示待补区域。下列左右八列均按图面从左到右读取。",observation],FORMAT,answer,
            {"unit":unit,"entity":code,"family":family,"task":"ink_recovery","split":split,
             "tags":["手相","掌纹","版刻"],"medium":"历史掌图","level":"密集墨线" if row["ink"]>=100 else "稀疏墨线",
             "origin":"据原件遮挡新编","cutoff":"原页二值化后遮住连续八列，交付时仅见两侧及相邻可见列的无损编码。",
             "truth":answer,"refs":refs,"reason":"由同一原件未遮挡前的墨迹逐像素计算。人工设缺带，无人工描补。",
             "image_hashes":{asset:digest(png)},"outcome_type":"实测像素",
             "measurement":{k:v for k,v in row.items() if k!="columns"}},
            images=[asset])

