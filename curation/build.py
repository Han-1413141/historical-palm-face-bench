"""python -B -m curation.build  从本地原件和人工编目重建各库。"""
from curation.shenxiang import shenxiang
from curation.real_cases import real_cases
from curation.expressions import observation_study
from curation.figures import diagrams
from curation.kyoto import kyoto
from curation.renlun import renlun
from curation.debate import debate
from curation.restore import restore
from curation.scholarship import collected,taiqing
from curation.reading import reading,ice
from curation.library import finish
from support import ROOT,TRACKS,write_lines

def main():
    from work.guard import enough
    enough(32*1024**2)
    sets = {track:{} for track in TRACKS}
    def add(track,code,question,observations,fmt,answer,metadata,variants=(),images=()):
        if code in sets[track]:
            raise ValueError("题号重复 " + code)
        prompt = dict(id=code, question=question, observations=observations, format=fmt)
        if images:
            prompt["images"] = list(images)
        key = dict(id=code, answer=answer, variants=list(variants))
        sets[track][code] = (prompt,key,dict(id=code,**metadata))
    for fn in (real_cases,observation_study,restore,collected,taiqing,reading,ice,diagrams,kyoto,renlun,debate,shenxiang):
        fn(add)
    # 在覆盖现有题库前检查新编目的来源和整组分区。
    inputs = {}
    group_splits = {}
    for track, records in sets.items():
        for key, (_, _, meta) in records.items():
            split = meta["split"]
            for field in ("unit","family"):
                group = (track,field,meta[field])
                if group_splits.setdefault(group,split)!=split:
                    raise ValueError(f"{key} 的 {field} 跨分区 {meta[field]}")
            for ref in meta["refs"]:
                if ref["role"] not in ("input","basis"):
                    continue
                source = ref["source_id"]
                if inputs.setdefault(source,(track,split))!=(track,split):
                    raise ValueError(f"{key} 材料跨卷或跨分区 {source}")
    finish()
    for track,records in sets.items():
        for i,name in enumerate(["items","answers","evidence"]):
            write_lines(ROOT/track/(name+".jsonl"),[records[k][i] for k in sorted(records)])
        print(track,len(records),"items",len({row[2]["unit"] for row in records.values()}),"units")

if __name__=="__main__":
    main()

