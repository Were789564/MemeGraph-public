# OWL 推理結果

本體：`ontology/memegraph.ttl`（OWL 2 RL）；推理器：owlrl 7.6.2。
已斷言三元組 1997，推理新增 1223（只計本專案詞彙）。

**一致性：** 一致，0 個違反。
**反例測試：** 把 S001 同時標成 Situation 與 Intent → 推理器偵測到違反（Disjoint classes https://example.org/memegraph#Situation and https://example.org…）。

## 規則

| 規則 | 內容 |
| --- | --- |
| C1 | Situation／Intent／Emotion 互斥；Meme／Usage／Concept 互斥 |
| R1 | broader 具遞移性 |
| R2 | inSituation ∘ broader ⊑ inBroaderSituation（用法也適用於上位情境） |
| R3 | hasUsage ∘ relevantSituation ⊑ fitsSituation；hasUsage ∘ hasIntent ⊑ servesIntent |
| D1 | SelfDirectedUsage ≡ target 值為 self；OtherDirectedUsage ≡ target 值為 other（兩者互斥） |
| 定義類別 | ComfortUsage ≡ ∃hasIntent.{安慰} |
| 定義類別 | SelfMockeryUsage ≡ ∃hasIntent.{自嘲} |
| 定義類別 | RoastUsage ≡ ∃hasIntent.{吐槽} |
| 定義類別 | SetbackSituation ≡ {遭遇挫折} ⊔ ∃broader.{遭遇挫折} |
| 定義類別 | ComfortMeme ≡ ∃hasUsage.ComfortUsage |
| 定義類別 | SelfMockeryMeme ≡ ∃hasUsage.SelfMockeryUsage |
| 定義類別 | SetbackMeme ≡ ∃fitsSituation.SetbackSituation |

## 推理出的事實（依類型）

| 類型 | 數量 | 例子 |
| --- | ---: | --- |
| relevantSituation | 212 | U005_1 —relevantSituation→ S023（遇到離譜言行）<br>U006_1 —relevantSituation→ S021（起爭執） |
| fitsSituation | 191 | M005（是在哈囉？） —fitsSituation→ S023（遇到離譜言行）<br>M006（你在大聲什麼啦） —fitsSituation→ S021（起爭執） |
| type Usage | 124 | U005_1 —a→ Usage<br>U006_1 —a→ Usage |
| usageOf | 124 | U005_1 —usageOf→ M005（是在哈囉？）<br>U006_1 —usageOf→ M006（你在大聲什麼啦） |
| servesIntent | 119 | M005（是在哈囉？） —servesIntent→ I011（吐槽）<br>M006（你在大聲什麼啦） —servesIntent→ I013（回嗆） |
| type Concept | 92 | E001（無奈） —a→ Concept<br>E003（難過） —a→ Concept |
| inBroaderSituation | 89 | U006_1 —inBroaderSituation→ S021（起爭執）<br>U006_1 —inBroaderSituation→ S050（被批評） |
| type SelfDirectedUsage | 57 | U019_1 —a→ SelfDirectedUsage<br>U022_1 —a→ SelfDirectedUsage |
| type OtherDirectedUsage | 49 | U005_1 —a→ OtherDirectedUsage<br>U006_1 —a→ OtherDirectedUsage |
| narrower | 45 | S001（遭遇挫折） —narrower→ S002（表現不佳）<br>S001（遭遇挫折） —narrower→ S003（學業表現不佳） |
| type SetbackMeme | 23 | M012（我不敢相信你這樣對待我） —a→ SetbackMeme<br>M023（跌爛了，全部清倉） —a→ SetbackMeme |
| type SelfMockeryUsage | 22 | U022_1 —a→ SelfMockeryUsage<br>U029_1 —a→ SelfMockeryUsage |
| type SelfMockeryMeme | 21 | M022（剃一半沒電了，今天先這樣） —a→ SelfMockeryMeme<br>M029（我怎麼會 emo 呢） —a→ SelfMockeryMeme |
| type RoastUsage | 16 | U005_1 —a→ RoastUsage<br>U007_1 —a→ RoastUsage |
| type SetbackSituation | 14 | S001（遭遇挫折） —a→ SetbackSituation<br>S002（表現不佳） —a→ SetbackSituation |
| broader | 12 | S003（學業表現不佳） —broader→ S001（遭遇挫折）<br>S004（考試表現不佳） —broader→ S001（遭遇挫折） |
| type ComfortUsage | 7 | U103_1 —a→ ComfortUsage<br>U103_2 —a→ ComfortUsage |
| type ComfortMeme | 6 | M103（你辛苦了（拍肩貓）） —a→ ComfortMeme<br>M163（不要生氣了，我陪你） —a→ ComfortMeme |

## 關鍵推論事實（用法沒有直接標「遭遇挫折」）

直接標「遭遇挫折」的只有 4 筆用法。下列梗圖的用法標的是更具體的情境，推理器把情境接到「遭遇挫折」，再用 R3 和定義類別把梗圖歸為 SetbackMeme。情境離「遭遇挫折」2 層時，R1 或 R2 擇一即可；3 層以上時，R1（遞移）不可少，因為屬性鏈只往上接一層。

