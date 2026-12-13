"""逐版图像定位。整理图、手稿、刊本的证据等级分开。"""
import hashlib
import json
from support import ROOT,rows,file_hash
from curation.library import register,reference,cite,SOURCES,CACHE,USED
from curation.scholarship import entry

IMAGES={r["asset"][:-4]:r for r in rows(ROOT/"curation/figures.jsonl")}
PDM="https://creativecommons.org/publicdomain/mark/1.0/"
COMPOUND="见《艺术典》相术部所收图的现代整理版。方向均按读者视角，不据此恢复初刊版心、笔画或页码。"
MS="英国 1648 年手稿所用图式。用今天通行的中文星座名作答，只看指定位置。"
PRINT="以 1892 年英文第六版当页手绘图、图下题名和图版目录为准。"
CHINESE="艺术典汇编与相书引文"
ENGLISH="英格兰 1648 年掌相手稿"
ALLEN="Heron-Allen 手相学手册第六版"


def sources():
    for n,batch,pid in [(667,0,53373735),(669,0,53373742),(671,0,53373747),(677,0,53373774),
                        (701,36,53373861),(750,72,53374070),(753,72,53374080)]:
        key = f"fig{n}.png"
        if "src/"+key in SOURCES:
            USED.add("src/"+key)
            continue
        raw=json.loads((CACHE/f"cmplates-batch{batch}.json").read_bytes())
        item=raw["query"]["pages"][str(pid)]
        info=item["imageinfo"][0]
        with (CACHE/key).open("rb") as data:
            sha1=hashlib.file_digest(data,"sha1").hexdigest()
        if info["sha1"]!=sha1 or info["extmetadata"]["LicenseShortName"]["value"]!="Public domain":
            raise ValueError("需重新查证 Commons 版次或许可")
        register(key,item["title"],info["descriptionshorturl"],
                 "《古今圖書集成》艺术典，平台署陈梦雷。Wikimedia Commons 图式整理版",
                 "Commons 文件页标 Public domain。原图时代标作 1700–1725，所取 PNG 是 2016 年整理文件。",
                 info["descriptionurl"],"modern_diagram_of_public_domain_work",True,str(pid),
                 upload_date=info["timestamp"],provider_sha1=sha1)
    for key,work in [("L0068571.jpg","n3a7848p"),("L0068573.jpg","mxr8r6sk")]:
        register(key,"English manual of practical chiromancy, MS.8727 (1648) · "+key[:-4],
                 "https://wellcomecollection.org/works/"+work,"Wellcome Collection, London",
                 "Public Domain Mark 1.0，出处为 Wellcome Collection 图像记录。",PDM,
                 "manuscript_scan",True,"MS.8727 / "+key[:-4],catalogue=work,
                 catalogue_api="https://api.wellcomecollection.org/catalogue/v2/works/"+work+"?include=items,identifiers")
    register("b28125721.pdf","A Manual of Cheirosophy, 6th ed., London, 1892",
             "https://wellcomecollection.org/works/azwm49jb",
             "Ed. Heron-Allen，绘图 Rosamund Brunel Horsley。Wellcome Collection",
             "Public Domain Mark 1.0，IIIF manifest 标记。",PDM,
             "published_scan",True,"b28125721",iiif="https://iiif.wellcomecollection.org/presentation/v2/b28125721")

def plate(add,code,unit,tags,skill,question,details,answer,what,explain,more=(),series="china",**kw):
    family,split,bounds,level={
        "china":(CHINESE,"dev",COMPOUND,"转绘图·图文核对"),
        "ms":(ENGLISH,"holdout",MS,"原手稿图·读图"),
        "print":(ALLEN,"holdout",PRINT,"原刊图·图文核对"),
        "kyoto":("京都文化四年刊相书及同版后印","holdout","按所附和刻本的栏线和行序。仅限此本，按读者方向计列。","原刊图·图文核对")
    }[series]
    files,anchors=[],[]
    for label,loc in what:
        r=IMAGES[label]
        asset=r["asset"]
        if file_hash(ROOT/"knowledge/assets"/asset)!=r["sha256"]:
            raise ValueError(asset+" 与截取记录不一致")
        files.append(asset)
        anchors.append(reference(r["source"],loc,"basis",r["pdf_page"],box=r["box"],
                                 raster=r["raster"],rotate_clockwise=r["rotate_clockwise"],
                                 asset=asset,gray_sha256=r["gray_sha256"]))
    entry(add,code,unit,tags,skill,question,details,answer,anchors+list(more),explain,
          family=family,split=split,images=files,level=level,bounds=bounds,**kw)

