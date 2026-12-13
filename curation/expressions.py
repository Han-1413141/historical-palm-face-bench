"""剑桥原调查的群体回答。输入限中性笔录；按一次研究归组。"""
from curation.library import register,reference

PROJECT="https://www.darwinproject.ac.uk/commentary/human-nature/expression-emotions/emotion-experiment"
PUBLISHED=PROJECT+"/results-darwin-online-emotions"
ENTRY="图中人的外观已转写如下。原问卷让英语读者写下这张图传达的情绪。该图收到次数最多的英文原词或原短语是什么？"
RULE={"type":"short_text","limit":42}
# 编号、图档号、观察笔录、原词、该词票数、原图表分母。编号只在主持端出现。
DATA=[
    (1,"1.png", "正面。两边面颊向上鼓起，眼裂变窄，眼尾有折纹。嘴唇分开，两边嘴角向上。","happy",4209,18392),
    (2,"DAR.LIB.T.160.OUTSIZE_56.png", "正面。额上有横向纹路，眉毛抬高。双眼张大，嘴呈小圆口。","surprise",8566,18392),
    (3,"DAR.LIB.T.160.OUTSIZE_61.png","双眼圆睁，眉弓上抬。两处眼白清楚，嘴上下张开，口角向外。","fearful",3476,18392),
    (4,"DAR.LIB.T.160.OUTSIZE_45.png","眉头内侧向上聚拢，眉心皱起。颊上可见深沟，嘴闭着，两边嘴角明显向下。","sad",7924,18392),
    (5,"DAR.LIB.T.160.OUTSIZE_65.png","眉间向下收紧，有多道近竖直的沟纹。眼睛睁开，嘴张得很大，唇角向下向外拉。","angry",1638,18392),
    (6,"DAR.LIB.T.160.OUTSIZE_49.png","眉毛内端高低不齐，眉心有褶皱。一侧眼裂较小，视线略偏，嘴唇微开，下唇前突。","confused",1964,18392),
    (7,"DAR.LIB.T.160.OUTSIZE_48.png","两边不对称。画面左侧眼裂较窄，面颊隆起，左边嘴角明显上翘，另一边嘴角较低。","happy",3672,18391),
    (8,"DAR.LIB.T.160.OUTSIZE_19.png","眉头向上、向中间聚起，额中央和眉间出现折纹，眼裂收窄。双唇闭合，嘴角下垂。","sad",1900,18390),
    (9,"9.png","脸近正面，头略偏。双眼看向一侧，一边眉毛较高，额上出现斜褶。嘴唇合拢。","bored",1550,18390),
    (10,"10.png","头往后仰，眼睛上方的皮肤拉高，双眼张开。下颌下垂，嘴张成较大的圆口。","horror",1506,18390),
    (11,"DAR.LIB.T.160.OUTSIZE_16.png","脸朝前，眉头略低，双目平视，上眼皮下垂一些。嘴唇合拢，口角两旁可见向下的纹路。","bored",3531,18390)
]


def observation_study(add):
    def src(key,title,url,number):
        register(key,title,url,"University of Cambridge，Darwin Correspondence Project",
                 "只记录题图的中性形态笔录和公开统计事实，不再分发实验网站的图片、代码或图表。",
                 PROJECT,kind="survey_material",accession=number)
    src("deweb.html","Emotion Experiment",PROJECT,"Darwin Correspondence Project / Emotion Experiment")
    src("dresults.html","Results of the Darwin Online Emotions Experiment",PUBLISHED,
        "Darwin Correspondence Project / Results")
    src("cam_object.js","原实验的公开题图次序及文件名",
        "https://www.darwinproject.ac.uk/sites/all/modules/darwin_emotion/darwin_emotion.js",
        "Darwin Correspondence Project / image_url")
    for ix,name,description,word,count,total in DATA:
        key=f"cam{ix}.png"
        graph=f"graphs{ix}.jpg"
        src(key,"Duchenne 历史图版在在线问卷的题图",PROJECT,f"Cambridge / {name}")
        src(graph,"公开频数表，逐词前二十位",PUBLISHED,f"Photograph {ix}")
        refs=[reference("deweb.html","Which emotion do you think the image conveys? 及开放填词说明","protocol"),
              reference("cam_object.js",f"第 {ix} 个 image_url 对应 {name}","crosscheck"),
              reference(key,"原题图，440×590。笔录只含面部局部外观，去掉他人、装置与题名。","input"),
              reference("dresults.html","试验结束后的统计口径。相近词保留为不同回答。","protocol"),
              reference(graph,f"Photograph {ix}，右侧图例首项与深蓝色扇区、下方总回答数","outcome")]
        add("observer",f"H{3000+ix}",ENTRY,[description],RULE,word,{
            "family":"Cambridge Darwin 在线表情调查","unit":"DCP-online","entity":"同次调查面板",
            "task":"observer_choice","split":"holdout","level":"公开逐图频数","medium":"匿名图像笔录",
            "tags":["面相","神色","神态"],"origin":"据原调查新编","refs":refs,"responses":total,
            "top_votes":count,"stimulus":ix,"truth":word,"outcome_type":"人类选择复现",
            "cutoff":"原调查显示当幅刺激图、尚未输入答案时。隐去图号、原图题、词语建议、他人回答和汇总页。",
            "reason":"取最高频单一英文词形。other 为低频词合计，不能与单词比较。个体未必给出同一描述。"
                     "19 世纪原图标题、1868 年手稿回答和现代线上频次是不同变量。",
            "temporal_basis":"题图先于线上提交，几何和外观为事后据原图转写。无逐人作答时间。",
            "independence":"全调查只计一组。11 幅刺激中有同一模特及相同答卷群，不能按票数或照片数计独立受试者。"
        })

