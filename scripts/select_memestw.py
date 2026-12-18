"""Turn crawled memes.tw records into ranked candidates per (intent, situation) bucket.

    python3 -I scripts/select_memestw.py data/sources/memestw.jsonl data/sources/memestw_candidates.jsonl \
        [--min-views 3000] [--per-bucket 25]

Text-only pre-filter (caption + hashtags): drops adult, political and scam posts, tags each meme
with the buckets whose keywords it matches, ranks by pageview and keeps the top N per bucket.
The output uses the same meta format as the other sources (source_id = memestw:<id>), so
download_selected.py can fetch the chosen ones after visual review.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

INTENTS = {
    "安慰": r"拍拍|抱抱|秀秀|沒事的|沒關係|辛苦了|摸摸頭|別難過|不哭|乖乖|陪你|心疼",
    "鼓勵": r"加油|你可以的|相信自己|衝[啊阿呀]|努力|撐住|堅持|會好的|不要放棄",
    "認同": r"確實|\+1|有道理|說得好|說的對|你說的對|同意|沒錯|真的|太強|厲害|佩服|懂",
    "道歉": r"對不起|我錯了|抱歉|原諒|跪|拜託|sorry",
    "感謝開心": r"謝謝|感謝|感恩|太棒|開心|讚啦|爽啦|好耶|慶祝|讚",
    "自嘲": r"我就爛|好廢|我廢|人生好難|太難了|魯蛇|我好爛|窮|吃土|胖|又失敗|醜",
    "不滿": r"生氣|不爽|失望|夠了|受夠|很煩|煩死|氣死|火大|閉嘴",
    "拒絕辯解": r"不要|母湯|不是我|我沒有|才不|拒絕|不可能|才怪|不關我",
    "驚訝": r"黑人問號|傻眼|蛤|嚇|什麼鬼|三小|震驚|竟然|居然|不會吧",
}
SITUATIONS = {
    "學業": r"考試|期中|期末|段考|報告|作業|上課|老師|教授|學校|同學|畢業|論文|成績|分數|被當|讀書|補習|學測|指考",
    "工作": r"上班|下班|加班|老闆|主管|同事|工作|薪水|週一|星期一|離職|面試|社畜|開會|打工",
    "遊戲": r"遊戲|隊友|抽卡|課金|排位|輸了|打怪|電動|手遊|LOL|傳說",
    "感情人際": r"已讀|不回|單身|分手|曖昧|告白|女友|男友|朋友|約會|被拒|母胎",
    "日常": r"好累|累了|熬夜|睡覺|起床|減肥|吃|餓|月底|錢|下雨|天氣|放假|週末|颱風",
}
# Classic Taiwanese reaction memes: always kept as candidates (no quota, no view threshold).
CLASSIC = {
    "啊我就爛": r"我就爛", "黑人問號": r"黑人問號", "傻眼貓咪": r"傻眼貓|傻眼貓咪", "出事了阿伯": r"出事了",
    "是在哈囉": r"是在哈囉|在哈囉", "母湯": r"母湯", "輸不起": r"輸不起", "好了啦": r"好了啦",
    "拍拍": r"拍拍", "真香": r"真香", "我全都要": r"全都要", "你說的都對": r"說的都對|說得都對",
    "可撥": r"可撥", "好啊來啊": r"好啊來啊|來啊", "我就問": r"我就問", "又不是我": r"又不是我",
    "到底": r"到底在供三小|供三小", "嘿嘿": r"我的老天鵝|老天鵝", "是否": r"這樣不行", "賀": r"恭喜發財|恭喜",
    "很可以": r"很可以", "我不要": r"我不要我不要", "不意外": r"不意外", "醒醒": r"醒醒吧|醒醒",
    "不要瞎掰": r"不要瞎掰好嗎|瞎掰", "說好的": r"說好的呢", "嚇到吃手手": r"吃手手", "累了": r"心好累",
    "我先離開": r"我先走了|告辭", "社會險惡": r"社會險惡", "哭啊": r"哭啊", "崩潰": r"崩潰",
}
# Skip adult, political and scam posts (only narrows the candidate list; every pick is still reviewed by hand).
BLOCK = r"18禁|政治|資金盤"
BLOCK_CONTESTS = {8, 55, 2897, 7013, 7199, 41, 35}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--min-views", type=int, default=3000)
    ap.add_argument("--per-bucket", type=int, default=25)
    args = ap.parse_args()

    recs = {}
    for line in args.src.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r["id"]] = r

    buckets: dict[str, list[dict]] = defaultdict(list)
    kept = 0
    for r in recs.values():
        text = f"{r.get('title') or ''} {r.get('hashtag') or ''}"
        if (r.get("contest") or {}).get("id") in BLOCK_CONTESTS or re.search(BLOCK, text, re.I):
            continue
        if len(r.get("title") or "") > 80:   # long captions = text jokes
            continue
        classic = [k for k, p in CLASSIC.items() if re.search(p, text, re.I)]
        for k in classic:
            buckets[f"經典/{k}"].append(r)
        if r["pageview"] < args.min_views:
            continue
        intents = [k for k, p in INTENTS.items() if re.search(p, text, re.I)]
        sits = [k for k, p in SITUATIONS.items() if re.search(p, text, re.I)]
        if not intents and not sits:
            kept += bool(classic)
            continue
        kept += 1
        for i in intents or ["(未分意圖)"]:
            for s in sits or ["(未分情境)"]:
                buckets[f"{i}/{s}"].append(r)

    chosen: dict[int, set[str]] = defaultdict(set)
    for b, rs in buckets.items():
        n = 8 if b.startswith("經典/") else args.per_bucket   # a few versions per classic, pick the clearest
        for r in sorted(rs, key=lambda r: -r["pageview"])[:n]:
            chosen[r["id"]].add(b)

    with open(args.out, "w", encoding="utf-8") as f:
        for mid, bs in sorted(chosen.items(), key=lambda kv: -recs[kv[0]]["pageview"]):
            r = recs[mid]
            tags = [t.lstrip("#") for t in (r.get("hashtag") or "").split() if t.strip("#")]
            f.write(json.dumps(dict(
                source_id=f"memestw:{mid}", source_site="梗圖倉庫", source_url=r["url"],
                title=(r.get("title") or "").replace("\n", " ").strip(), source_image_url=r["src"],
                date=r["created_at"]["date_time_string"][:10], guide=None, visual=None, tags=tags,
                original_text=(r.get("title") or "").strip(),
                contest=(r.get("contest") or {}).get("name", ""), pageview=r["pageview"],
                likes=r.get("total_like_count", 0), buckets=sorted(bs),
            ), ensure_ascii=False) + "\n")
    print(f"{len(recs)} records, {kept} pass text filters, {len(chosen)} candidates -> {args.out}")
    for b in sorted(buckets, key=lambda b: -len(buckets[b])):
        print(f"  {b}: {len(buckets[b])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
