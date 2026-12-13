"""经历卷编目。档案照片不冒充原始匿名测试。各题、人物、日期与可接受事件另存。"""
from datetime import date
from calendar import monthrange
from pathlib import Path
from functools import lru_cache

from curation.library import SOURCES, reference, register, manual, original
from support import ROOT, rows, read_json, file_hash

RULE = {"type":"life_events","max_events":4}
QUESTION = ("只看这份材料，回顾这个人当时已经有过的亲身经历。你最有把握的是哪几件事，"
            "大约发生在多少岁？最多四件，每件写出一个年龄和一件具体的事。可以少答或弃答。"
            "不要猜姓名、评价性格、判断健康或预测以后的事。")
MEDIUM = {
    "hand": ("手部实照", ["手相","掌纹","手形"], "照片中的手背和掌面来自同一个人。请回顾拍照以前的经历。"),
    "print": ("本人掌印", ["手相","掌纹","手形"], "图为当事人留下的掌印。请回顾留印以前的经历。"),
    "face": ("历史人物实照", ["面相","神色"], "图为历史当事人的照片。请回顾拍照以前的经历。")
}


def bounds(text):
    parts = [int(z) for z in text.split("-")]
    year = parts[0]
    month = parts[1] if len(parts)>1 else 1
    if len(parts)==1:
        return date(year,1,1), date(year,12,31)
    if len(parts)==2:
        return date(year,month,1), date(year,month,monthrange(year,month)[1])
    if len(parts)==3:
        moment = date(*parts)
        return moment, moment
    raise ValueError("日期格式错误 " + text)


def age(birth, event):
    return event.year - birth.year - ((event.month,event.day) < (birth.month,birth.day))


def interval(birth, when):
    lo,hi = bounds(birth)
    start,end = bounds(when)
    return age(hi,start), age(lo,end)


def item(add, record, pictures):
    rec = dict(record)
    code = rec["id"]
    image = rec["picture"]
    info = pictures[image]
    source = info["source"]
    if file_hash(ROOT/"cases/assets"/image) != info["sha256"]:
        raise ValueError("题图与图像取页记录不符 " + code)
    original_hash = SOURCES["src/" + source]["sha256"]
    if info.get("original_sha256", original_hash) != original_hash:
        raise ValueError("取图底本与已登记原件不符 " + code)
    refs = [reference(source, rec["locator"], "input", info.get("page"), asset=image,
                      original_sha256=original_hash, extraction=info)]
    for key, position, role, *page in rec["refs"]:
        refs.append(reference(key,position,role,*page))
    milestones = []
    answers = []
    for data in rec["events"]:
        when, phrases, key, evidence, *restriction = data
        event, *aliases = phrases.split("|")
        minimum, maximum = interval(rec["birth"],when)
        if restriction:
            if len(restriction)!=2 or not minimum<=restriction[0]<=maximum or not restriction[1]:
                raise ValueError("核定年龄缺依据 " + code)
            minimum = maximum = restriction[0]
        ref = reference(key,evidence,"outcome")
        refs.append(ref)
        milestones.append({"event":event, "aliases":aliases, "low":minimum, "high":maximum,
                           "occurred":when, "evidence":evidence, "source_id":ref["source_id"],
                           "age_evidence":restriction[1] if restriction else "按已知日期边界换算周岁"})
        answers.append({"event":event, "age":maximum})
    # 同一类经历可以重复发生，年龄区间彼此分开，不得拿两次之间的岁数计分。
    for repeat in rec.get("repeats", []):
        index = repeat["target"]
        if type(index) is not int or not 0 <= index < len(milestones):
            raise ValueError("重复经历应指向已注册事件 " + code)
        date_text = repeat["when"]
        low, high = interval(rec["birth"], date_text)
        if "age" in repeat:
            if not low <= repeat["age"] <= high or not repeat.get("remark"):
                raise ValueError("另一次经历缺年龄依据 " + code)
            low = high = repeat["age"]
        ref = reference(repeat["source"], repeat["locator"], "outcome")
        refs.append(ref)
        milestones[index].setdefault("repeats", []).append({
            "occurred":date_text, "low":low, "high":high, "source_id":ref["source_id"],
            "evidence":repeat["locator"], "age_evidence":repeat.get("remark", "按已知日期换算周岁")
        })
    medium, tags, note = MEDIUM[rec["kind"]]
    stratum = rec.get("control_stratum", medium)
    protocol = "protocol" in {r["role"] for r in refs}
    origin = "据原刊匿名征答改编" if protocol else "据本人图像与档案新编"
    level = "原征答有揭晓" if protocol else "档案回顾"
    truth = "、".join(n["occurred"]+" "+n["event"] for n in milestones)
    details = {k:rec[k] for k in ("unit","entity","family","split","cutoff","birth","cutoff_date",
               "dispute","time_grade","independence","research_round","identity_risk","reason")}
    details["event_cutoff"] = rec.get("conservative_cutoff", rec["cutoff_date"])
    details["control_stratum"] = stratum
    details.update(task="published_reading" if protocol else "archive_reading",origin=origin,
                   level=level,tags=tags,medium=medium,signal=medium,truth=truth,
                   temporal_basis="只比对图像形成以前的经历。资料记载日与事件日分别核查。",
                   outcome_type="既往经历",image_hashes={image:info["sha256"]},refs=refs,
                   milestones=milestones,legacy_overlap=rec.get("legacy_overlap","不据旧卷计人数"))
    add("cases",code,QUESTION,[note],RULE,answers,details,images=[image])


def real_cases(add):
    # 旧项目有独立的历史题库和静态清单。这里只复用已查档的来源，旧题面和答案不导入。
    for row in rows(ROOT/"reports/0.4.0/sources.jsonl"):
        SOURCES.setdefault(row["source_id"],row)
    for key in ("bl1.pdf","bl2.pdf","bl5.pdf","bl6.pdf","cheiro.pdf"):
        record = SOURCES["src/"+key].copy()
        if key.startswith("bl"):
            record["license"]="IAPSOP 标示 CC BY-NC 4.0。保留完整原刊供本地非商业研究。题图按登记页码提取。"
        else:
            record["license"]="美国国会图书馆的公版书目数字本，保留完整 PDF。题图只取掌印区，屏蔽题名及署款。"
        SOURCES["src/"+key] = record
    for entry in read_json(ROOT/"curation/lives/sources.json"):
        if "note" in entry:
            manual(entry["key"],entry["note"],entry["credit"],entry["rights"])
            continue
        key = entry["key"]
        url = original(key)["url"]
        register(key,entry["title"],entry.get("stable",url),entry["credit"],
                 entry.get("rights","只登记事实和定位。原网页仅供本机复核，不转载。"),
                 entry.get("rights_url",url),kind=entry.get("kind","biography"),
                 save=entry.get("save",False),accession=entry.get("accession"))
    images = {}
    for obj in rows(ROOT/"research/case-image-log.jsonl"):
        if obj["file"] in images:
            raise ValueError("图像编目重复")
        images[obj["file"]] = obj
    for batch in sorted((ROOT/"curation/lives").glob("people-*.json")):
        for rec in read_json(batch):
            item(add,rec,images)