- M012「我不敢相信你這樣對待我」：U012_1 的情境 和對方鬧不愉快 → 感情不順 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M012 a SetbackMeme
- M029「我怎麼會 emo 呢」：U029_1 的情境 剛分手 → 感情不順 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M029 a SetbackMeme
- M110「我又幹嘛了嗎」：U110_1 的情境 和對方鬧不愉快 → 感情不順 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M110 a SetbackMeme
- M112「我大意了，沒有閃」：U112_1 的情境 犯錯 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M112 a SetbackMeme
- M120「不要不回我」：U120_1 的情境 和對方鬧不愉快 → 感情不順 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M120 a SetbackMeme
- M123「讀了書，成績還是一樣爛」：U123_1 的情境 考試表現不佳 → 學業表現不佳 → 表現不佳 → 遭遇挫折（3 層；需要 R1（不可少）、R3、定義類別）⇒ M123 a SetbackMeme
- M123「讀了書，成績還是一樣爛」：U123_2 的情境 考試表現不佳 → 學業表現不佳 → 表現不佳 → 遭遇挫折（3 層；需要 R1（不可少）、R3、定義類別）⇒ M123 a SetbackMeme
- M124「沒事，我很好」：U124_1 的情境 剛分手 → 感情不順 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M124 a SetbackMeme
- M125「我不是故意的（倉鼠）」：U125_1 的情境 犯錯 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M125 a SetbackMeme
- M125「我不是故意的（倉鼠）」：U125_2 的情境 遊戲表現不佳 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M125 a SetbackMeme
- M126「讀書道理我都懂，我就是寫不出來」：U126_1 的情境 學業表現不佳 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M126 a SetbackMeme
- M131「上課被老師指定回答」：U131_1 的情境 被突然提問答不出來 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M131 a SetbackMeme
- M131「上課被老師指定回答」：U131_2 的情境 被突然提問答不出來 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M131 a SetbackMeme
- M149「讚啦！我每一題都會！」：U149_2 的情境 考試表現不佳 → 學業表現不佳 → 表現不佳 → 遭遇挫折（3 層；需要 R1（不可少）、R3、定義類別）⇒ M149 a SetbackMeme
- M158「因為我很可愛所以必須原諒我」：U158_1 的情境 犯錯 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M158 a SetbackMeme
- M159「寶貝對不起」：U159_1 的情境 犯錯 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M159 a SetbackMeme
- M171「人家知道錯了」：U171_1 的情境 犯錯 → 表現不佳 → 遭遇挫折（2 層；需要 R2 或 R1，加上 R3、定義類別）⇒ M171 a SetbackMeme

## 逐步推導：M123「讀了書，成績還是一樣爛」為什麼是 SetbackMeme

| 步驟 | 依據 | 事實 | 來源 |
| ---: | --- | --- | --- |
| 1 | 資料 | M123 hasUsage U123_1 | 斷言 |
| 2 | 資料 | U123_1 inSituation 考試表現不佳 | 斷言 |
| 3 | 資料 | 考試表現不佳 broader 學業表現不佳 | 斷言 |
| 4 | 資料 | 學業表現不佳 broader 表現不佳 | 斷言 |
| 5 | 資料 | 表現不佳 broader 遭遇挫折 | 斷言 |
| 6 | R1 遞移 | 考試表現不佳 broader 遭遇挫折 | 推論 |
| 7 | 定義類別 | 考試表現不佳 a SetbackSituation | 推論 |
| 8 | 子屬性 | U123_1 relevantSituation 考試表現不佳 | 推論 |
| 9 | R3 屬性鏈 | M123 fitsSituation 考試表現不佳 | 推論 |
| 10 | 定義類別 | M123 a SetbackMeme | 推論 |

這條分類不需要 R2。R2 用在別處：R1 先推出 考試表現不佳 broader 表現不佳，R2 再推出 U123_1 inBroaderSituation 表現不佳（推論）；SPARQL 範例 2 查「適用於表現不佳的用法」就是靠這類事實（經子屬性 relevantSituation）。

## 檢索與推理器互相核對

GraphRAG 在 Python 裡沿 broader 往上找（最多 2 跳、每跳打折、不展開根概念）；推理器則用規則 R1、R2 推出所有上位情境。這裡用檢索的同一個往上找函式，從每筆用法標的情境往上（最多 2 跳），逐筆確認推理器也推得出來。這驗證兩邊對同一棵階層的理解一致；檢索實際是從查詢的情境往上找，所以這不是逐一驗證每次推薦。

- Python 往上找得到的（用法, 上位情境）組合：65 組，推理器推得出的：65 組，不一致：0 組。
- 推理器推出、但檢索刻意不用的：24 組（根概念不展開 24 組）。原因：計分需要知道「隔幾跳」來打折，推理器的遞移結果不保留跳數；根概念「遭遇挫折」幾乎涵蓋所有負面情境，展開會讓每張負面梗圖都變成候選。邏輯上這些事實仍然成立，所以 SetbackMeme 等定義類別照樣推得出來。
