"""每个刺激只评调查中原词众数是否命中。报告绝不把表情当作被摄者状态。"""
from support import common_report,group_summary

def evaluate(items):
    for r in items:
        r["correct"]=int(r["status"]=="answered" and r["answer"]==r["gold"])
    report=common_report(items)
    report["metric"]="modal_word_exact"
    report["interpretation"]="同组多个观测点。回答者、图版人物均可能重复，只计实验组。"
    report["by_medium"]=group_summary(items,"medium")
    return report

