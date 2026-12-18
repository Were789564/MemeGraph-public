# relations_v1 — 提出 BROADER 候選關係（純文字）

輸入：data/concepts.csv（名稱、別名、定義）。
輸出：附加到 data/relations.csv 的候選列，review_status=pending，origin="llm:<model>/relations_v1"。

規則：
1. 只使用已存在的 ID；BROADER 方向為「具體 → 較廣義」，且必須同類型（Situation→Situation…）。
2. 檢驗句：「任何〈具體概念〉的實例，都合理屬於〈上位概念〉嗎？」否則不建立。
3. 禁止自我連結、同義詞互連、循環、跨類型分類。
4. 優先處理 Situation 階層（正式檢索只擴展 Situation）；Intent / Emotion 可提出但標註為參考。
5. 每條邊附 reason；不確定就不建立。
人工把確認的列改為 approved、否定的改為 rejected（保留以計算關係正確率）。
