# Neo4j AuraDB 查詢範例

每個查詢均為唯讀，最多顯示 10 筆實際結果。

## 1. 依意圖找梗圖與用法

```cypher
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)-[:HAS_INTENT]->(i:Intent {id: 'I002'})
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id, u.description AS usage,
       i.name AS intent
ORDER BY meme_id, usage_id
LIMIT 10
```

回傳 7 筆（上限 10）。

| meme_id | title | usage_id | usage | intent |
| --- | --- | --- | --- | --- |
| M103 | 你辛苦了（拍肩貓） | U103_1 | 朋友工作或讀書很累時，拍拍他表示慰勞 | 安慰 |
| M103 | 你辛苦了（拍肩貓） | U103_2 | 朋友被罵或遇到挫折時，給他一點安慰 | 安慰 |
| M163 | 不要生氣了，我陪你 | U163_1 | 朋友遇到氣人的事時，用它安撫並表示願意陪他。 | 安慰 |
| M164 | 不哭不哭，越哭越咩噗 | U164_1 | 朋友在哭或難過時，半開玩笑地哄他別哭了，哭了會變醜 | 安慰 |
| M165 | 下雨天上班辛苦了 | U165_1 | 對方雨天還得上班時，傳圖說辛苦了。 | 安慰 |
| M166 | 老婆辛苦了，秀秀 | U166_1 | 伴侶忙了一整天時，用它安撫並表示心疼。 | 安慰 |
| M167 | 不要難過啦～雖然這樣講沒有用 | U167_1 | 朋友考砸或失敗難過時，半開玩笑地安慰他 | 安慰 |

## 2. 沿 BROADER 向上找到遭遇挫折

```cypher
MATCH p = (specific:Situation)-[:BROADER*1..2]->(root:Situation {id: 'S001'})
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)-[:IN_SITUATION]->(specific)
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id,
       [n IN nodes(p) | n.name] AS broader_path, length(p) AS hops
ORDER BY hops, meme_id, usage_id, broader_path
LIMIT 10
```

回傳 10 筆（上限 10）。

| meme_id | title | usage_id | broader_path | hops |
| --- | --- | --- | --- | --- |
| M023 | 跌爛了，全部清倉 | U023_1 | 投資虧損 → 遭遇挫折 | 1 |
| M053 | Oh! My God! 你遜斃了！ | U053_1 | 表現不佳 → 遭遇挫折 | 1 |
| M070 | 可是瑞凡，我回不去了 | U070_1 | 無法回到從前 → 遭遇挫折 | 1 |
| M070 | 可是瑞凡，我回不去了 | U070_2 | 無法回到從前 → 遭遇挫折 | 1 |
| M126 | 讀書道理我都懂，我就是寫不出來 | U126_2 | 表現不佳 → 遭遇挫折 | 1 |
| M130 | 不要嚇我 | U130_1 | 3C 出狀況 → 遭遇挫折 | 1 |
| M175 | 啪，沒了 | U175_1 | 3C 出狀況 → 遭遇挫折 | 1 |
| M012 | 我不敢相信你這樣對待我 | U012_1 | 和對方鬧不愉快 → 感情不順 → 遭遇挫折 | 2 |
| M029 | 我怎麼會 emo 呢 | U029_1 | 剛分手 → 感情不順 → 遭遇挫折 | 2 |
| M110 | 我又幹嘛了嗎 | U110_1 | 和對方鬧不愉快 → 感情不順 → 遭遇挫折 | 2 |

## 3. 同一張梗圖的不同用法

```cypher
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)
WITH m, u,
     [(u)-[:IN_SITUATION]->(s:Situation) | s.name] AS situations,
     [(u)-[:HAS_INTENT]->(i:Intent) | i.name] AS intents
WHERE size(situations) > 0 AND size(intents) > 0
WITH m, u, situations, intents ORDER BY m.id, u.id
WITH m, collect({id: u.id, situations: situations, intents: intents}) AS usages
WHERE any(a IN usages WHERE any(b IN usages WHERE a.id <> b.id
    AND (size(a.situations) <> size(b.situations)
         OR any(s IN a.situations WHERE NOT s IN b.situations)
         OR size(a.intents) <> size(b.intents)
         OR any(i IN a.intents WHERE NOT i IN b.intents))))
RETURN m.id AS meme_id, m.title AS title, usages
ORDER BY meme_id
LIMIT 10
```

回傳 10 筆（上限 10）。

