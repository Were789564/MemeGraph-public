# query_parse_v1 — 查詢解析（實驗用，結果快取）

輸入：使用者原文 ＋ 完整 data/concepts.csv。
輸出（memegraph.schema.QueryConcepts）：
  {"situation_ids": [], "intent_ids": [], "emotion_ids": [], "target": "self|other|event|null",
   "tone": null, "intent_status": "explicit|inferred|unknown", "semantic_query": "..."}

規則：
1. 只選詞表中存在且有明確依據的 ID；找不到就留空，不強選最接近的概念。
2. 意圖：使用者明說 → explicit；有充分線索 → inferred；否則 unknown 且 intent_ids 留空。
3. 選最具體的情境概念（圖譜會往上擴展）。
4. semantic_query：一句改寫後的需求描述，供向量檢索使用。
5. 不處理無法可靠結構化的否定；只在明確時填 target。
B1–M 共用同一份快取結果（queries/parsed_v1.json），正式測試前凍結。
