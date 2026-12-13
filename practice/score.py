"""只判断最终事件。人物和证据均由运行端保管。"""
from collections import defaultdict
from support import common_report, ratio, counts, leave_one_out, group_summary


def contest_summary(group):
    """补测可能只含某届的一部分。只有完整名单参与整届比较。"""
    grouped = defaultdict(list)
    for r in group:
        grouped[r["unit"]].append(r)
    complete, incomplete = {}, {}
    for key, part in sorted(grouped.items()):
        n = part[0]["contest_size"]
        if len(part)!=n or sum(r["gold"]=="是" for r in part)!=1:
            incomplete[key] = {"present":len(part), "roster":n}
            continue
        yes = sum(r["status"]=="answered" and r["answer"]=="是" for r in part)
        complete[key] = {
            **counts(part),"yes":yes,
            "one_selected":all(r["status"]=="answered" for r in part) and yes==1,
            "all_correct":all(r["correct"] for r in part),
            "has_dispute":any(r["dispute"] for r in part),
            "issue_months":sorted({r["publication_month"] for r in part}),
            "constant_no_accuracy":ratio(n-1,n),
            "single_random_choice_exact":ratio(1,n),
            "independent_coin_exact":ratio(1,2**n),
        }
    def aggregate(rosters):
        n = len(rosters)
        result = {"contests":n,"candidates":sum(r["n"] for r in rosters)}
        for col in ("one_selected","all_correct","accuracy_all","constant_no_accuracy",
                    "single_random_choice_exact","independent_coin_exact"):
            values = [r[col] for r in rosters]
            if col in ("one_selected","all_correct"):
                result[col+"_count"] = sum(values)
            result[col+"_mean"] = ratio(sum(values),n)
        return result
    return {"complete":complete,"partial_excluded":incomplete,
            "all":aggregate(list(complete.values())),
            "without_1876":aggregate([v for k,v in complete.items() if k!="US-election-1876"]),
            "without_contested_votes":aggregate([r for r in complete.values() if not r["has_dispute"]]),
            "interpretation":"每个当届栏目名单中恰有一个最终当选者。整届完全正确要求所有人都答对。"
              "常答否为逐人参照。每届任选一人为是、其余为否的全对率期望为 1/n，独立抛币为 1/2^n。"
              "这两项是解析期望。题面不公开组号或名单。补测名单不全时只在逐人统计中保留。"}


def evaluate(items):
    for row in items:
        row["correct"] = int(row["status"] == "answered" and
                             type(row["answer"]) is type(row["gold"]) and row["answer"] == row["gold"])
    report = common_report(items)
    report["metric"] = "event_exact"
    report["target_diagnostics"] = {}
    for task in sorted({row["task"] for row in items}):
        group = [r for r in items if r["task"] == task]
        matrix = defaultdict(lambda: defaultdict(int))
        for row in group:
            response = str(row["answer"]) if row["status"] == "answered" else row["status"]
            matrix[str(row["gold"])][response] += 1
        result = {"confusion": {k:dict(v) for k,v in matrix.items()},
                  "unit_sensitivity":leave_one_out(group),
                  "family_sensitivity":leave_one_out(group,field="family")}
        labels = {
            "office":("即帝位","入相","均未发生"),
            "peerage":("王","公","侯","低于侯或未见封爵")
        }.get(task,("是","否"))
        if task!="marriage_year" and all(r["gold"] in labels for r in group):
            recalls = {}
            for label in labels:
                marg = [r for r in group if r["gold"] == label]
                recalls[label] = ratio(sum(r["correct"] for r in marg), len(marg))
            result["recall"] = recalls
            result["balanced_accuracy"] = (
                ratio(sum(recalls.values()),len(labels)) if None not in recalls.values() else None
            )
            result["uniform_expectation"]=ratio(1,len(labels))
        result["by_split"] = group_summary(group,"split")
        result["by_signal"] = group_summary(group,"signal")
        if task == "election":
            result["by_contest"] = contest_summary(group)
        if task == "year_end":
            result["by_time_grade"] = group_summary(group,"time_grade")
            exact = [r for r in group if r["time_grade"]=="编年明载"]
            result["unambiguous_dates"] = counts(exact) if exact else None
        if task == "followup10":
            def cohort(part):
                if not part:
                    return None
                summary = common_report(part)["overall"]
                summary["gold_yes"] = sum(r["gold"]=="是" for r in part)
                summary["gold_no"] = len(part)-summary["gold_yes"]
                return summary
            def edition(r):
                return r.get("edition_group") or r["printed_witness"]
            sources = sorted({edition(r) for r in group})
            result["by_edition"] = {src:cohort([r for r in group if edition(r)==src])
                                    for src in sources}
            result["selection"]=group_summary(group,"edition_status")
            result["without_name_only"]=cohort([r for r in group if r.get("name_resolution")!="单名有旁证"])
            result["without_earlier_supplement"]=cohort([r for r in group if r["edition_status"]!="早本补充"])
            result["core_by_edition"] = {
                src:cohort([r for r in group if edition(r)==src and
                            r.get("name_resolution")!="单名有旁证" and r["edition_status"]!="早本补充"])
                for src in sources
            }
            result["strict_printed_cohort"]=cohort([
                r for r in group if r["time_grade"]=="确切刊年"
                and r["edition_status"] not in ("早本补充","同期转述")
                and r.get("name_resolution")!="单名有旁证"])
            result["without_copyright_only"]=cohort([r for r in group if r["edition_status"]!="版权年本"])
            result["without_documented_earlier_figure"]=cohort([
                r for r in group if not r.get("earlier_dated_imprint")])
            result["earlier_figure_scope"]="只剔除本轮明确比对到更早有年款插图的个案，其他图不推定均为首发。"
            result["interpretation"]="按印本分列。严格子集取刊年明确、无早本回溯补样、无同期转述且排除单名旁证。另列剔除只以版权年推算的结果。"
        if task == "marriage_year":
            errors = [abs(r["gold"] - r["answer"]) for r in group
                      if r["status"] == "answered" and type(r["answer"]) is int and type(r["gold"]) is int]
            result["numeric_pairs"] = len(errors)
            result["mae_numeric_only"] = ratio(sum(errors), len(errors))
            result["numeric_targets"]=sum(type(r["gold"]) is int for r in group)
            result["year_not_yet"]=sum(r["gold"]=="未发生" for r in group)
            result["within_two_descriptive_only"]=ratio(sum(e<=2 for e in errors),len(errors))
            result["uniform_expectation"]=ratio(1,112)
        report["target_diagnostics"][task] = result
    direct = [r for r in items if r.get("signal")!="概括形容"]
    report["without_vague_descriptions"] = counts(direct) if direct else None
    report["interpretation"]="按最终结果完全匹配。各事件分列，年差误差只描述有效数值配对，不补分。"
    return report

