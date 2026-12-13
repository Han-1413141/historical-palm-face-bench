# 历史手相与面相 AI 基准集 · 研究版

[固定猜测程序](cases/baseline.py)不读图，对 30 位历史当事人都猜同样的四件事，18 岁离家、24 岁结婚、27 岁生子、35 岁父亲去世。只核对事件时，按人平均 F1 为 **0.25**。再要求年龄与档案相差不超过两岁，F1 降至 **0.05833**，120 项经历中只命中 7 项。[查看这次评分的完整记录](runs/v06_c_main_fixed/report.json)

![历史经历卷事件和年龄的对照结果](assets/overview.svg)

[八个图例](样卷/说明.md) · [逐题查阅](reports/0.6.0/逐题查阅.html) · [出卷与评分](使用说明.md) · [数据卡](DATA_CARD.md) · [来源与许可](NOTICE.md) · [原件下载](https://github.com/Han-1413141/historical-palm-face-bench/releases/tag/v0.6.0)

## 从 1893 年的一次匿名征答开始

[第一案](样卷/第01案.md)给出同一人的双手，左边两张是手背，右边两张是掌面。原刊请读者回顾过去、描述性格并预测将来。本卷只取第一问，要求写出拍照前已经发生的具体事件和当时的周岁。

<img src="cases/assets/h01.png" alt="1893 年《Borderland》原刊，左列为双手手背，右列为掌面" width="460">

*W. T. Stead 编，《Borderland》第一卷第一期，印页 76。截自 [IAPSOP 数字本](https://iapsop.com/archive/materials/borderland/borderland_v1_n1_jul_1893.pdf)，按 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) 使用。[逐件署名](SOURCES.md)*

[原刊第二期](https://iapsop.com/archive/materials/borderland/borderland_v1_n2_oct_1893.pdf)在印页 179 揭晓了当事人的身份。[第一案证据](cases/evidence.jsonl#L1)逐项列出自述、讣告和年龄依据。例如，他在 1871 年 7 月出任报纸主编，生日也在当月。由于上任的具体日期未详，档案把年龄记为 21 至 22 岁。

每人最多回答四件事，可以弃答。事件按登记名称和别名匹配，每项回答和每条记录最多各用一次。主评分将年龄区间向两端各放宽两岁，先按 **2 × 匹配数 ÷（提交数 + 档案事件数）** 计算个人 F1，再按人平均。[查看匹配算法](cases/score.py)

## 四卷分别计分

| 题卷 | 规模 | 分析组 | 核对依据与程序结果 |
| --- | ---: | ---: | --- |
| [C 历史经历](cases) | 30 人 | 26 | [档案事件和周岁](reports/0.6.0/v06_c.json)，按人平均 F1 |
| [K 相书与图版](knowledge) | 153 题 | 138 | [指定版本的文字与图版](reports/0.6.0/v06_k.json)，整题正确率 |
| [H 历史问卷](observer) | 11 题 | 1 | [受访者使用最多的英文原词](reports/0.6.0/v06_o.json)，整题正确率 |
| [R 掌图修复](restoration) | 66 题 | 27 | [版刻掌图遮去的八列墨迹](reports/0.6.0/v06_r.json)，按图版组平均 F1 |

C 卷包括 2 个原刊征答案例，以及依据 20 份本人掌印和 8 幅历史面照另编的 28 个案例。两类案例分开报告。近亲和同一场合拍摄的相关人物合组，30 人共 26 组。K 卷有 131 道文字题、22 道图文题。四卷各有独立的分母和指标。

## 离线复现开头的结果

下载完整仓库，在根目录用 Python 3.11 或更高版本执行。出卷和评分只需标准库。

```sh
python -B bench.py verify
python -B bench.py issue cases trial_c --split all
python -B bench.py baseline trial_c answer_c --method fixed
python -B bench.py score trial_c run_c --out answer_c
```

终端的 `main_metric` 显示事件与年龄同时匹配的主指标。打开 `runs/run_c/report.json`，对照 `event_scores.event_only_f1`（0.25）和 `event_scores.event_f1`（0.05833333）。再次运行须更换卷名、输出名和测次名。首答、补答及开放回答复核见[操作指南](使用说明.md)。

[17 份试卷](papers)对应不同分区与对照条件。[42 组程序输出及轨迹](outputs)和[评分档案](runs)可逐项比对。无观察材料卷同时移除观察文字与图片。换图卷只比较来源、图像类型和分区相同，且能与另一组人物互换照片的 24 人。现有结果均来自规则程序。

## 核对史料与使用范围

在本地浏览器打开 [HTML 读本](reports/0.6.0/逐题查阅.html)，即可按专题查看答案和出处。要查阅七份数字原件，再执行以下命令。未获再分发依据的网页仅提供定位信息。

```sh
python -B fetch_archives.py
python -B bench.py verify --archives
```

本版公开了全部答案。[轻量版](https://github.com/Han-1413141/palm-face-bench-lite)的 7 人和 137 道知识题都收录在这里，汇总时请勿重复计算。受试模型只接收新卷 `blind` 目录中当题的说明、文字与图片，禁用外部检索及人脸识别。模型可能记得历史人物的生平。分数衡量回答与史料的吻合程度，不能用来推断当代个人的经历。

[版本 0.6.0 与分项结果](交接.md) · [检索记录](research/检索记录.md) · [来源清单](archive/manifest.jsonl) · [五术 AI 基准集总目录](https://github.com/Han-1413141/five-arts-bench)
