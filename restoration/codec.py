"""无损编码二值墨线。每列用闭区间和单个行号表示，行号从 1 开始。"""
import re
HEIGHT = 56
WIDTH = 84
GAP = 8
FIRST = (WIDTH-GAP)//2


def encode(ink):
    ink = sorted(set(ink))
    spans = []
    for n in ink:
        if spans and n == spans[-1][1]+1:
            spans[-1][1]=n
        else:
            spans.append([n,n])
    return ",".join(str(a) if a==b else f"{a}-{b}" for a,b in spans) or "."


def spans(token):
    if token==".":
        return []
    if type(token) is not str or not 1<=len(token)<=180:
        raise ValueError("区间编码长度无效")
    result=[]
    for part in token.split(","):
        if not re.fullmatch(r"[1-9][0-9]?(?:-[1-9][0-9]?)?",part):
            raise ValueError("区间语法错误")
        a,b = int(part.split("-")[0]),int(part.split("-")[-1])
        if not 1<=a<=b<=HEIGHT or (a==b and "-" in part):
            raise ValueError("超界或非标准区间")
        if result and a<=result[-1][1]+1:
            raise ValueError("须由小到大合并连续区间")
        result.append((a,b))
    return result


def valid(value):
    if type(value) is not list or len(value)!=GAP:
        return False
    try:
        for text in value:
            spans(text)
        return True
    except ValueError:
        return False


def points(value):
    return {(x,y) for x,column in enumerate(value)
            for a,b in spans(column) for y in range(a,b+1)}

