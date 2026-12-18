# SPARQL 查詢範例（OWL 推理後的知識庫）

查詢對象：`ontology/memegraph_kb.ttl` 經 owlrl（OWL 2 RL）推理後的圖。每題都列出「只用斷言事實」時能找到的筆數，以顯示推理的貢獻。

## 1. 推論類別：哪些梗圖屬於「挫折類梗圖」（SetbackMeme）？

SetbackMeme 是定義類別（∃fitsSituation.SetbackSituation），資料中沒有任何梗圖直接標這個類別。

```sparql
SELECT ?meme ?title WHERE {
  ?meme a mg:SetbackMeme ; mg:title ?title .
} ORDER BY ?meme
```

推理後 **23** 筆；只用斷言事實 **0** 筆。

| meme | title |
| --- | --- |
| M012 | 我不敢相信你這樣對待我 |
| M023 | 跌爛了，全部清倉 |
| M029 | 我怎麼會 emo 呢 |
| M053 | Oh! My God! 你遜斃了！ |
| M070 | 可是瑞凡，我回不去了 |
| M103 | 你辛苦了（拍肩貓） |
| M110 | 我又幹嘛了嗎 |
| M112 | 我大意了，沒有閃 |
| M120 | 不要不回我 |
| M123 | 讀了書，成績還是一樣爛 |
| M124 | 沒事，我很好 |
| M125 | 我不是故意的（倉鼠） |
| …（共 23 筆） | |

## 2. 階層查詢：哪些用法適用於「表現不佳」（含所有下位情境）？

用屬性鏈 inSituation ∘ broader ⊑ inBroaderSituation 與 broader 遞移推出。

```sparql
SELECT ?usage ?specific ?desc WHERE {
  ?target skos:prefLabel "表現不佳"@zh .
  ?usage mg:relevantSituation ?target ; mg:inSituation ?s ; mg:description ?desc .
  ?s skos:prefLabel ?specific .
} ORDER BY ?usage
```

推理後 **14** 筆；只用斷言事實 **0** 筆。

| usage | specific | desc |
| --- | --- | --- |
| U053_1 | 表現不佳 | 朋友做了很遜或丟臉的事、表現失常時，誇張地調侃他 |
| U112_1 | 犯錯 | 因為自己疏忽而吃虧時，故作輕鬆地自嘲 |
| U123_1 | 考試表現不佳 | 努力準備考試，成績還是很差時拿自己開玩笑 |
| U123_2 | 考試表現不佳 | 朋友抱怨讀了書還是考不好時，用這張圖調侃他 |
| U125_1 | 犯錯 | 不小心弄壞東西或做錯事時，慌張地表示不是故意的 |
| U125_2 | 遊戲表現不佳 | 玩遊戲失誤害到隊友時，向隊友道歉 |
| U126_1 | 學業表現不佳 | 準備考試或寫作業時，明明看懂了卻寫不出答案，向別人訴苦 |
| U126_2 | 表現不佳 | 知道該怎麼做卻怎麼樣都做不好時，自嘲自己能力不足 |
| U131_1 | 被突然提問答不出來 | 上課被老師突然點名回答，腦袋一片空白時自嘲 |
| U131_2 | 被突然提問答不出來 | 開會或聊天時被突然問到答不出來的問題，表示自己愣住了 |
| U149_2 | 考試表現不佳 | 其實不會寫、只能亂寫一通時，用反話自嘲 |
| U158_1 | 犯錯 | 搞砸小事時，半開玩笑向對方求原諒。 |
| …（共 14 筆） | | |

## 3. 一圖多用：既能自嘲、又能吐槽別人的梗圖

SelfMockeryMeme 與 RoastUsage 都是推論出的類別；體現 Usage 作為 N 元關係節點的價值。

```sparql
SELECT ?meme ?title ?roast WHERE {
  ?meme a mg:SelfMockeryMeme ; mg:title ?title ; mg:hasUsage ?u .
  ?u a mg:RoastUsage , mg:OtherDirectedUsage ; mg:description ?roast .
} ORDER BY ?meme
```

推理後 **2** 筆；只用斷言事實 **0** 筆。

| meme | title | roast |
| --- | --- | --- |
| M123 | 讀了書，成績還是一樣爛 | 朋友抱怨讀了書還是考不好時，用這張圖調侃他 |
| M137 | 只要我夠努力，老闆一定會過上他想要的生活 | 吐槽職場上只有老闆受益的不公平 |

## 4. 重用 SKOS：用別名「考砸」找概念，並沿 skos:broaderTransitive 列出所有上位概念

mg:broader ⊑ skos:broaderTransitive（對齊公理），所以標準 SKOS 工具不需認識 mg: 也能走階層。

```sparql
SELECT ?concept ?name ?broader WHERE {
  ?c skos:altLabel "考砸"@zh ; skos:prefLabel ?name ; skos:broaderTransitive ?b .
  ?b skos:prefLabel ?broader .
  BIND(STRAFTER(STR(?c), "#") AS ?concept)
} ORDER BY ?broader
```

推理後 **3** 筆；只用斷言事實 **0** 筆。

| concept | name | broader |
| --- | --- | --- |
| S004 | 考試表現不佳 | 學業表現不佳 |
| S004 | 考試表現不佳 | 表現不佳 |
| S004 | 考試表現不佳 | 遭遇挫折 |
