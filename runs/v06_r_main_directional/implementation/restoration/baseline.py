"""纯 Python 参考法。依据缺口两侧可见墨段对齐并作线性内插。"""
from functools import lru_cache
from statistics import median
from restoration.codec import GAP, HEIGHT, encode,spans


def align(a,b):
    @lru_cache(None)
    def dp(i,j):
        if i==len(a) and j==len(b):
            return 0, ()
        choices=[]
        if i<len(a) and j<len(b):
            shift=abs(sum(a[i])-sum(b[j]))/2
            lw=a[i][1]-a[i][0]
            rw=b[j][1]-b[j][0]
            cost,path=dp(i+1,j+1)
            choices.append((cost+shift+.4*abs(lw-rw),((a[i],b[j]),)+path))
        if i<len(a):
            cost,path=dp(i+1,j)
            choices.append((cost+8,((a[i],None),)+path))
        if j<len(b):
            cost,path=dp(i,j+1)
            choices.append((cost+8,((None,b[j]),)+path))
        return min(choices,key=lambda p:p[0])
    return dp(0,0)[1]


def interpolate(left,right):
    result=[]
    pairing=align(spans(left),spans(right))
    for col in range(1,GAP+1):
        strip=set()
        t=col/(GAP+1)
        for a,b in pairing:
            if a and b:
                low,high=[round((1-t)*x+t*y) for x,y in zip(a,b)]
            elif a and t<.5:
                low,high=a
            elif b and t>.5:
                low,high=b
            else:
                continue
            strip.update(range(low,high+1))
        result.append(encode(strip))
    return result


def edge_direction(segment, outside):
    """向可见区追踪一段墨线，回归朝缺口方向的斜率。"""
    base=sum(segment)/2
    current=base
    slope=0.0
    gradients=[]
    for step,column in enumerate(outside,1):
        candidates=spans(column)
        if not candidates:
            break
        def distance(pair):
            return (abs(sum(pair)/2-current-slope)
                    +0.3*abs((pair[1]-pair[0])-(segment[1]-segment[0])))
        closest=min(candidates,key=distance)
        if distance(closest)>4:
            break
        current=sum(closest)/2
        gradients.append((current-base)/step)
        slope=median(gradients)
    return -slope


def directional(left_context,right_context):
    """保持笔画顺序。双边对应时按端点切向平滑插值，其余笔画仅延伸半段。"""
    pairs=align(spans(left_context[-1]),spans(right_context[0]))
    columns=[set() for _ in range(GAP)]
    length=GAP+1
    for a,b in pairs:
        left=edge_direction(a,left_context[-2::-1]) if a else 0.0
        right=-edge_direction(b,right_context[1:]) if b else 0.0
        for col,pixels in enumerate(columns,1):
            t=col/length
            if a and b:
                chord=(sum(b)-sum(a))/(2*length)
                # 限制由端点方向造成的摆动，以免分叉处发散。
                d0=max(-1.5,min(1.5,left-chord))
                d1=max(-1.5,min(1.5,right-chord))
                correction=t*(1-t)*length*((1-t)*d0-t*d1)
                lo,hi=(round((1-t)*x+t*y+correction) for x,y in zip(a,b))
            elif a and t<.5:
                lo,hi=(round(y+left*col) for y in a)
            elif b and t>.5:
                lo,hi=(round(y-right*(length-col)) for y in b)
            else:
                continue
            pixels.update(range(max(1,lo),min(HEIGHT,hi)+1))
    return [encode(ys) for ys in columns]


def predict(question,method,seed):
    if method not in ("abstain","empty","copy","linear","directional"):
        raise ValueError("图版复原使用 empty、copy、linear、directional 或 abstain")
    if method=="abstain":
        return None
    if method=="empty" or not question["observations"]:
        return ["."]*GAP
    edges=question["observations"][-1]
    if method=="copy":
        return [edges["left"]]*(GAP//2)+[edges["right"]]*(GAP-GAP//2)
    if method=="linear":
        return interpolate(edges["left"],edges["right"])
    return directional(edges["context_left"],edges["context_right"])

