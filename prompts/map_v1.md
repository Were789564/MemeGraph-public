# map_v1 — 第二輪：Usage → 標準概念 ID（純文字，不需看圖）

輸入：extractions/raw/M###.json 的每筆 usage（description 與自然語言標籤）＋ data/concepts.csv（含定義）。
輸出：extractions/mapped/M###.json
  {"meme_id": "M###", "prompt_version": "map_v1", "usages": [
     {"index": 1, "situation_ids": [...], "intent_ids": [...], "emotion_ids": [...], "unmapped": ""}]}

規則：
1. index 對應 raw usages 的順序（從 1 開始）。
2. 只能使用詞表中已存在的 ID；依定義判斷，不依字面。
3. 選「最具體且正確」的概念；不要同時標上位與下位概念（上位可由 BROADER 推得）。
4. 每個面向通常 0–1 個，確有必要才多選。
5. 詞表中沒有合理對應時不強選，把原詞寫進 unmapped，待人工審核或修訂詞表。
