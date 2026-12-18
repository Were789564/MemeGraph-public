# extract_v2 — 第一輪：知識抽取（需看圖）

與 v1 的差異：每張最多 2 種用法；第 2 種用法的情境或意圖必須和第 1 種明顯不同；不寫推測性的延伸用法；優先使用 data/concepts.csv 既有的概念名稱。

輸入：一張梗圖（images_llm/M###.jpg），以及 metadata.csv 中該列的 title、original_tags、original_text、cultural_context。
輸出：extractions/raw/M###.json，須符合 memegraph.schema.RawExtraction。

請分析梗圖圖片、原始文字、標籤及已知背景：
1. 分開描述：local_context（圖片上的文字與貼文標題）、global_context（底圖的視覺內容）、semantic_meaning（圖文結合後的隱含語意）。
2. cultural_context 只寫有來源佐證的背景（metadata 提供者）；沒有就留空，不可捏造出處或典故。
3. 提出 1–2 種合理且明確不同的「可能用法」（usages）；第 2 種的情境或意圖須與第 1 種不同，只差情緒或語氣不算。不強制湊滿；沒有合理用法時 usages 為空並填 no_usage_reason。
4. 每種用法包含：
   - description：在什麼情境下、想表達什麼（一句話）
   - situation：發生了什麼事（自然語言，盡量具體，如「考試考砸」而非「不好的事」）
   - intent：傳送者的溝通目的（如自嘲、吐槽、安慰、辯解、拒絕）
   - emotion：傳送者想傳達的感受（不等於圖中人物表情）
   - target：被評論的對象 self / other / event（不是接收者）；無法判斷留空
   - tone：戲謔、反諷、認真、誇張…
   - evidence：判斷依據（圖中文字、視覺線索、metadata）
   - uncertainty：不確定之處（看不懂的梗、可能反諷、文字辨識不清）
5. 這些是「可能的用法」，不是已觀察到的真實對話；不可捏造實際發生過的對話。
6. 使用繁體中文；未知欄位留空字串。
7. 固定欄位：model = 實際使用的模型 ID，prompt_version = "extract_v2"，created_at = ISO 日期。
