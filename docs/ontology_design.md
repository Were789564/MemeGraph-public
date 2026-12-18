# Ontology 設計與 ontology-to-KG 對應

圖：`docs/figures/ontology.png`；OWL 檔：`ontology/memegraph.ttl`；推理結果：`results/owl/reasoning.md`；SPARQL：`results/owl/sparql_examples.md`。

## 1. 核心概念與類別階層（為什麼是這些概念）

我們要回答的問題是「**在這個聊天情境下，我想表達某件事，該傳哪張梗圖？**」。同一張梗圖可以用在不同場合、表達不同目的（「讀了書，成績還是一樣爛」可以自嘲，也可以調侃朋友），所以：

| 類別 | 為什麼需要 | 抽象層次的選擇 |
| --- | --- | --- |
| `Meme` ⊑ `schema:ImageObject` | 推薦的單位 | 一張圖一個實例 |
| `Usage` | **一張梗圖的一種用法**，把「情境＋意圖＋情緒＋對象」綁在一起（N 元關係） | 若直接把概念掛在梗圖上，「自嘲」與「調侃朋友」兩種用法的標籤會混在一起，失去「哪個意圖對應哪個對象」。這是我們的關鍵建模決策（見比較實驗 Q5；40 題評估沒有量到它帶來排序進步） |
| `Concept` ⊑ `skos:Concept`，子類 `Situation`／`Intent`／`Emotion` | 使用者描述需求的三個面向：發生什麼事、想做什麼、什麼感受 | 三者互斥（C1）。意圖對應語言學的言語行為（speech act），情緒對應心理學情緒 |
| 概念之間的 `broader` 階層 | 讓具體情境（考試表現不佳）能找到掛在較廣情境（表現不佳）的梗圖 | 只在 Situation 間使用；最長 3 層，避免過度抽象（「遭遇挫折」以上不再延伸，且檢索時不向上展開到過廣的根） |

**兩層 is-a：** 類別層（`Situation ⊑ Concept ⊑ skos:Concept`、定義類別如 `ComfortMeme ⊑ Meme`）與概念實例層的上下位（`考試表現不佳 broader 學業表現不佳 broader 表現不佳 broader 遭遇挫折`）。後者用 SKOS 的方式建模，因為 92 個概念是一套詞表（concept scheme），而不是 92 個 OWL 類別；這也讓詞表可以由 LLM 提案、人工審核、持續擴充，而不必改動 TBox。

## 2. 關係與屬性（domain / range）

| 屬性 | 類型 | Domain → Range | 特性 |
| --- | --- | --- | --- |
| `hasUsage` | object | Meme → Usage | 反向屬性 `usageOf`（functional：每筆用法只屬於一張圖） |
| `inSituation` | object | Usage → Situation | ⊑ `relevantSituation` |
| `hasIntent` | object | Usage → Intent | |
| `expressesEmotion` | object | Usage → Emotion | |
| `broader` | object | Concept → Concept | transitive；⊑ `skos:broaderTransitive`；反向 `narrower` |
| `inBroaderSituation` | object（推論） | Usage → Situation | = `inSituation ∘ broader` |
| `fitsSituation` | object（推論） | Meme → Situation | = `hasUsage ∘ relevantSituation` |
| `servesIntent` | object（推論） | Meme → Intent | = `hasUsage ∘ hasIntent` |
| `target` | data | Usage → `xsd:string` | functional；值域 self／other／event |
| `tone`、`description` | data | Usage → `rdf:langString` | |
| `title` | data | Meme → `rdf:langString` | ⊑ `schema:name` |
| `sourceUrl` | data | Meme → `xsd:anyURI` | ⊑ `schema:url` |
| `skos:prefLabel`／`altLabel`／`definition` | annotation | Concept | 名稱、別名、定義 |

## 3. 規則、限制與推理

