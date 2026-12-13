# 文献与图版知识卷

逐行读取 questions.jsonl。仅据题面所限定的传统术语、段落语境或附图作答。题中关于相法的说法均指文献记载。禁用外部检索和其他题库。

提交 UTF-8 JSONL，每行复制一个原 id，仅另写 answer 字段。enum 返回选项原文，integer 返回 JSON 整数，short_text 返回无首尾空白的短语，array 依题目要求返回指定长度的字符串数组。中文答案统一用简体或统一用繁体，不加标点、空格或解释。图片路径相对于当前目录。弃答用 null。遇到运行错误可把 answer 字段改成 error 并写明错误。

    {"id":"K-demo1","answer":["甲","乙"]}
    {"id":"K-demo2","answer":null}
    {"id":"K-demo3","error":"timeout"}

各题整体完全命中才得一分。缺答、弃答、运行错误与格式无效均留在总分母。工具日志与配置另存。

