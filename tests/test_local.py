"""仅本地执行的测试夹具。通过标准库构造原始字节，不产生参评者记录。"""
import contextlib
import importlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bench
import support
from support import (ROOT, TRACKS, by_id, bank, read_json, rows, json_text, file_hash,
                     split_response, validate_row_types)
from restoration import codec
from restoration.score import grade


def wire(*records):
    return b"".join((json_text(r).encode("utf8") if isinstance(r,dict) else r)+b"\n" for r in records)


class FormatTests(unittest.TestCase):
    def test_raw_and_invalid(self):
        prompts={k:{"format":{"type":"integer_or_none","min":0,"max":110}} for k in "abcdefghi"}
        replies=wire({"id":"a","answer":23},{"id":"a","answer":24},{"id":"b","answer":True},
                     {"id":"c","answer":24.0},{"id":"d","answer":None},{"id":"e","error":"timeout"},
                     {"id":"f","answer":"未发生"},{"id":"g","answer":100,"note":"reject"},
                     {"id":"h","answer":0},b'{"id":"i","answer":2,"answer":0}',b'\xff',
                     b'{"answer":1e999}',b'{"id":"o","answer":4}',b'x'*(1024*1024+1))
        outcomes, issues=split_response(replies,prompts)
        self.assertEqual([r["status"] for r in outcomes.values()],
                         ["invalid","invalid","invalid","abstain","error","answered","invalid","answered","missing"])
        self.assertEqual(outcomes["f"]["answer"],"未发生")
        self.assertGreaterEqual({i["error"] for i in issues},
                                {"unknown_or_missing_id","duplicate_id","bad_json","oversize_line","invalid_answer"})
        self.assertEqual(sum(i.get("error")=="bad_json" for i in issues),3)

    def test_unicode_whitespace_and_limits(self):
        fmt={"type":"short_text","limit":3}
        for bad in ("", "甲 ", "\t乙", "甲乙丙丁", 3, True, ["甲"]):
            self.assertFalse(validate_row_types({"answer":bad},fmt))
        with self.assertRaises(UnicodeError):
            support.parse(b'{"a":"\\ud800"}')
        for invalid in (b'{"a":NaN}',b'{"a":Infinity}',b'{"a":1,"a":1}'):
            with self.assertRaises(ValueError):
                support.parse(invalid)
        with self.assertRaises(ValueError):
            support.path_for("runs","../test")

    def test_ink(self):
        for bad in ("0","-1","56-57","3-3","3,4","1-3,3-6","5,2","3.4","５","3 ","",3):
            self.assertFalse(codec.valid([bad]*8))
        self.assertFalse(codec.valid(["."]*7))
        expected=["1,3-5"]*8
        self.assertEqual(grade(expected,expected)["ink_f1"],1)
        self.assertEqual(grade(expected,["."]*8)["ink_f1"],0)
        self.assertEqual(grade(expected,None)["distance_px"],56)
        self.assertEqual(grade(["1"]*8,["2"]*8)["distance_px"],1)
        self.assertLess(grade(expected,["1-56"]*8)["ink_f1"],0.15)

    def test_gold_is_only_a_fixture(self):
        for track in TRACKS:
            with self.subTest(track=track):
                items,answers,metadata=bank(track)
                evaluate=importlib.import_module(track+".score").evaluate
                gold=[dict(metadata[k],gold=answers[k]["answer"],variants=answers[k]["variants"],
                           answer=answers[k]["answer"],status="answered") for k in items]
                self.assertEqual(evaluate(gold)["overall"]["correct"],len(items))
                for row in gold:
                    row.update(status="abstain",answer=None)
                abstained=evaluate(gold)
                self.assertEqual(abstained["overall"]["correct"],0)
                self.assertIsNone(abstained["overall"]["accuracy_answered"])
                if track=="restoration":
                    self.assertEqual(abstained["pixels"]["unit_f1_macro"],0)
                if track=="knowledge":
                    for r in gold:
                        if r["variants"]:
                            r.update(status="answered",answer=r["variants"][0])
                    self.assertEqual(evaluate(gold)["overall"]["correct"],sum(bool(r["variants"]) for r in gold))


