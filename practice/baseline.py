"""不读取答案。固定先验与按公开请求编号生成的可复现随机对照。"""
import hashlib
import random


def predict(question, method, seed):
    if method == "abstain":
        return None
    form = question["format"]
    if method in ("fixed","first"):
        if form["type"] == "integer_or_none":
            return 25
        if form["type"] == "integer":
            return (form["min"] + form["max"]) // 2
        if method == "first":
            return form["values"][0]
        return "否" if "否" in form["values"] else sorted(form["values"])[0]
    if method != "uniform":
        raise ValueError("实测基线使用 fixed、first、uniform 或 abstain")
    rng = random.Random(hashlib.sha256(f"{seed}|{question['id']}".encode()).digest())
    if form["type"] == "integer_or_none":
        return rng.choice([*range(form["min"], form["max"] + 1), "未发生"])
    if form["type"] == "integer":
        return rng.randint(form["min"], form["max"])
    return rng.choice(sorted(form["values"]))