def diagrams(add):
    sources()
    plate(add,"K4001","ART640-玉掌分区","手相 图式","图文定位",
          "旧图中“主”和“宾”标在两个指端。按主、宾的顺序，写出各自所在的手指名。",
          ["依图中拇指辨别各指。用食指、中指、无名指、小指等名称。"],
          ["食指","无名指"],[("a1","图 0667《八卦二宮之圖》上方指端")],
          "拇指画在左边。主在食指，宾在中指右边的无名指。",variants=[["食指","無名指"]])
    plate(add,"K4002","ART640-三峰","手相 图式","辨析",
          "校录员把同一横排三个以“峯”收尾的题签抄乱了。请按食指、中指、无名指的顺序恢复题签。",
          ["只抄两个字的完整峰名，排除上方小字和小指下的单字。使用简体或按图照录。"],
          ["德峰","禄峰","福峰"],[("a2","图 0669《富貴奇紋之圖》指下并列三峰")],
          "从读者左向右分别为德、禄、福。不可把小字里的峰字移到这一排。",
          variants=[["德峯","祿峯","福峯"],["德峰","祿峰","福峰"]])
    plate(add,"K4003","ART640-四季","手相 气色 图式","应用",
          "为图中的四处补配同节所说的当令正色。按拇指根一侧、靠指根的中央、靠小指的一侧、靠腕的中央依次写四个单字。",
          ["用原书的颜色字，勿填列在后一句的失时颜色。"],
          ["青","赤","白","黑"],[("a3","图 0671《四季紋》四季标位")],
          "四处依次是春、夏、秋、冬。正文逐季规定青、赤、白，接着说黑喜冬。",
          [cite("640","春青夏赤秋宜白，四季之中黑喜冬","神相全编十·四季纹","basis")])
    plate(add,"K4004","ART640-两纹","手相 掌纹 图式","辨析",
          "两幅旧图的题签脱落。依附件次序写回各自的三字纹名。",
          ["本组留下一幅指节密布纵线的图和一幅掌内有两处交叉的图。名称取自这一组旧掌图。"],
          ["川字纹","双鱼纹"],[("a5","图 0701《川字紋》图心，原签在图外"),("a4","图 0677《雙魚紋》图心，原签在图外")],
          "第一幅是指节处的纵线，不能按现代俗称只认掌中三线。第二幅按图题定名，交叉画法不同于写实鱼形。",
          [cite("640","川字紋五指俱生川字紋","神相全编十·川字纹","basis"),
           cite("640","雙魚紋《雙魚居》","神相全编十·双鱼纹","basis")],variants=[["川字紋","雙魚紋"]])
    plate(add,"K4005","ART642-玉枕图","骨相 枕骨 图式","图文定位",
          "这张后脑图中央纵轴上，最上面的三处横排白地字框分别写了什么？从上往下给出框内原有文字。",
          ["每框从右往左读。只抄字框，不补省去的“枕”，不抄下方圆圈。"],
          ["仰月","鸡子","横山枕"],[("b1","图 0750《玉枕圖》中央三层")],
          "上框仰月，中框鸡子，下框横山枕。图签没有写作下文另一处的横山一字枕。",
          variants=[["仰月","雞子","橫山枕"],["仰月","雞子","横山枕"]])
    plate(add,"K4006","ART642-额痣","痣相 面相 图式","应用",
          "校样从读者右侧起给额部这排痣点编号。把“妨夫”“妨父母”“再嫁”三列上方的点按这个次序换成编号。",
          ["最右边的点是 1，向左递增。仅记录图上位置，按顺序给三个阿拉伯数字字符串。"],
          ["4","8","6"],[("b2","图 0753《女人面痣之圖》眉上十列")],
          "图面自右起可数产厄、损夫、客死、妨夫、害亲、再嫁、少奴、妨父母、九夫及最左一列。字义和古代评价均不作标签。")
    manuscript(add)
    manual(add)


