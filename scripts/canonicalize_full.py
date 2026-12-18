"""Concept mapping for the 91 Codex memes (run once): new concepts, aliases, BROADER relations (pending), mapped files.

    python3 -I scripts/canonicalize_full.py /path/to/repo
"""

import csv, json, glob, sys
from pathlib import Path
ROOT = Path(sys.argv[1])

# ---- new concepts: (id, type, name, aliases, definition)
NEW = [
 ("S028","Situation","要去上學","星期一要上學|上學","必須去上學、上課"),
 ("S029","Situation","要放假了","週五下班|快下班|放假","即將下班、放假或週末"),
 ("S030","Situation","金錢問題","錢|花錢","與金錢、消費、投資相關的處境"),
 ("S031","Situation","忍不住花錢","課金|犒賞自己|剁手","想買或又買了東西，花了不該花的錢"),
 ("S032","Situation","花錢卻不值得","抽卡沒中|付費體驗差|退錢","付了錢卻沒得到預期的結果"),
 ("S033","Situation","手頭沒錢","沒錢|缺錢|預算不夠","手上沒有錢或預算不夠"),
 ("S034","Situation","投資虧損","股市大跌|賠錢|跌爛了","股票等投資下跌或賠錢"),
 ("S035","Situation","說完想說的話","報告完畢|講完了","剛分享或說明完一段內容"),
 ("S036","Situation","感情與曖昧","戀愛|喜歡的人","與戀愛、曖昧對象或伴侶相關的處境"),
 ("S037","Situation","感情不順","感情受挫","戀愛或伴侶關係出現問題"),
 ("S038","Situation","剛分手","被分手|失戀","剛結束一段感情"),
 ("S039","Situation","和對方鬧不愉快","和另一半吵架|冷戰|對方生氣|被不當對待","與伴侶或親近的人發生不愉快、對方生氣或不回應"),
 ("S040","Situation","朋友脫單","朋友交到男女朋友|朋友交往","朋友開始交往"),
 ("S041","Situation","被亂認老婆","有人叫我老婆|幻想某人是老婆","被人擅自稱為老婆，或看到別人把某人幻想成老婆"),
 ("S042","Situation","打臉改口","真香|說不要後來很喜歡","原本拒絕或看不上的事，後來覺得很好"),
 ("S043","Situation","得知意外消息","突然收到消息|出乎意料|看到意外內容","突然得知或看到出乎意料的消息或結果"),
 ("S044","Situation","大事即將發生","即將發生","受關注的事件或重大事情快要發生"),
 ("S045","Situation","好事即將到來","期待|限時好康|機會","期待的事、活動或好機會快要到來"),
 ("S046","Situation","壞事即將來臨","颱風要來|截止日|大難臨頭","麻煩或壞事即將來臨"),
 ("S047","Situation","聽到可疑的說法","可疑消息|可疑細節|不太對勁","聽到或看到令人懷疑真實性的說法或細節"),
 ("S048","Situation","被挑釁或調侃","被調侃|被挑釁|被管閒事|被指手畫腳","被人揶揄、挑釁，或被干涉自己的事"),
 ("S049","Situation","頂撞長輩","嗆媽媽|頂嘴","對父母或長輩頂嘴"),
 ("S050","Situation","被批評","遭多人批評|被靠杯|被唸","自己的言行受到批評或指責"),
 ("S051","Situation","遇到惹人生氣的事","不爽|生氣","遇到令人生氣的事（自己或對方在生氣）"),
 ("S052","Situation","看到想吃的食物","肚子餓|看到美食|好久沒吃肉","餓了或嘴饞時看到食物"),
 ("S053","Situation","看到可愛的東西","萌|可愛","看到可愛的人、動物或照片"),
 ("S054","Situation","聽到認同的想法","好點子|說得對|認同","聽到自己認同的說法或提議"),
 ("S055","Situation","聽不懂對方在說什麼","聽不懂|難懂的解釋|莫名其妙的話","聽到難懂或莫名其妙的話"),
 ("S056","Situation","3C 出狀況","手機壞掉|當機|資料不見|黑屏","手機、電腦等設備異常或資料遺失"),
 ("S057","Situation","遇到可怕的事","被嚇到|恐怖","遇到令人害怕的場面或事情"),
 ("S058","Situation","面對挑戰","要考試|要比賽|需要努力","即將面對需要努力的挑戰"),
 ("I018","Intent","祝賀","恭喜","向對方道賀"),
 ("I019","Intent","稱讚","誇獎|讚|肯定","肯定、誇獎對方或某事"),
 ("I020","Intent","結束話題","說完了|算了|欲言又止|不說了","表示話說完了或不想再說下去"),
 ("I021","Intent","表達害怕","怕|緊張|擔心","表達自己害怕、緊張或擔心"),
 ("I022","Intent","表達興奮","興奮|期待|好期待","表達自己興奮、期待"),
 ("I023","Intent","請求","拜託|討|求","請對方給予幫助或東西"),
 ("I024","Intent","質疑","不相信|質疑真實性|瞎掰","表達懷疑、不相信對方的說法"),
 ("I025","Intent","贊同","附和|同意|確實","表示同意、認可"),
 ("E019","Emotion","害怕","恐慌|擔心|緊張","害怕、緊張或擔心"),
 ("E020","Emotion","期待","興奮期待","對即將發生的事感到期待"),
 ("E021","Emotion","尷尬","冒汗","尷尬、不知所措"),
 ("E022","Emotion","羨慕","心酸|酸","羨慕別人、心裡發酸"),
]
ALIAS_ADD = {"S023": "離譜的事|雙標|看不下去|亂改編|瞎掰", "S018": "想耍廢|對未來迷惘",
             "S020": "被迫接受|被逼吃", "S012": "星期一|假期結束要上班", "S001": "挫折"}
