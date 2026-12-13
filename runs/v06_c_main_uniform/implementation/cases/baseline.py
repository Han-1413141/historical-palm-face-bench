"""只接收盲卷。固定猜测、从生活事件词中抽取以及弃答，均不读取图片或答案。"""
import random

COMMON = (
    ("离家", 18), ("结婚", 24), ("生子", 27), ("父亲去世", 35)
)
VOCABULARY = ("离家", "丧父", "丧母", "结婚", "再婚", "丧偶", "生子", "离婚", "丧子",
              "出国", "回国", "移居国外", "求学", "辍学", "毕业", "开始工作", "当学徒",
              "任教", "开店", "创业", "辞职", "入狱", "当选议员", "出版第一本书")


def predict(question, method, seed):
    if method == "abstain":
        return None
    if method == "fixed":
        pairs = COMMON
    elif method == "uniform":
        rng = random.Random(str(seed) + "|" + question["id"])
        pairs = [(event, rng.randint(8, 55)) for event in rng.sample(VOCABULARY, 4)]
    else:
        raise ValueError("可用程序为 fixed、uniform 或 abstain")
    return sorted([{"event": event, "age": age} for event, age in pairs],
                  key=lambda item: item["age"])