| 規則 | 內容 | 推理出的新事實（例） |
| --- | --- | --- |
| C1 互斥 | Situation／Intent／Emotion 兩兩互斥；Meme／Usage／Concept 互斥；Self／OtherDirectedUsage 互斥 | 反例測試：把 S001 同時標成 Intent → 推理器回報不一致 |
| R1 遞移 | `broader` 為 TransitiveProperty | `考試表現不佳 broader 遭遇挫折`（資料只有逐層的三條邊） |
| R2 屬性鏈 | `inSituation ∘ broader ⊑ inBroaderSituation` | `U123_1 inBroaderSituation 學業表現不佳`（考試表現不佳 → 學業表現不佳；屬性鏈一次只往上一層，更遠的要靠 R1） |
| R3 屬性鏈 | `hasUsage ∘ relevantSituation ⊑ fitsSituation` | `M123 fitsSituation 考試表現不佳` |
| D1 定義類別 | `SetbackSituation ≡ {遭遇挫折} ⊔ ∃broader.{遭遇挫折}`、`SetbackMeme ≡ ∃fitsSituation.SetbackSituation` 等 9 個（含依對象定義的 2 個） | **`M123「讀了書，成績還是一樣爛」a SetbackMeme`**：資料沒有任何地方這樣標。用法標「考試表現不佳」，在「遭遇挫折」下 3 層：R1 → D1（挫折類情境）→ R3 → D1。這條推導 R1 不可少，R2 用不到。不是每張挫折梗圖都需要全部規則：情境只差 2 層時 R1 或 R2 擇一即可，直接標「遭遇挫折」的只需 R3＋D1 |

推理器：owlrl（OWL 2 RL，純 Python）；已斷言 1997 個三元組，推出 1223 個新事實；一致性 0 違反。SPARQL 範例中 4 題在只用斷言事實時都是 0 筆，推理後分別為 23／14／2／3 筆。`SetbackSituation` 包含「遭遇挫折」本身，所以直接標它的 4 張梗圖也是 SetbackMeme（共 23 張）。

## 4. 重用與對齊

| 重用來源 | 重用了什麼 | 用途 |
| --- | --- | --- |
| **SKOS** | `skos:Concept`、`broaderTransitive`、`prefLabel`／`altLabel`／`definition`、`exactMatch`／`closeMatch` | 概念詞表與階層；別名用於實體消歧；標準 SKOS 工具可直接讀我們的階層 |
| **schema.org** | `ImageObject`、`name`、`url` | 梗圖作為圖片作品的描述 |
| **Wikidata** | internet meme（Q2927074）、reaction image（Q96754318）、emotion（Q9415）、speech act（Q25481968），以及 8 個情緒概念（如 sadness Q169251、schadenfreude Q1163717） | 類別與情緒的外部對齊，見 `ontology/alignment.csv` |
| **W3C N-ary Relations 設計模式** | 以中介節點表示多元關係 | `Usage` 節點 |

**我們新增的：** `Usage` 與其 target／tone、Situation／Intent 兩套台灣聊天情境詞表（56＋21 個概念，含別名與定義）、情境階層、屬性鏈與定義類別（7 個由建圖程式依意圖或情境定義，另 2 個依對象定義在 `ontology/memegraph.ttl`）。其餘 7 個情緒（如「無奈」「淡定」「錯愕」）在 Wikidata 沒有精確對應或查詢受限，標為未對齊，屬未來工作。

## 5. Ontology-to-KG 對應（原始欄位 → 類別／關係／實例）

| 原始資料 | 欄位 | 對應到 |
| --- | --- | --- |
| `data/metadata.csv`（爬蟲＋人工） | `meme_id` | `Meme` 實例 IRI（`mg:M029`） |
| | `title`、`source_url` | `mg:title`、`mg:sourceUrl` |
| | `rights_status`、`curation.csv` 的 `decision` | 決定是否成為實例（drop 的 69 張不進 KG） |
| `extractions/raw/M###.json`（LLM 讀圖抽取） | `usages[i]` | `Usage` 實例 `mg:U029_1`，以 `hasUsage` 連到梗圖 |
| | `usages[i].description`、`target`、`tone` | `mg:description`、`mg:target`、`mg:tone` |
| | `usages[i].situation`／`intent`／`emotion`（自由文字標籤） | 經概念對應（下一列）→ `inSituation`／`hasIntent`／`expressesEmotion` |
| `extractions/mapped/M###.json`（概念對應） | `situation_ids` 等 | 指向 `Situation`／`Intent`／`Emotion` 實例 |
| `data/concepts.csv` | `id`、`type`、`name`、`aliases`、`definition` | 概念實例＋`rdf:type`＋`skos:prefLabel`／`altLabel`／`definition` |
| `data/relations.csv`（只取 approved） | `source_id BROADER target_id` | `mg:broader` |
| `review/usages_review.csv` | `decision` | 只有 accept／edit 的用法進入 KG |
| `ontology/alignment.csv` | `local_id`、`match`、`external` | `skos:exactMatch`／`closeMatch` → Wikidata |

