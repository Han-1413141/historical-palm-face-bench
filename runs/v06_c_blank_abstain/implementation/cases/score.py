"""指认事先登记的事件。仅作等价短语和年龄区间匹配，不做文本生成或语义猜测。"""
import unicodedata
from collections import defaultdict
from itertools import combinations
from support import common_report, leave_one_out, ratio


def normalize(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).strip("。.!！")


def accepted(node):
    return {normalize(x) for x in [node["event"], *node["aliases"]]}


def nearest_age(age, node):
    """按每次有依据的年龄区间分别取距离，不能合成一个大区间。"""
    possible = [node, *node.get("repeats", [])]
    return min((max(0, event["low"] - age, age - event["high"]), index)
               for index, event in enumerate(possible))


def matching(proposals, milestones, tolerance):
    """最多四项。穷举一对一对应，优先命中数，再优先年龄误差小，按索引消除并列。"""
    names = [accepted(node) for node in milestones]
    options = []
    for record in proposals:
        row = []
        for index, node in enumerate(milestones):
            if normalize(record["event"]) not in names[index]:
                continue
            distance, _ = nearest_age(record["age"], node)
            if tolerance is None or distance <= tolerance:
                row.append((index, distance))
        options.append(row)

    def visit(pos, used):
        if pos == len(options):
            return ()
        choices = [visit(pos + 1, used)]
        for target, distance in options[pos]:
            if target not in used:
                choices.append(((pos, target, distance),) + visit(pos + 1, used | {target}))
        return min(choices, key=lambda seq: (-len(seq), sum(x[2] for x in seq), seq))
    return visit(0, set())


def match_case(item):
    proposals = item["answer"] if item["status"] == "answered" else []
    milestones = item["milestones"]
    total = len(milestones) + len(proposals)
    item["submitted"] = len(proposals)
    item["targets"] = len(milestones)
    for metric, window in (("event_f1",2), ("exact_age_f1",0), ("wide_age_f1",5), ("event_only_f1",None)):
        pairs = matching(proposals, milestones, window)
        item[metric] = ratio(2 * len(pairs), total)
        if metric == "event_f1":
            item["matches"] = [{"submitted":i, "target":j, "age_distance":d} for i,j,d in pairs]
            for entry in item["matches"]:
                node = milestones[entry["target"]]
                _, occurrence = nearest_age(proposals[entry["submitted"]]["age"], node)
                entry["occurrence"] = occurrence
            item["hits"] = len(pairs)
            item["correct"] = 2 * len(pairs) == total
            chosen = {m[0] for m in pairs}
            pending = []
            for pos, proposal in enumerate(proposals):
                if pos in chosen:
                    continue
                label = normalize(proposal["event"])
                reason = "phrase_not_registered"
                matched_name = None
                for index, node in enumerate(milestones):
                    if label in accepted(node):
                        matched_name = index
                        distance, _ = nearest_age(proposal["age"], node)
                        reason = "age_outside_window" if distance > 2 else "target_already_used"
                        break
                pending.append({"submitted":pos, "target":matched_name, "reason":reason})
            item["unmatched_details"] = pending
            item["unmatched"] = [proposals[entry["submitted"]] for entry in pending]
            item["missed"] = [m["event"] for i,m in enumerate(milestones) if i not in {z[1] for z in pairs}]


def events(items):
    n = len(items)
    out = {k:sum(x[k] for x in items) for k in ("hits","targets","submitted")}
    out["unmatched_by_reason"] = {
        reason:sum(entry["reason"] == reason for item in items for entry in item["unmatched_details"])
        for reason in ("age_outside_window", "target_already_used", "phrase_not_registered")
    }
    out.update(n=n, persons=n, units=len({i["unit"] for i in items}),
               complete=sum(x["correct"] for x in items),
               coverage=ratio(sum(x["status"]=="answered" for x in items),n),
               pooled_precision=ratio(out["hits"],out["submitted"]),
               pooled_recall=ratio(out["hits"],out["targets"]))
    for metric in ("event_f1","exact_age_f1","wide_age_f1","event_only_f1"):
        out[metric] = ratio(sum(x[metric] for x in items), n)
    for field in ("family","unit"):
        out[field + "_f1_macro"] = leave_one_out(items,"event_f1",field)["macro"]
    return out


def paired_specificity(items):
    """同层不同组两两互对。题图不重发，仅比较原答和其他人冻结的经历。"""
    if any(not x.get("material_id") or x["material_id"] != x.get("item") for x in items):
        return {"available":False, "reason":"只在原图卷比较原答与另一人的记录。"}
    strata = defaultdict(lambda: defaultdict(list))
    for x in items:
        name = (x["origin"], x["family"], x["medium"], x["split"], x.get("control_stratum", ""))
        strata[name][x["unit"]].append(x)

    def compare(answer, target):
        proposals = answer["answer"] if answer["status"] == "answered" else []
        expected = target["milestones"]
        matched = matching(proposals, expected, 2)
        return 2 * len(matched) / (len(proposals) + len(expected))

    details = []
    for (origin, family, medium, split, stratum), groups in sorted(strata.items()):
        blocks = []
        for left, right in combinations(sorted(groups), 2):
            own, exchanged = [], []
            for a in groups[left]:
                for b in groups[right]:
                    own.append((a["event_f1"] + b["event_f1"]) / 2)
                    exchanged.append((compare(a, b) + compare(b, a)) / 2)
            blocks.append({
                "groups":[left, right], "pairs":len(own),
                "observed":ratio(sum(own), len(own)),
                "crossed":ratio(sum(exchanged), len(exchanged)),
                "delta":ratio(sum(own) - sum(exchanged), len(own))
            })
        details.append({
            "origin":origin, "family":family, "medium":medium, "split":split, "stratum":stratum,
            "units":len(groups), "persons":sum(map(len, groups.values())), "unit_pairs":len(blocks),
            "mean_difference":ratio(sum(r["delta"] for r in blocks), len(blocks)),
            "pairs":blocks
        })
    return {
        "available":any(d["unit_pairs"] for d in details), "strata":details,
        "note":"同一层内先双向互换答案对应的记录，求本人减他人 F1，再按组对等权平均。"
               "组对共享个案，不能按独立试次数作显著性推断。无搭档层不设零分。"
    }


def evaluate(scored):
    for item in scored:
        match_case(item)
    result = common_report(scored)
    result["event_scores"] = events(scored)
    result["event_groups"] = {}
    result["paired_specificity"] = paired_specificity(scored)
    for field in ("origin", "level", "split", "medium", "family", "unit", "task", "time_grade",
                  "swap_status", "identity_risk", "control_stratum"):
        groups = defaultdict(list)
        for item in scored:
            if field in item:
                groups[item[field]].append(item)
        result["event_groups"][field] = {k:events(v) for k,v in sorted(groups.items())}
    result["event_sensitivity"] = {
        k:leave_one_out(scored, "event_f1", k) for k in ("family","unit")
    }
    result["metric"] = "每人事件与年龄 F1，主窗口前后两岁。整案正确限无漏项且无多报。"
    result["review_note"] = "未匹配原答仅指未与冻结词表和年龄同时匹配。人工复核结果另存，原分保留。"
    return result
