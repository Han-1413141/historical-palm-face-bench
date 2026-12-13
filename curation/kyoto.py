"""文化四年和刻本的图签、注文、书目与后印记录。"""
from curation.figures import plate
from curation.library import register, reference
from curation.scholarship import entry

FAMILY="京都文化四年刊相书及同版后印"
CAT="https://wellcomecollection.org/works/"
BIB="只用馆藏与版本事实，登记取回地址、时间及校验和。不随题面提供网页。"
CC="https://creativecommons.org/licenses/by/4.0/"


def kyoto(add):
    for key,code,desc in [("ud65umr8","12","文化四年京都刊本"),("st8g4693","13","同版后印残本")]:
        register("wc_"+key+".json",f"MS Japanese {code} 《神相全編正義》，{desc}",
                 CAT+key,"Wellcome Collection, London",BIB,CAT+key,
                 "catalog_metadata",accession="MS Japanese "+code)
    for key,ncid,publisher in [("cinii1807.html","BA74419426","梅村伊兵衛等"),
                                ("ciniimeiji.html","BB02159236","中川仁三郎")]:
        url="https://ci.nii.ac.jp/ncid/"+ncid
        register(key,"神相全編正義 3巻，"+publisher,url,"日本国立情報学研究所 CiNii Books",BIB,
                 url,"catalog_metadata",accession="NCID "+ncid)
    for code,location in [("L0025711","下册末，相书目录"),("L0025712","鼻形图及附注")]:
        register(code+"a.jpg","文化四年和刻本《神相全編正義》 · "+location,
                 CAT+"ud65umr8","Wellcome Collection, London / MS Japanese 12",
                 "CC BY 4.0，Wellcome 馆录 items 中对应图片明确标注。服务端整幅顺转 180°，宽 760 像素。",
                 CC,"published_scan",True,"MS Japanese 12 / "+code,
                 iiif="https://iiif.wellcomecollection.org/image/"+code+"/info.json",
                 rights_statement="src/wc_ud65umr8.json",iiif_rotation=180)
    issue=reference("wc_ud65umr8.json","description 末册附刊者相书目录，items 及 identifiers 所列图号和许可","context")
    plate(add,"K4301","JAPAN12-附目","图像史 版本 书目","推理",
          "上栏列出的各书，剔除明确标作未刻的书后，余下合计多少册？填整数。",
          ["只计图上从右至左完整的九格。“同正义”另列一格。按册数求和，未标的项目只按书目现状计入。"],
          16,[("j1","相书目录上栏，右起第一至第九格，界线以上")],
          "上栏第一至五格依次三、三、二、三、五册。其余四格明书未刻。合计十六册，不能据此断定存世册数。",
          more=[issue],series="kyoto")
    plate(add,"K4302","JAPAN12-鼻形","图像史 面相 鼻相","图文定位",
          "在四幅图中找到鼻梁连续起伏的那一栏。按该栏的三曲、三弯次序写出各自所称的两个字。",
          ["区分图签、正文和栏外眉批。只看图下把形状和名称相连的两句。"],
          ["伏吟","反吟"],[("j2","鼻形图最左栏，图下右行前二句")],
          "图下先说三弯，再说三曲。题目次序相反，取三曲配伏吟、三弯配反吟。",
          more=[issue],series="kyoto")
    entry(add,"K4303","JAPAN12-附目","图像史 版本 辨伪","辨析",
          "分别写出原版刊行年号、后印本的印刷年号、这部残本缺的卷次。用两个年号名和“上卷”等形式。",
          ["甲为京都梅村伊兵卫等刊的三册本，有卷末相书目录，原版刊于 1807 年。",
           "乙由东京中川仁三郎沿用同一套版木印行。馆目年代栏仍列 1807。此部存中、下册，原刊记已缺。",
           "乙的印期据同一书坊本的题录，只判至年号，不推算印刷的具体年份。"],
          ["文化","明治","上卷"],
          [reference("wc_ud65umr8.json","production 与 description，京都原刊三册","basis"),
           reference("wc_st8g4693.json","production 与 description，旧板后印、缺首卷与原刊记","basis"),
           reference("cinii1807.html","出版者与出版年，文化四年梅村伊兵衛等四肆","basis"),
           reference("ciniimeiji.html","出版年、刊记及册数，明治年間中川仁三郎","basis")],
          "原版为文化四年。馆方说明写明东京中川氏明治间用旧版印行，另部同书坊本的著录与之相符。日本书目所记三册完本不能代替馆藏残本。",
          family=FAMILY,split="holdout",variants=[["文化","明治","卷上"]],
          bounds="目录线索只定年号。原刻、旧版后印和残存册数分栏记录。两机构所记物件不作同一册。",level="两馆书目互校")

