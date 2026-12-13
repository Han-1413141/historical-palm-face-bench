"""无观察词汇对照。固定候选集在程序中公开，不读取调查数据或票数。"""
import hashlib
import random

VOCABULARY = (
    "anger","angry","contempt","disgust","fear","fearful","happiness","happy",
    "sad","sadness","surprise","surprised","joy","joyful","neutral","confusion",
    "confused","boredom","bored","grief","fright","horror","shock","shocked",
)

def predict(question,method,seed):
    if method=="abstain":
        return None
    if method=="fixed":
        return "happy"
    if method=="uniform":
        rng=random.Random(hashlib.sha256(f"{seed}|{question['id']}".encode()).digest())
        return rng.choice(VOCABULARY)
    raise ValueError("问卷复现基线使用 fixed、uniform 或 abstain")

