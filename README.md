# 相 · 历史掌印、面部照片与相书

Xiang Historical Bench 0.6.0 是一套能离线出卷、核分、复查原件的中文研究基准。主任务给一位历史当事人的手部实照、本人掌印或面部照片。受试者从图像出发，写出拍照或留印前已经发生的个人经历和大致周岁。答案最多四项，可以弃答。原刊确实征答过的案例与根据历史档案另编的案例分别报告。

**这是包含答案的公开研究版。** 可以用于复现和分析。公开人物和题图有记忆风险，公开分区不能作为未曝光的保密测试集。给受试模型时，请只提供新生成的 blind 目录中相应单题、图片和说明，不提供本仓库、外部检索或人脸识别工具。

[看八个实例](样卷/说明.md) · [逐题查阅](reports/0.6.0/逐题查阅.html) · [评分与复现](使用说明.md) · [数据卡](DATA_CARD.md) · [来源与许可](NOTICE.md) · [原件下载](https://github.com/Han-1413141/xiang-historical-bench/releases/tag/v0.6.0)

## 四个分开的任务

| 题库 | 有效题数 | 分析组 | 测量目标 |
|---|---:|---:|---|
| [C 真实经历](cases) | 30 人 | 26 | 生活事件和周岁同时命中，取每人 F1 的平均值 |
| [K 专业知识](knowledge) | 153 | 138 | 依据指定版本辨析、推理、应用、读图和释义 |
| [H 历史问卷](observer) | 11 | 1 | 复现受访者使用最多的词 |
| [R 掌图修复](restoration) | 66 | 27 | 恢复版刻图的遮挡区，核对底本墨迹 |

C 收录两位有原问和揭晓的手部摄影案主，另有 20 位署名掌印和 8 位历史照片的当事人。按人物、家族及相关拍摄组去重，120 个事件目标只在案内计分。K 含面相、痣相、骨相、神色和手相，131 道文字题、22 道图文题。四库不合计分数。没有根据当代真人照片判断个人情况，历史资料的吻合度无法直接回答相术是否有效。

## 从一道实际题开始

[第一案](样卷/第01案.md) 取自 1893 年公开匿名征答。当事人给出双手正反面。问的是已经有过的经历，实际核分时还要答出年龄。

![原刊双手正反面](cases/assets/h01.png)

W. T. Stead 编，Borderland 第一卷第一期，IAPSOP 数字本，按 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) 提取原书图版。其他来源适用各自的许可，详见[署名表](SOURCES.md)。

## 开始使用

下载并解压完整仓库。使用 Python 3.11 或以上版本。常规出卷与评分只用标准库。可在本地打开 [HTML 读本](reports/0.6.0/逐题查阅.html) 按专题筛选、展开真值和来源。GitHub 代码预览页不执行其中的脚本。

~~~console
python -B bench.py verify
python -B bench.py issue cases trial_c --split holdout
python -B bench.py baseline trial_c answer_c --method fixed
python -B bench.py score trial_c run_c --out answer_c
python -B -m unittest discover -s tests -v
~~~

每次试跑更换卷名、输出名和运行名。正式回收可使用 --responses、--trace、--exchange、--config 和 --stderr。首试、补测和开放回答复核各自独立留痕。详见[使用说明](使用说明.md)。

需要完整核对数字原件时，运行下列命令，分块取回 [Release](https://github.com/Han-1413141/xiang-historical-bench/releases/tag/v0.6.0) 的七份大文件。未获再分发依据的站点快照不打包。可按稳定版本、页码或画布定位。原始出处、日期、许可、哈希及仅在本地查阅的内容都有单独标识。

~~~console
python -B fetch_archives.py
python -B bench.py verify --archives
~~~

## 现有结果

[实测程序对照](reports/0.6.0/v06_c.json) 覆盖原图、去图、换序和同层调图。固定四项常见猜测命中 7/120，按人 F1 为 0.058333。均匀抽取命中 3/120，按人 F1 为 0.025000。两种程序均不读图，均未整案答对。全弃答得零。6 人缺少同层不同组搭档，调图对照只比较其余 24 人。

[知识对照](reports/0.6.0/v06_k.json) 里，首项程序为 3/153，选项轮换后为 4/153。另见[问卷对照](reports/0.6.0/v06_o.json)和[掌图修复对照](reports/0.6.0/v06_r.json)。这里只有程序对照，没有受试模型或人类的参测成绩。

本版保留 [17 份试卷](papers)、[42 组输出及轨迹](outputs)、[对应计分档案](runs)、[逐轮检索](research/检索记录.md)、[来源表](archive/manifest.jsonl)和[版本说明](交接.md)。其中 14 份主卷及对照卷各按所属题库运行相应程序，另有 3 份留出卷。退役试编资料和未核实候选不计入有效题量。