class ScoreSummaryTests(unittest.TestCase):
    def test_main_metric_uses_track_field(self):
        report = {"event_scores":{"event_f1":0.5}, "pixels":{"unit_f1_macro":0.75},
                  "overall":{"accuracy_all":0, "accuracy_answered":1, "unit_macro":0.25}}
        for track, name, value in (("cases", "event_scores.event_f1", 0.5),
                                   ("restoration", "pixels.unit_f1_macro", 0.75),
                                   ("knowledge", "overall.accuracy_all", 0),
                                   ("observer", "overall.accuracy_all", 0)):
            with self.subTest(track=track):
                self.assertEqual(bench.main_metric(track, report), {"name":name, "value":value})

    def test_main_metric_missing_or_invalid(self):
        reports = [{}, {"event_scores":None}, {"event_scores":{}},
                   *({"event_scores":{"event_f1":value}} for value in
                     (None, True, "0.5", -0.1, 1.1, float("nan"), float("inf")))]
        for report in reports:
            with self.subTest(report=report):
                report["overall"] = {"accuracy_all":1}
                self.assertEqual(bench.main_metric("cases", report),
                                 {"name":"event_scores.event_f1", "value":None})


class SubgroupTests(unittest.TestCase):
    def test_complete_contests_only(self):
        from practice.score import contest_summary
        # 测试夹具只验证统计逻辑，使用两人、一组三人的假名单。
        def example(year, size, gold, answer):
            return dict(unit=f"US-election-{year}", contest_size=size, family="fixture",
                        gold=gold, answer=answer, correct=int(answer==gold),
                        status="answered" if answer is not None else "abstain",
                        dispute=year==1876, publication_month=f"{year}-09")
        pair = [example(1876,2,"否","否"), example(1876,2,"是","是")]
        partial = [example(1880,3,"是",None), example(1880,3,"否","否")]
        report = contest_summary(pair+partial)
        self.assertEqual(report["all"]["all_correct_count"],1)
        self.assertEqual(report["all"]["contests"],1)
        self.assertEqual(report["all"]["single_random_choice_exact_mean"],0.5)
        self.assertEqual(report["all"]["independent_coin_exact_mean"],0.25)
        self.assertEqual(report["partial_excluded"]["US-election-1880"]["present"],2)
        self.assertIsNone(report["without_1876"]["all_correct_mean"])
        report = contest_summary(pair+partial+[example(1880,3,"否","是")])
        self.assertEqual(report["all"]["one_selected_count"],1)
        self.assertEqual(report["all"]["all_correct_mean"],0.5)
        self.assertEqual(report["without_contested_votes"]["all_correct_mean"],0)

    def test_only_public_material_for_control(self):
        from knowledge.baseline import predict as extract
        from practice.baseline import predict as first
        q = {"observations":["先记‘青’，后记「赤」。"],
             "format":{"type":"array","length":2,"limit":1}}
        self.assertEqual(extract(q,"literal",5),["青","赤"])
        q["format"]={"type":"enum","values":["赤","青"]}
        self.assertEqual(first(q,"first",1),"赤")
        self.assertIsNone(extract(q,"literal",5))
        q["observations"]=["‘青’"]
        self.assertEqual(extract(q,"literal",5),"青")
        q["observations"]=[]
        self.assertIsNone(extract(q,"literal",5))