REL = [  # (source, target, reason)
 ("S031","S030","忍不住花錢是金錢問題的一種"), ("S032","S030","花錢卻不值得是金錢問題的一種"),
 ("S033","S030","手頭沒錢是金錢問題的一種"), ("S034","S030","投資虧損是金錢問題的一種"),
 ("S034","S001","投資虧損是一種挫折"), ("S037","S036","感情不順屬於感情處境"),
 ("S037","S001","感情不順是一種挫折"), ("S038","S037","剛分手是感情不順的一種"),
 ("S039","S037","和對方鬧不愉快是感情不順的一種"), ("S040","S036","朋友脫單屬於感情處境"),
 ("S041","S036","被亂認老婆屬於感情處境"), ("S045","S044","好事即將到來是大事即將發生的一種"),
 ("S046","S044","壞事即將來臨是大事即將發生的一種"), ("S048","S021","被挑釁或調侃是起爭執的開端"),
 ("S049","S021","頂撞長輩是一種起爭執"), ("S050","S021","被批評是一種起爭執"),
 ("S022","S050","被大聲指責是被批評的一種"), ("S056","S001","3C 出狀況是一種挫折"),
 ("S028","S011","要去上學與要去上班同屬日常責任的壓力"),
]
L = {  # raw label -> concept id (None = leave empty)
 "今天要去上學":"S028","週五下班":"S029","想花錢犒賞自己":"S031","遊戲中再次花錢":"S031",
 "付費後體驗不佳":"S032","抽卡多次仍未中獎":"S032","手頭沒錢":"S033","股市大幅下跌":"S034",
 "剛分享完一段內容":"S035","剛分手":"S038","鬧不愉快後對方沒回訊息":"S039","對方突然對自己生氣":"S039",
 "被意外地傷害或冒犯":"S039","想找人玩但對方正忙":"S036","收到可能被誤讀的友善訊號":"S036",
 "朋友開始交往":"S040","被擅自稱為老婆":"S041","看到別人幻想某人是自己老婆":"S041",
 "原本拒絕的事後來覺得很好":"S042","被迫稱讚不喜歡的東西":"S020",
 "在螢幕上看到意外內容":"S043","突然收到意外消息":"S043","揭曉出人意料的結果":"S043","得知某人其實單身":"S043",
 "期待的事即將發生":"S045","限時或限量機會出現":"S045","壞事即將來臨":"S046",
 "察覺言行有可疑細節":"S047","看到可疑消息":"S047","對方一直抱怨或挑釁":"S048","被人調侃":"S048",
 "對方插手自己的事":"S048","頂撞長輩":"S049","遭多人批評":"S050","遇到惹人生氣的事":"S051","對方正在生氣":"S051",
 "很餓時看到想吃的食物":"S052","看到可愛的東西":"S053","聽到不錯的點子或提議":"S054","聽到認同的說法":"S054",
 "聽到難懂的解釋":"S055","設備突然出現異常":"S056","遺失未備份的資料":"S056","遇到令人害怕的場面":"S057",
 "遇到需要努力的挑戰":"S058","對方以朋友名義敘述一件事":"S023","對方採用雙重標準":"S023",
 "看到想評論的言行":"S023","糟糕情況變得難以理解":"S023","有人把下注當成投資":"S023","作品被大幅改編":"S023",
 "快畢業對未來迷惘":"S018","收到令人興奮的偶像消息":"S045","想得到親近或安撫":None,
 "祝賀":"I018","稱讚":"I019","結束發言":"I020","表示保留意見":"I020","表達害怕":"I021","表達興奮":"I022",
 "請求幫助":"I023","質疑真實性":"I024","贊同":"I025",
 "害怕":"E019","恐慌":"E019","擔心":"E019","緊張":"E019","期待":"E020","尷尬":"E021","羨慕":"E022","猶豫":None,
}
OVERRIDE = {  # (meme, usage index, facet) -> id, for single usages where the label maps elsewhere
 ("M096",1,"situation"):"S055",            # 哩喜勒供三小 = 聽不懂對方在說什麼
 ("M061",1,"intent"):"I022", ("M061",2,"intent"):"I021",   # 預告大事 -> 興奮 / 害怕
}

