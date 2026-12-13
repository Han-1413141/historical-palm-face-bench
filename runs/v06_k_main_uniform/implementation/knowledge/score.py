"""知识卷仅采纳明列的完整答案。多项有序转写整题判断。"""
from support import common_report, group_summary


def evaluate(items):
    for row in items:
        values = [row["gold"], *row["variants"]]
        row["correct"] = int(row["status"] == "answered" and any(
            type(candidate) is type(row["answer"]) and candidate == row["answer"] for candidate in values
        ))
    report = common_report(items)
    report["metric"] = "knowledge_exact_whitelist"
    report["by_skill"] = group_summary(items, "skill")
    report["by_medium"] = group_summary(items, "medium")
    return report