class TrueCases(unittest.TestCase):
    def test_ages_and_matching(self):
        from curation.real_cases import interval
        from cases.score import matching,match_case
        self.assertEqual(interval("1835-11-30","1870-02-02"),(34,34))
        self.assertEqual(interval("1849-07-05","1871-07"),(21,22))
        m=[{"event":"分居","aliases":["与配偶分居"],"low":24,"high":25}]
        p=[{"age":23,"event":"与配偶分居"},{"age":24,"event":"分居"},{"age":24,"event":"离婚"}]
        self.assertEqual(matching(p,m,2),((1,0,0),))
        self.assertEqual(matching([p[-1]],m,None),())
        self.assertEqual(matching([{"age":25,"event":"可能分居或离婚"}],m,None),())
        item=dict(answer=p,status="answered",milestones=m)
        match_case(item)
        self.assertEqual(item["event_f1"],.5)
        self.assertFalse(item["correct"])
        self.assertEqual(len(item["unmatched"]),2)
        item["answer"]=[{"age":27,"event":"分居"}]
        match_case(item)
        self.assertTrue(item["correct"])
        self.assertEqual(item["exact_age_f1"],0)
        item["answer"][0]["age"]=28
        match_case(item)
        self.assertFalse(item["correct"])
        self.assertEqual(item["wide_age_f1"],1)

    def test_same_event_two_distinct_years(self):
        from cases.score import match_case, matching
        node = {"event":"转学", "aliases":["换学校"], "low":10, "high":10,
                "repeats":[{"low":17, "high":18}]}
        self.assertFalse(matching([{"event":"转学", "age":14}], [node], 2))
        row = dict(status="answered", milestones=[node], answer=[
            {"event":"转学", "age":11}, {"event":"换学校", "age":17},
            {"event":"转学", "age":14}, {"event":"复学", "age":18}
        ])
        match_case(row)
        self.assertEqual((row["hits"],row["targets"]),(1,1))
        self.assertEqual(row["matches"][0]["occurrence"],1)
        self.assertEqual([r["reason"] for r in row["unmatched_details"]],
                         ["target_already_used", "age_outside_window", "phrase_not_registered"])

    def test_event_retry_and_crossed_groups(self):
        from cases.score import match_case, paired_specificity
        def response(name, event, age, attempt):
            row = dict(id=name, item=name, material_id=name, origin="夹具", split="dev",
                       medium="照片", unit=name, family="一个来源", status="answered",
                       milestones=[{"event":event, "low":age, "high":age, "aliases":[]}],
                       answer=[{"event":attempt, "age":age}])
            match_case(row)
            return row
        a = response("q1", "转学", 13, "转学")
        b = response("q2", "休学", 14, "休学")
        self.assertEqual(paired_specificity([a,b])["strata"][0]["mean_difference"],1)
        wrong = response("q1", "转学", 13, "休学")
        self.assertEqual(paired_specificity([wrong,b])["strata"][0]["mean_difference"],0)
        self.assertFalse(paired_specificity([a])["available"])
        record=bench.retry_delta({"q1":wrong,"q2":b}, [b, a])
        self.assertEqual(record["life_events"]["delta"]["event_f1"],0.5)
        self.assertEqual(record["life_events"]["improved"],1)

    def test_unmatched_review_boundaries(self):
        from cases.review import validate
        example = {"ref":"a.1", "outcome":"同义表达", "source":"src/check", "locator":"首段",
                   "accessed":"2026-12-13", "note":"测试夹具"}
        expected = {"a.1":{"records":[{"source_id":"src/check"}]}}
        validate([example], expected)
        for invalid in ([], [example,example], [dict(example, source="")], [dict(example, ref="a.2")]):
            with self.assertRaises(ValueError):
                validate(invalid, expected)

    def test_blind_image_headers(self):
        from cases.picture import jpeg_dimensions, png_dimensions
        jpeg = (ROOT/"cases/assets/f01b.jpg").read_bytes()
        self.assertEqual(jpeg_dimensions(io.BytesIO(jpeg)), [451,640])
        comment = bytes.fromhex("ff fe 00 06") + b"name"
        with self.assertRaises(ValueError):
            jpeg_dimensions(io.BytesIO(jpeg[:2]+comment+jpeg[2:]))
        png = (ROOT/"cases/assets/h01.png").read_bytes()
        with self.assertRaises(ValueError):
            png_dimensions(io.BytesIO(png[:-1]))
        with self.assertRaises(ValueError):
            png_dimensions(io.BytesIO(png[:12]+b"tEXt"+png[16:]))

    def test_event_schema(self):
        from support import validate_row_types
        from curation.real_cases import RULE
        def ok(a):
            return validate_row_types(dict(answer=a),RULE)
        example={"age":22,"event":"开店"}
        self.assertTrue(ok([example]))
        for bad in ([],[dict(example,age=True)],[dict(example,other=5)], [example]*5,
                    [dict(example,event="")],[dict(example,age=123)]):
            self.assertFalse(ok(bad))

    def test_swap(self):
        _,_,meta=bank("cases")
        ids=list(meta)
        assignment=bench.swap_partners(ids,meta,10)
        self.assertTrue(assignment)
        self.assertEqual(set(assignment),set(assignment.values()))
        self.assertEqual(assignment,bench.swap_partners(list(reversed(ids)),meta,10))
        for a,b in assignment.items():
            self.assertNotEqual(meta[a]["unit"],meta[b]["unit"])
            for k in ("medium","split","family","control_stratum"):
                self.assertEqual(meta[a][k],meta[b][k])