| meme_id | title | usages |
| --- | --- | --- |
| M061 | 大的要來了 | [{"id": "U061_1", "intents": ["表達興奮"], "situations": ["好事即將到來"]}, {"id": "U061_2", "intents": ["表達害怕"], "situations": ["壞事即將來臨"]}] |
| M070 | 可是瑞凡，我回不去了 | [{"id": "U070_1", "intents": ["拒絕"], "situations": ["無法回到從前"]}, {"id": "U070_2", "intents": ["自嘲"], "situations": ["無法回到從前"]}] |
| M077 | 我不是你老婆 | [{"id": "U077_1", "intents": ["拒絕"], "situations": ["被亂認老婆"]}, {"id": "U077_2", "intents": ["吐槽"], "situations": ["被亂認老婆"]}] |
| M094 | 傻眼貓咪、是在哈囉 | [{"id": "U094_1", "intents": ["吐槽"], "situations": ["遇到離譜言行"]}, {"id": "U094_2", "intents": ["表達驚訝"], "situations": ["遇到離譜言行"]}] |
| M103 | 你辛苦了（拍肩貓） | [{"id": "U103_1", "intents": ["安慰"], "situations": ["辛苦忙碌"]}, {"id": "U103_2", "intents": ["安慰"], "situations": ["遭遇挫折"]}] |
| M112 | 我大意了，沒有閃 | [{"id": "U112_1", "intents": ["自嘲"], "situations": ["犯錯"]}, {"id": "U112_2", "intents": ["自嘲"], "situations": ["工作量過大"]}] |
| M118 | 老闆，不要再玩我了 | [{"id": "U118_1", "intents": ["抱怨"], "situations": ["工作量過大"]}, {"id": "U118_2", "intents": ["抱怨"], "situations": ["職場不公"]}] |
| M119 | 沒有那種世俗的欲望 | [{"id": "U119_1", "intents": ["拒絕"], "situations": ["被要求加班"]}, {"id": "U119_2", "intents": ["拒絕"], "situations": ["收到不想要的提議"]}] |
| M123 | 讀了書，成績還是一樣爛 | [{"id": "U123_1", "intents": ["自嘲"], "situations": ["考試表現不佳"]}, {"id": "U123_2", "intents": ["吐槽"], "situations": ["考試表現不佳"]}] |
| M125 | 我不是故意的（倉鼠） | [{"id": "U125_1", "intents": ["辯解"], "situations": ["犯錯"]}, {"id": "U125_2", "intents": ["道歉"], "situations": ["遊戲表現不佳"]}] |

## 4. 情境與意圖共現

```cypher
MATCH (s:Situation)<-[:IN_SITUATION]-(u:Usage)-[:HAS_INTENT]->(i:Intent)
RETURN s.id AS situation_id, s.name AS situation, i.id AS intent_id, i.name AS intent,
       count(DISTINCT u) AS usage_count
ORDER BY usage_count DESC, situation_id, intent_id
LIMIT 10
```

回傳 10 筆（上限 10）。

| situation_id | situation | intent_id | intent | usage_count |
| --- | --- | --- | --- | --- |
| S023 | 遇到離譜言行 | I011 | 吐槽 | 9 |
| S012 | 要去上班 | I008 | 抱怨 | 5 |
| S020 | 收到不想要的提議 | I007 | 拒絕 | 4 |
| S024 | 得到幫助或好處 | I004 | 感謝 | 4 |
| S001 | 遭遇挫折 | I002 | 安慰 | 3 |
| S007 | 犯錯 | I005 | 道歉 | 3 |
| S009 | 表現良好 | I019 | 稱讚 | 3 |
| S043 | 得知意外消息 | I015 | 表達驚訝 | 3 |
| S048 | 被挑釁或調侃 | I013 | 回嗆 | 3 |
| S004 | 考試表現不佳 | I001 | 自嘲 | 2 |

## 5. 針對他人的吐槽

```cypher
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage {target: 'other'})-[:HAS_INTENT]->(i:Intent {id: 'I011'})
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id, u.target AS target,
       i.name AS intent, u.description AS usage
ORDER BY meme_id, usage_id
LIMIT 10
```

回傳 10 筆（上限 10）。

| meme_id | title | usage_id | target | intent | usage |
| --- | --- | --- | --- | --- | --- |
| M005 | 是在哈囉？ | U005_1 | other | 吐槽 | 看到對方做出莫名其妙的事時，用反問吐槽。 |
| M007 | 老弟，你是負責搞笑的是嗎 | U007_1 | other | 吐槽 | 聽到別人說出離譜的話時，反問他是不是在搞笑。 |
| M040 | 你說的這個朋友是不是你 | U040_1 | other | 吐槽 | 有人以朋友的名義講難以啟齒的事時，調侃他其實在說自己。 |
| M041 | 那能一樣嗎 | U041_1 | other | 吐槽 | 對方對相似的事採兩套標準時，用這張卡吐槽。 |
| M053 | Oh! My God! 你遜斃了！ | U053_1 | other | 吐槽 | 朋友做了很遜或丟臉的事、表現失常時，誇張地調侃他 |
| M071 | 颱風就是要泛舟啊 | U071_1 | other | 吐槽 | 聽到有人颱風天仍打算下水遊玩時，引用訪問畫面調侃這個主意。 |
| M077 | 我不是你老婆 | U077_2 | other | 吐槽 | 看到別人把明星、角色或某人幻想成自己老婆時，替當事人吐槽「我不是你老婆」 |
| M081 | 不要騙自己在投資 | U081_1 | other | 吐槽 | 看到人把明顯靠運氣的下注叫作投資時，用這張圖提醒對方。 |
| M094 | 傻眼貓咪、是在哈囉 | U094_1 | other | 吐槽 | 看到別人說出或做出很離譜的事時，表示傻眼 |
| M123 | 讀了書，成績還是一樣爛 | U123_2 | other | 吐槽 | 朋友抱怨讀了書還是考不好時，用這張圖調侃他 |
