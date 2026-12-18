# canonicalize_v1 — 建立標準概念詞表（純文字，不需看圖）

輸入：所有 extractions/raw/*.json 的 situation / intent / emotion 候選詞及 usage description。
輸出：data/concepts_draft.csv（id,type,name,aliases,definition,expandable）＋ 合併理由說明。

規則：
1. 依「定義」而非字面合併同義詞（自我調侃／拿自己開玩笑 → 自嘲）；合併時把原詞放入 aliases。
2. 有上下位關係的不合併（考試表現不佳 ≠ 學業表現不佳），留到 relations 階段。
3. 相關但不同的不合併（害怕 ≠ 焦慮）。
4. 每個概念寫一句可操作的定義，讓不同標註者能判斷是否適用。
5. ID：Situation S001…、Intent I001…、Emotion E001…；確認後不得重新編號。
6. 過度廣泛、對檢索沒有區辨力的根概念設 expandable=false。
7. 目標約 30–60 個概念，依資料決定；列出無法歸類的候選詞待人工決定。
草稿須經人工確認後才另存為 data/concepts.csv。