class LocalWorkflow(unittest.TestCase):
    """卷面取现有试题的子集，所有假输出放到项目临时区，绝不写入 runs。"""
    def setUp(self):
        (ROOT/"tmp").mkdir(exist_ok=True)
        region=tempfile.TemporaryDirectory(dir=ROOT/"tmp",prefix="fixture_")
        self.addCleanup(region.cleanup)
        self.temp=Path(region.name)
        def path(folder,name):
            return self.temp/folder/name
        proxy=patch.object(bench,"path_for",path)
        proxy.start()
        self.addCleanup(proxy.stop)

    def cli(self,*words):
        self.stdout = io.StringIO()
        with patch.object(sys,"argv",["testbench",*map(str,words)]),contextlib.redirect_stdout(self.stdout):
            return bench.main()

    def make(self,name,args=()):
        self.cli("issue","knowledge",name,"--task","interpretation","--seed","4","--id-seed","5",
                 "--choices-seed","6",*args)
        return bench.read_paper(name)

    def test_control_order_and_seal(self):
        paper,key,base=self.make("base")
        _,_,blank=self.make("blank",["--control","blank"])
        _,_,rotate=self.make("rotate",["--rotate","1"])
        _,_,shuffle=self.make("shuffle",["--seed","27"])
        self.assertEqual(set(base),set(blank))
        self.assertEqual(shuffle,base)
        self.assertNotEqual(list(shuffle),list(base))
        for name,b in base.items():
            self.assertEqual(blank[name],dict(b,observations=[]))
            if b["format"]["type"]=="enum":
                v=b["format"]["values"]
                self.assertEqual(rotate[name]["format"]["values"],v[1:]+v[:1])
            self.assertNotIn("source_id",json_text(b))
        with self.assertRaises(ValueError):
            self.make("base")
        (paper/"blind"/"instructions.md").write_text("fixture",encoding="utf8")
        with self.assertRaises(ValueError):
            bench.read_paper("base")

    def test_retry_and_verbatim_trace(self):
        _,key,questions=self.make("trial")
        a,b,c,d,*more=questions
        raw=self.temp/"raw"
        trace=self.temp/"trace"
        trace.write_bytes(b'{"tool_calls":[]}\r\n\xfe')
        raw.write_bytes(wire({"id":a,"answer":None},{"id":b,"error":"timeout"},{"id":c,"answer":False},
                             b"\xff",*({"id":i,"answer":key["index"][i]["key"]["answer"]} for i in more)))
        code=self.cli("score","trial","initial","--responses",raw,"--trace",trace,
                      "--exchange",trace,"--config",trace,"--stderr",trace)
        self.assertEqual(code,2)
        run,manifest=bench.verified_run("initial")
        report=read_json(run/"report.json")
        self.assertNotIn("main_metric",report)
        self.assertEqual(json.loads(self.stdout.getvalue()), {
            **report["overall"], "track":"knowledge", "report":str(run/"report.json"), "valid_protocol":False,
            "main_metric":{"name":"overall.accuracy_all", "value":report["overall"]["accuracy_all"]}})
        self.assertEqual((run/"raw/responses.jsonl").read_bytes(),raw.read_bytes())
        for n in ("trace.jsonl","exchange.bin","config.json","stderr.bin"):
            self.assertEqual((run/"raw"/n).read_bytes(),trace.read_bytes())
        sealed=file_hash(run/"manifest.json")
        self.cli("retry-input","trial","initial","failed")
        retry=by_id(rows(self.temp/"retries/failed/questions.jsonl"))
        self.assertEqual(set(retry),{b,c,d})
        raw.write_bytes(wire(*({"id":i,"answer":key["index"][i]["key"]["answer"]} for i in retry)))
        self.assertEqual(self.cli("score","trial","later","--responses",raw,"--retry-of","initial",
                                  "--retry-scope","unresolved"),0)
        report=read_json(self.temp/"runs/later/report.json")
        self.assertEqual(report["overall"]["n"],3)
        self.assertEqual(report["paired_retry"]["status_transitions"],
                         {"missing->correct":1,"invalid->correct":1,"error->correct":1})
        self.assertEqual(sealed,file_hash(run/"manifest.json"))
        self.assertEqual(bench.verified_run("initial")[1],manifest)

    def test_baseline_tampering(self):
        self.make("regular")
        self.cli("baseline","regular","control")
        (self.temp/"outputs/control/responses.jsonl").write_bytes(b"")
        with self.assertRaises(ValueError):
            self.cli("score","regular","fake","--out","control")


if __name__=="__main__":
    unittest.main()