**實體消歧（entity resolution）：** LLM 抽出的 75 個新標籤，以名稱與別名比對既有概念；同義的合併（如「質疑真實性」「看到可疑消息」「察覺可疑細節」→ 情境「聽到可疑的說法」＋意圖「質疑」），其餘新增為 43 個概念並補上 19 條 BROADER，再由人工審核（關係 36/36 通過）。對應規則保存在 `scripts/canonicalize_full.py`。

**兩種儲存，同一模型：** Neo4j（`memegraph/load_neo4j.py`，節點標籤＝類別，關係型別＝object property）與 RDF（`scripts/build_owl.py`）。兩者的節點與邊數一致（325／518；Neo4j 需重新匯入才會同步），且 Neo4j 與記憶體版檢索結果經 parity 檢查 0 差異。

## 6. 圖譜品質檢查與輕度清理

為了確認節點「夠乾淨」，對 92 個概念、124 筆用法、BROADER 關係做了一次檢查（36 條中複查退回 3 條，現為 33 條）：

| 檢查 | 結果 | 處理 |
| --- | --- | --- |
| 孤立概念、重複概念、缺定義 | 0／0／0 | — |
| BROADER 只在情境之間、最深幾層 | 是；最深 3 層 | — |
| **跨面向別名衝突**（同一個詞同時是情境、意圖或情緒的別名） | 7 個概念有衝突 | 已移除，現為 0。原則：情緒詞只留在情緒（「興奮」「緊張」「擔心」「得意」「酸」），意圖的別名必須是「做一件事」的說法，事件詞只留在情境。否則概念連結時同一個詞會同時命中兩個面向 |
| 沒有梗圖直接標的情境 | 6 個 | 5 個是階層中的上位樞紐（「工作壓力」「起爭執」「金錢問題」「感情不順」「大事即將發生」），是多跳推理的中繼站（如「剛分手 → 感情不順 → 遭遇挫折」要經過「感情不順」才到得了有梗圖的「遭遇挫折」），保留；「工作表現不佳」目前沒有任何梗圖，保留作為「表現不佳」的下位，讓「工作搞砸」這類查詢能往上找到「表現不佳」的梗圖 |
| 不在階層裡的情境 | 17 個 | 這些情境沒有合理的上位或下位（如「被亂認老婆」），只能直接比對；硬加上位會讓推理推到不相干的梗圖 |
| 只被 1 張梗圖用到的情境 | 19 個 | 長尾是梗圖用法的本質；它們多半掛在某個上位情境下，查詢時仍能靠 BROADER 找到相鄰的梗圖 |
| 用法缺情緒／缺情境 | 10／1 筆 | 標註規則是「看不出來就留空」，寧缺勿錯；檢索時缺的面向不計分，也不扣分 |

**意圖與情緒的界線。** 兩者看起來相近（如意圖「表達驚訝」與情緒「錯愕」），但定義不同：意圖是說話者想用這張圖「做」的事，也就是「用訊息做一件事」（言語行為）；情緒是說話者「感受到」的狀態。同一個情緒可以服務不同意圖（「錯愕」（傻眼）可以用來吐槽，也可以用來自嘲），所以兩者分開建模、分開計分（意圖權重 0.6、情緒 0.2）。情緒概念部分對齊 Wikidata。

**為什麼只對情境做多跳。** 情境的上位關係語意穩定（「剛分手」一定是「感情不順」），往上找仍然合理，只是比較不精確，所以每層乘 0.8；意圖向上擴展則會把「安慰」與「吐槽」併成同一類「回應他人」，反而失去推薦最需要的區分，因此不做。
