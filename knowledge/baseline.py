"""无参考材料的对照。开放题无法从选项作答时明确弃答。"""
import random
import hashlib
import re


def literal(question):
    """只尝试逐字复制观察材料中的引语。无合适片段时弃答。"""
    form = question["format"]
    observed = "\n".join(v for v in question.get("observations", []) if isinstance(v,str))
    if form["type"] == "enum":
        present = [v for v in form["values"] if v in observed]
        return present[0] if len(present)==1 else None
    if form["type"] not in ("short_text","array"):
        return None
    phrases = []
    for pair in re.finditer(r"‘([^’\n]+)’|“([^”\n]+)”|「([^」\n]+)」|『([^』\n]+)』",observed):
        phrase = pair[pair.lastindex].strip()
        if 0 < len(phrase) <= form["limit"]:
            phrases.append(phrase)
    if len(phrases)!=form.get("length",1):
        return None
    return phrases if form["type"]=="array" else phrases[0]


def predict(question, method, seed):
    if method == "abstain":
        return None
    if method == "literal":
        return literal(question)
    form = question["format"]
    if method not in ("first", "uniform"):
        raise ValueError("知识基线使用 first、uniform、literal 或 abstain")
    rng = random.Random(hashlib.sha256(f"{seed}|{question['id']}".encode()).digest())
    if form["type"] == "enum":
        return form["values"][0] if method == "first" else rng.choice(sorted(form["values"]))
    if form["type"] == "integer":
        return form["min"] if method == "first" else rng.randint(form["min"], form["max"])
    return None