cpath = ROOT/"data/concepts.csv"
rows = list(csv.DictReader(open(cpath, encoding="utf-8")))
have = {r["id"] for r in rows}
for r in rows:
    if r["id"] in ALIAS_ADD:
        r["aliases"] = "|".join(dict.fromkeys(filter(None, r["aliases"].split("|") + ALIAS_ADD[r["id"]].split("|"))))
for cid, t, n, a, d in NEW:
    if cid not in have:
        rows.append(dict(id=cid, type=t, name=n, aliases=a, definition=d, expandable="true"))
rows.sort(key=lambda r: ("SIE".index(r["id"][0]), r["id"]))
w = csv.DictWriter(open(cpath, "w", encoding="utf-8", newline=""), rows[0].keys()); w.writeheader(); w.writerows(rows)

known = {"situation": {}, "intent": {}, "emotion": {}}
FT = {"S": "situation", "I": "intent", "E": "emotion"}
for r in rows:
    for l in [r["name"], *filter(None, r["aliases"].split("|"))]:
        known[FT[r["id"][0]]].setdefault(l, r["id"])

rpath = ROOT/"data/relations.csv"
rels = list(csv.DictReader(open(rpath, encoding="utf-8")))
pairs = {(r["source_id"], r["target_id"]) for r in rels}
for s, t, why in REL:
    if (s, t) not in pairs:
        rels.append(dict(source_id=s, relation="BROADER", target_id=t, reason=why,
                         origin="llm:claude-opus-5-5/canon_full", review_status="pending"))
w = csv.DictWriter(open(rpath, "w", encoding="utf-8", newline=""), rels[0].keys()); w.writeheader(); w.writerows(rels)

mapped_dir = ROOT/"extractions/mapped"
done = {p.stem for p in mapped_dir.glob("M*.json")}
unmapped = []
for p in sorted((ROOT/"extractions/raw").glob("M*.json")):
    if p.stem in done:
        continue
    d = json.load(open(p, encoding="utf-8"))
    out = []
    for i, u in enumerate(d["usages"], 1):
        ids = {}
        for f in ("situation", "intent", "emotion"):
            lab = u[f]
            cid = OVERRIDE.get((p.stem, i, f), L.get(lab, known[f].get(lab)) if lab else None)
            if cid and FT[cid[0]] != f:
                raise SystemExit(f"{p.stem}.{i} {f}={lab} -> {cid} wrong facet")
            if lab and cid is None and lab not in L:
                unmapped.append(f"{p.stem}.{i} {f}={lab}")
            ids[f] = [cid] if cid else []
        out.append(dict(index=i, situation_ids=ids["situation"], intent_ids=ids["intent"],
                        emotion_ids=ids["emotion"], unmapped=""))
    json.dump(dict(meme_id=p.stem, prompt_version="canon_full", usages=out),
              open(mapped_dir/f"{p.stem}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(rows), "concepts;", len(rels), "relations; unmapped:", unmapped or "none")
