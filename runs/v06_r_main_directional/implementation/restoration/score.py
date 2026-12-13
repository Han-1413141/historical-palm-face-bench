"""只评价真实印刷图版的遮挡像素。按图版计算前景 F1 和同列墨迹几何距离。"""
from collections import defaultdict
from restoration.codec import points,HEIGHT
from support import common_report,ratio,leave_one_out


def distance(src,dst):
    if not src or not dst:
        return HEIGHT
    by_x=defaultdict(list)
    for x,y in dst:
        by_x[x].append(y)
    return sum(min((abs(y-z) for z in by_x[x]),default=HEIGHT) for x,y in src)/len(src)


def grade(gold,predicted):
    actual=points(gold)
    pred=points(predicted) if predicted is not None else set()
    if not actual:
        raise ValueError("遮挡区域没有实测墨迹")
    hit=len(actual & pred)
    return {"correct":int(actual==pred),
            "intersection":hit,"gold_ink":len(actual),"predicted_ink":len(pred),
            "ink_f1":round(2*hit/(len(actual)+len(pred)),8),
            "ink_iou":ratio(hit,len(actual|pred)),
            "distance_px":round((distance(actual,pred)+distance(pred,actual))/2,8)}


def pixel_summary(group):
    total=len(group)
    by_group=defaultdict(list)
    for item in group:
        by_group[item["unit"]].append(item["ink_f1"])
    matched=sum(i["intersection"] for i in group)
    gt=sum(i["gold_ink"] for i in group)
    restored=sum(i["predicted_ink"] for i in group)
    return {"n":total,"units":len(by_group),
            "ink_f1_macro":ratio(sum(i["ink_f1"] for i in group),total),
            "unit_f1_macro":ratio(sum(sum(v)/len(v) for v in by_group.values()),len(by_group)),
            "ink_f1_micro":ratio(2*matched,gt+restored),
            "distance_px":ratio(sum(i["distance_px"] for i in group),total),
            "ink_recall":ratio(matched,gt),"ink_precision":ratio(matched,restored)}


def evaluate(items):
    for row in items:
        row.update(grade(row["gold"],row["answer"] if row["status"]=="answered" else None))
    report=common_report(items)
    report["metric"]="unit_f1_macro"
    report["pixels"]=pixel_summary(items)
    report["ink_sensitivity"]=leave_one_out(items,"ink_f1")
    report["source_sensitivity"]=leave_one_out(items,"ink_f1","family")
    report["pixel_groups"]={}
    for field in ("split","family","level","unit","task"):
        groups=defaultdict(list)
        for row in items:
            groups[row[field]].append(row)
        report["pixel_groups"][field]={k:pixel_summary(v) for k,v in sorted(groups.items())}
    report["interpretation"]="主指标见 pixels.unit_f1_macro。overall 的 correct 是整块像素完全吻合数。"
    return report