def manuscript(add):
    plate(add,"K4101","WC-MS8727","手相 图式 方位","应用",
          "一张方位索引要按东、北、西的次序登记图中相应位置。依次填该位置所对应的手部。",
          ["按图中英文方位字，不套用地图朝向。请用指端、腕部、拇指侧、小指侧中的三个词。"],
          ["指端","拇指侧","腕部"],[("c1","MS.8727 第 4 页右上图 · Zenith East / North / Nadir West")],
          "手稿把 East 放在指端，North 放在拇指一侧，West 在腕下，朝向与现代上北地图不同。",
          variants=[["指端","拇指側","腕部"]],series="ms")
    plate(add,"K4102","WC-MS8727","手相 图式 星曜","辨析",
          "同一个指节有行星符号和黄道符号。只取食指上的黄道符号，由指尖向指根依次写出三个星座名。",
          ["排除最上方的行星符号。用白羊座一类通行简体星座名。"],
          ["白羊座","金牛座","双子座"],[("c2","MS.8727 方格掌图 · 食指三节，木星符号下方起")],
          "由上而下辨认 ♈、♉、♊，最上方另有木星。排除掌面的附记和边栏短语。",
          variants=[["白羊座","金牛座","雙子座"],["牡羊座","金牛座","雙子座"],["牡羊座","金牛座","双子座"]],series="ms")


def manual(add):
    index=reference("b28125721.pdf","原书第 13 页 List of Illustrations，图版 I–IX 对照","basis",22)
    for code,left,right,a,b,clue in [
        ("K4201",("h2","Plate II · The Spatulate, or Active Hand"),
         ("h4","Plate IV · The Square, or Useful Hand"),"spatulate","square",
         "铲形与方形在图版目录分别列作第二、四型。以图下的第一题名为准，active 和 useful 为副名。"),
        ("K4202",("h6","Plate VI · The Pointed, or Psychic Hand"),
         ("h3","Plate III · The Conic, or Artistic Hand"),"pointed","conic",
         "第一幅题名 Pointed，第二幅题名 Conic。二者不能仅凭指端都变窄而合并。"),
        ("K4203",("h1","Plate I · The Elementary Hand"),
         ("h5","Plate V · The Knotty, or Philosophic Hand"),"elementary","knotty",
         "依两图正背面的轮廓核对。目录把第二图的指节型列作 Knotty，副名 Philosophic。")]:
        plate(add,code,"ALLEN-HandTypes","手相 手形 图式","辨析",
              "校订手形图版。按附件次序给两幅图找回原书英文主名。每幅含一手的正反两面。",
              ["填两个小写单词。主名可选 elementary、spatulate、conic、square、knotty、pointed。不要用副名。"],
              [a,b],[left,right],clue+" 原扫描近书脊处可能截去少量轮廓，保留所见。",[index],series="print")
    plate(add,"K4204","ALLEN-Map","手相 图式 星曜","图文定位",
          "无名指三节旁分别印有三个英文层次词。按从指根到指尖的顺序录入。",
          ["填原图的英文单词。忽略指节里画的符号及其他手指旁的字。"],
          ["Instinct","Reason","Intuition"],[("h7","Plate VII · The Map of the Hand · 无名指之右")],
          "字样由下向上为 Instinct、Reason、Intuition。Material Order 在另一侧。",
          [index],series="print",variants=[["instinct","reason","intuition"]])
    plate(add,"K4205","ALLEN-LineConditions","手相 掌纹 图式","理解",
          "依原图版用词依次登记 a 的分枝方向、b 的分枝方向和右侧交织线的类型。",
          ["方向填 ascending 或 descending，末项填原书修饰 lines 的一个词。全部使用小写英文。"],
          ["ascending","descending","chained"],[("h8","Plate VIII 局部 · 左 a、b 分枝与右 Fig.6")],
          "图下左题签写明上行和下行的分枝，右题签用 Chained。右图属于线的状况，勿与独立格状符号混淆。",
          [index],series="print")
    plate(add,"K4206","ALLEN-Signs","手相 掌纹 图式","辨析",
          "校对两个相邻图组。从左到右依次写出本版对这两组记号的英文定名。",
          ["右边三个画法共用一项题签。按题签去掉定冠词，每组写一个小写英文单词。"],
          ["island","triangle"],[("h9","Plate IX · Fig.14 和 Fig.15，扫描横置，顺时针旋转后截取")],
          "左边梭形图在本版定为 Island，右边三个三角画法同属 Triangle。邻图 Circle 另列。",[index],series="print")
    plate(add,"K4207","ALLEN-Ages","手相 掌纹 年序 图式","推理",
          "图中有两列岁数刻度。沿刻度增大的方向追线，拇指根周围的弧线和掌心近直线各向哪端走？",
          ["先答弧线，再答近直线。每项以一个表示身体部位的汉字加“端”字作答。"],
          ["腕端","指端"],[("h10","Plate XI · Ages upon the Lines of Life and of Fortune")],
          "弧线上端标个位数、下端及腕，近直线由近腕的 5 增到指根下的 90。两列增序相反。",
          [reference("b28125721.pdf","原书第 14 页 List of Illustrations · XI","basis",23)],series="print")


