# MemeGraph（中文說明）

[English](README.md)｜中文

MemeGraph 依聊天情境推薦台灣反應梗圖，並顯示每個推薦在知識圖譜上的依據。輸入「朋友考試考砸了，想安慰他」，系統會找出情境、意圖、情緒和對象，沿著知識圖譜找圖，再說明每張圖為什麼適合。這是「資料探勘與知識開發」（115-1）的期末專題。

> **公開版說明：**梗圖圖片沒有放進來（圖片權利未確認），網站上會顯示「圖片未公開」佔位圖；標題、含義、用法、來源連結和所有圖譜資料都有。LLM 原始抽取檔、人工審核紀錄和課程內部文件也不包含。所有功能都從附上的 `data/` 執行。

**想直接執行：**看[安裝](#安裝)和[執行網頁](#執行網頁)。不需要任何 API key 就能跑起來。

## 目錄

[內容導覽](#內容導覽)・[問題](#問題與知識發現目標)・[貢獻](#專案貢獻)・[相關研究](#相關研究)・[資料集](#資料集)・[本體](#本體)・[系統](#系統)・[RAG 比較](#傳統-rag-與-graphrag-比較)・[圖分析](#圖機器學習與發現)・[安裝](#安裝)・[API key](#api-key-與環境變數)・[執行網頁](#執行網頁)・[重現結果](#重現分析結果)・[常見問題](#常見問題)・[限制與權利](#限制與權利)

## 內容導覽

| 主題 | 在哪裡 |
| --- | --- |
| 問題與貢獻 | [問題](#問題與知識發現目標)、[貢獻](#專案貢獻)、[相關研究](#相關研究) |
| 資料集 | [資料集](#資料集)、[kg_stats.md](results/stats/kg_stats.md)、[curation.csv](data/curation.csv) |
| 本體設計 | [本體](#本體)、[ontology_design.md](docs/ontology_design.md)、[memegraph.ttl](ontology/memegraph.ttl)、[本體圖](docs/figures/ontology.png) |
| 系統架構、抽取與概念對應 | [系統](#系統)、[架構圖](docs/figures/architecture.png)、[prompts/](prompts/) |
| 圖儲存與查詢 | [儲存與查詢](#儲存與查詢)、[Cypher 範例](results/neo4j/cypher_examples.md)、[SPARQL 範例](results/owl/sparql_examples.md) |
| GraphRAG 搜尋與多跳路徑 | [搜尋流程](#graphrag-搜尋流程)、[執行網頁](#執行網頁) |
| 向量搜尋與 GraphRAG 比較 | [5 題比較](#5-題並排比較)、[compare5.md](results/compare/compare5.md) |
| 圖分析與發現 | [圖分析](#圖機器學習與發現)、[results/graph_ml/](results/graph_ml/) |
| OWL 推理 | [reasoning.md](results/owl/reasoning.md) |
| 量化評估 | [40 題盲評](#40-題盲評)、[metrics.md](results/test/metrics.md) |
| 重現結果 | [重現結果](#重現分析結果)、[reproduce.md](docs/reproduce.md) |
| 網頁：視覺化與推薦理由 | [執行網頁](#執行網頁) |

## 問題與知識發現目標

台灣人聊天時常用反應梗圖回覆。找圖時想的是**情境**（「朋友考砸了，我想安慰他」），不是圖上的文字。關鍵字搜尋只比對字面；向量搜尋分不出「同樣的情境、不同的意圖」：同樣在講考試，自嘲的圖傳給難過的朋友就變成嘲笑。

希望知識圖譜回答的問題：

1. 給定一段聊天情境，哪些梗圖符合「發生什麼事、想做什麼、什麼感受、對誰說」？
2. 資料裡沒有直接標註的情境（例如「工作表現不佳」），能否透過概念階層找到可用的圖？
3. 一張梗圖還能用在哪些其他情境？
4. 台灣反應梗圖的用途有什麼結構？哪些溝通意圖是核心、哪些是缺口？

## 專案貢獻

1. **本體：**設計台灣反應梗圖的 OWL 2 RL 本體，用 `Usage`（用法）節點把一張梗圖的情境、意圖、情緒和對象綁在一起；有 6 個核心類別、9 個定義類別（7 個依意圖或情境、2 個依對象）、11 種物件屬性、5 種資料屬性和 5 類規則，並對齊 SKOS、schema.org 與 Wikidata。
2. **知識圖譜：**建立以本體為指引的流程（視覺 LLM 抽取 → 概念對應與實體消歧 → 人工審核），把收集到的 178 張梗圖整理成 109 張梗圖、124 筆用法、92 個概念，共 325 個節點、518 條邊。
3. **GraphRAG：**實作結合 LLM 解析、概念比對、多跳推理和語意相似度的推薦系統，並依知識路徑產生理由。40 題盲評中，前 5 名平均有 2.58 張合適，純文字搜尋是 1.85 張（差 +0.72，95% 範圍 +0.28 ～ +1.15）。
4. **知識發現：**社群偵測和中心性顯示，同群的用法常有相同意圖（比隨機洗牌整齊，情境也有影響），很多跨群路徑經過「自嘲」和「吐槽」，安慰、感謝等正向用途是缺口。
5. **開放：**提供可看見推薦路徑的網頁、Neo4j／Cypher 與 RDF／SPARQL 範例，以及匯出不含圖片公開版的程式（[export_public.py](scripts/export_public.py)）。

## 相關研究

我們從兩篇迷因搜尋論文往前延伸。

**SimMeme**（Milo et al., 2019）是主要參考。它問同一個問題：怎麼為特定情境找到對的迷因。做法是把迷因、標籤和語意本體（WordNet）放進同一張圖。我們保留「圖譜＋本體」，改變圖裡記錄的內容：

| SimMeme | MemeGraph |
| --- | --- |
| 標籤（英文名詞，如 Baby、Spoon）直接連到迷因 | 每一種用法是一個 `Usage` 節點，記錄情境、意圖、情緒、對象 |
| WordNet 的通用分類 | 人工審核的台灣梗圖情境階層（剛分手 → 感情不順） |
| 用關鍵字或圖片查詢 | 用一句話查詢，由 LLM 解析 |
| 圖上每走一步乘上衰減係數 0.6 | 情境每往上一層乘 0.8，最多 2 層 |
| 自然語言解釋留作未來工作 | LLM 依知識路徑寫一句理由，並標示相符程度 |

**MemeMatch**（Le et al., 2026）有約 30 萬張英文迷因和自動產生的用途標籤，用向量檢索，沒有知識圖譜。它顯示「依用途找迷因」是目前的方向。

**我們補的缺口：**SimMeme 的圖譜記錄圖裡有什麼；MemeMatch 考慮用途，但沒有圖譜。我們用圖譜記錄一張梗圖**什麼時候用、想表達什麼、對誰用**。我們沒有跑過這兩個系統，所以不宣稱比它們好。

**和 RAG／GraphRAG 的關係：**傳統 RAG 找文字最像的內容，是我們的基線 B0。文件型 GraphRAG 從文件自動建圖來回答或摘要；我們的圖由本體約束、經人工審核，用來推薦。完整書目在[英文版 References](README.md#references)。

## 資料集

| 項目 | 數字 |
| --- | --- |
| 來源 | 梗圖倉庫 memes.tw（依 robots.txt 只用允許的 API）87 張、TWmeme 63 張、台灣迷因圖鑑 28 張，共 178 張 |
| 清理 | 保留 109 張（78／23／8），排除 69 張，每張的原因在 [curation.csv](data/curation.csv)：需要作品背景、沒字幕看不懂、多格漫畫、意思不明、太特定、不適合課堂 |
| 抽取 | 視覺 LLM 為每張圖寫出 1–2 種用法（Claude 20 張、Codex 89 張，每個檔案都記錄模型和提示詞版本），再由人逐筆審核 |
| 用法 | 124 筆（94 張有 1 種、15 張有 2 種）；對象：自己 57、別人 49、事件 18 |
| 概念 | 92 個（情境 56、意圖 21、情緒 15），33 條上下位關係 |
| 審核 | 126 筆用法接受 124 筆；36 條上下位關係複查後退回 3 條不是真正上下位的，接受 33 條（這是本組的接受率，不是準確率） |

更多統計見 [kg_stats.md](results/stats/kg_stats.md)。

## 本體

![本體圖](docs/figures/ontology.png)

- **類別階層：**`Meme ⊑ schema:ImageObject`；`Usage` 是梗圖的一種用法；`Concept ⊑ skos:Concept`，子類 `Situation`、`Intent`、`Emotion` 彼此互斥；另有 9 個定義類別（7 個依意圖或情境、2 個依對象），例如 `SetbackMeme ⊑ Meme`。
- **為什麼要有 `Usage`：**同一張圖可以自嘲，也可以調侃朋友。把標籤直接貼在圖上，就分不出哪個意圖配哪個對象。
- **屬性（domain → range）：**`hasUsage` Meme → Usage；`inSituation` Usage → Situation；`hasIntent` Usage → Intent；`expressesEmotion` Usage → Emotion；`broader` Concept → Concept；資料屬性有 `target`（self／other／event）、`tone`、`description`、`title`、`sourceUrl`。
- **規則：**類別互斥；`broader` 有遞移性；兩條屬性鏈把用法的情境往上推，再推到梗圖；定義類別。
- **推理出的新事實：**M123「讀了書，成績還是一樣爛」是 `SetbackMeme`（挫折類梗圖）。資料裡沒有人這樣標：它的用法標的是「考試表現不佳」，在「遭遇挫折」下面 3 層。R1（遞移）推出「考試表現不佳 broader 遭遇挫折」，定義類別把它歸為挫折類情境；R3 推出 M123 適用這個情境，於是 M123 是 `SetbackMeme`。這裡 R1 不可少（屬性鏈一次只往上一層），R2 則用不到（[逐步表格](results/owl/reasoning.md)）。推理器從 1,997 個三元組推出 1,223 個新事實，沒有矛盾。
- **重用：**SKOS（概念、別名、階層）、schema.org（圖片）、Wikidata（迷因、言語行為、8 個情緒）、W3C N 元關係模式。**新增：**`Usage`、台灣情境與意圖詞表、情境階層、屬性鏈和定義類別。

設計理由和「原始欄位 → 類別／關係／實例」的完整對應表在 [ontology_design.md](docs/ontology_design.md)。

## 系統

![架構圖](docs/figures/architecture.png)

### 建圖流程（離線，已完成）

| 步驟 | 做什麼 | 檔案 |
| --- | --- | --- |
| 1. 收集與篩選 | 178 張篩成 109 張 | `data/metadata.csv`、`data/curation.csv` |
| 2. 設計本體 | 先定類別、關係、規則，再開始抽取 | `ontology/memegraph.ttl` |
| 3. LLM 讀圖抽取 | 依本體格式寫出用法：描述、情境、意圖、情緒、對象、語氣、依據 | `prompts/extract_v2.md`、`extractions/raw/`（公開版未附） |
| 4. 概念對應與實體消歧 | 自由文字（如「考砸了」）對應到固定概念；同義合併，新說法新增概念；只能對應到同一類 | `prompts/map_v1.md`、`extractions/mapped/`、`data/concepts.csv` |
| 5. 上下位關係 | 例如 考試表現不佳 → 學業表現不佳 → 表現不佳 | `prompts/relations_v1.md`、`data/relations.csv` |
| 6. 人工審核 | 每筆用法和關係都由人確認 | `review/usages_review.csv`（公開版未附） |
| 7. 建成資料集 | 只收審核通過的用法 | `scripts/build_dataset.py`、`data/memes.json`、`data/usages.json` |
| 8. 語意向量 | 用 multilingual-E5 把用法描述轉成向量 | `memegraph/embed.py`、`data/embeddings.npy` |

### 儲存與查詢

同一份資料有兩種形式，節點和邊的數量一致：

- **Neo4j AuraDB：**用 Cypher 查詢，例如沿上位關係走到「遭遇挫折」。[5 個範例與輸出](results/neo4j/cypher_examples.md)。
- **OWL／RDF：**用 owlrl 推理，再用 SPARQL 查詢。[4 個範例](results/owl/sparql_examples.md)在推理前都是 0 筆，推理後是 23／14／2／3 筆。

### GraphRAG 搜尋流程

以「作業寫到半夜還是寫不出來，想自嘲」為例：

1. **解析：**LLM 把句子解析成情境「學業表現不佳」、意圖「自嘲」、情緒「無奈」、對象「自己」。沒有 LLM 時改用語意向量對應概念。
2. **圖譜比對：**找有相同概念的用法。權重是意圖 0.6、情境 0.4、情緒 0.2；情境可往上找最多 2 層，每層乘 0.8；對象不符乘 0.7。
3. **排序：**總分 ＝ 0.5 × 語意 ＋ 0.5 × 圖譜；每張圖取最適合的一種用法。
4. **理由：**LLM 依知識路徑替前 5 名各寫一句，部分相符時要說出哪裡不符；沒有 LLM 時用範本。

**多跳例子：**上面這題（測試題 T32），第 1 名「讀書道理我都懂，我就是寫不出來」標的是較廣的「表現不佳」，系統從「學業表現不佳」往上一層找到它；不往上找時它不在前 5 名，盲評為「適合」。往上兩層：「我考試考砸了，想自嘲」（T19）沿 考試表現不佳 → 學業表現不佳 → 表現不佳，把同一張圖從第 5 名提到第 3 名（適合）。往上找也會出錯：「我打遊戲一直輸，想自嘲」（T27）沿 遊戲表現不佳 → 表現不佳 把同一張讀書梗圖排到第 1 名，評為「不適合」。

程式在 `memegraph/search.py`、`graph_retrieve.py`、`ranking.py`、`llm.py`。

## 傳統 RAG 與 GraphRAG 比較

### 5 題並排比較

同樣 5 題問兩套系統，其中 3 題需要多跳。完整答案、路徑和理由在 [compare5.md](results/compare/compare5.md)。

| 題目 | 多跳 | 哪個好 | 原因 |
| --- | --- | --- | --- |
| Q1 期中考直接爆掉，想找一張圖嘲笑自己 | 是 | GraphRAG | RAG 第 2 名只是字面接近考試（上課被點名）；GraphRAG 前 3 名都是考差自嘲，其中一張靠往上 2 層找到 |
| Q2 報告被老闆退件，想自嘲一下 | 是 | 互有勝負 | 沒有圖標「工作表現不佳」，GraphRAG 靠上位的「表現不佳」找到一張；但第 3 名只有意圖相符 |
| Q3 朋友考試考砸了，想安慰他 | 否 | GraphRAG | RAG 第 2、3 名是自嘲圖，會變成嘲笑朋友；GraphRAG 分得出意圖和對象，前 3 名都是安慰圖 |
| Q4 朋友講了一個超扯的藉口，想吐槽他 | 否 | GraphRAG | RAG 第 2、3 名只是句型相似；GraphRAG 用情境「遇到離譜言行」＋意圖「吐槽」找到 3 張 |
| Q5「讀了書，成績還是一樣爛」還能用在哪？（從梗圖出發的關係查詢） | 是 | GraphRAG 多一個角度 | RAG 找到文字相近的考試圖；GraphRAG 從第二種用法（調侃朋友）走到吐槽類的圖 |

### 40 題盲評

40 題、8 種做法，各取前 5 名混在一起打亂，由一位組員在看不到來源的情況下評 423 組（2 合適、1 普通、0 不合適）。不用 AI 評審。

| 做法 | 前 5 名合適幾張 | 第 1 名就合適 | 完整方法多幾張（95% 範圍） |
| --- | ---: | ---: | --- |
| B0 純文字搜尋 | 1.85 | 57% | **+0.72**（+0.28 ～ +1.15） |
| B1 ＋ LLM 改寫查詢 | 2.00 | 55% | **+0.57**（+0.15 ～ +0.97） |
| B2 ＋ 標籤掛在梗圖上 | 2.55 | 65% | +0.03（−0.05 ～ +0.10） |
| B3 ＋ 標籤掛在用法上 | 2.50 | 65% | +0.07（−0.03 ～ +0.17） |
| **M 完整方法（＋往上找情境）** | **2.58** | **68%** | |
| EMO 只比情緒 | 2.30 | 62% | +0.28（−0.03 ～ +0.57） |
| NODECAY 往上找但不打折 | 2.55 | 68% | +0.03（0.00 ～ +0.07） |
| NOLLM 完整方法但不用 LLM | 1.98 | 60% | **+0.60**（+0.28 ～ +0.95） |

粗體表示 95% 範圍都大於 0。

- **有證據支持：**完整方法比純文字搜尋好；沒寫出意圖的 10 題也是（2.30 對 1.10）。進步來自在圖上比對概念和 LLM 解析。
- **沒有證據支持：**用法節點、往上找情境、打折能讓排序變好，或明顯贏過只比情緒。往上找有好有壞：完整方法比 B3 排得更前面或新進前 5 名的 15 組（13 題，都經過上位情境），7 組適合、2 組普通、6 組不適合（被擠掉的圖沒有算進去；整體差距 M 對 B3 +0.07，不穩定）。109 張裡只有 15 張有兩種用法，所以用法節點的價值目前在建模、推理和解釋。
- **限制：**只有一位評分者，而且是作者；題目由 AI 助理起草、組員檢查；40 題中 30 題直接寫出意圖，對會解析查詢的方法有利；成對題共用同一事件，彼此不獨立（bootstrap 以整題重抽）；沒有實際執行 SimMeme 或 MemeMatch。
- **比較的範圍：**B0 是用法文字的向量搜尋，文字裡本來就有情境、意圖、情緒的字，它缺的是圖上的概念比對；NOLLM 不只少了 LLM 解析，也少了改寫和對象判斷，不是只差一個因素。評估比的是檢索排序，不是生成的回答。LLM 解析的意圖命中 100%（至少一個在標準答案內），預測的意圖全都在可接受答案內是 37/40（92%）。

## 圖機器學習與發現

把知識圖譜當成無向圖，計算中心性，並用 Louvain 分出 12 個社群（節點和邊的種類一視同仁）。詳細結果在 [results/graph_ml/](results/graph_ml/)。

1. **同群的用法常有相同意圖，而且不是巧合。**同群用法和該群主要意圖相同的平均比例是 57%，隨機洗牌只有 41%。上位情境也高於隨機（50% 對 35%），所以不說「每個社群由一個意圖決定」。
2. **「吐槽」和「自嘲」是樞紐**（中介中心性 0.239、0.229），很多跨群的最短路徑經過它們。有 10 張圖的兩種用法意圖不同，最常見的是「對自己是自嘲、對別人是吐槽」；用法節點記得哪個意圖配哪個對象。
3. **正向用途是缺口。**自嘲 22、抱怨 19、吐槽 16；安慰 7、感謝 4、祝賀 1。
4. **可以從相似的梗圖預測新用法。**藏起一個已知情境再猜，前 10 名命中 63%（Hits@10，是對已知關係的回測，不是新建議的準確率；猜熱門情境 39%、隨機 18%）。建議仍要人工審核。

## 安裝

需要 Python 3.10 以上、Node.js 20 以上（含 npm）和 git。在 macOS、Linux 或 WSL 的終端機執行：

```bash
git clone https://github.com/Were789564/MemeGraph-public.git
cd MemeGraph-public

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# 語意搜尋需要的套件（Linux／WSL 的 CPU 版；macOS 去掉 --index-url 那段）
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install sentence-transformers

# 網頁
npm --prefix web ci
```

Windows PowerShell 請把啟用環境那行換成 `.venv\Scripts\Activate.ps1`。

第一次搜尋會自動下載 multilingual-E5-small 模型，需要網路，之後會使用快取。

確認安裝成功（不需要 key）：

```bash
python -m memegraph.validate      # 應顯示 0 errors
python -m pytest -q tests         # 應全部通過
```

## API key 與環境變數

**兩種 key 都是選用的。**不設定時，搜尋改用語意向量理解查詢、用範本寫理由；圖譜使用記憶體版。

| | 沒有 key | 有 OpenRouter key | 有 Neo4j 帳密 |
| --- | --- | --- | --- |
| 網頁和搜尋 | 可以 | 可以 | 可以 |
| 理解句子 | 較弱（意圖命中 68%） | 較好（意圖命中 100%） | — |
| 推薦理由 | 範本 | LLM 撰寫 | — |
| 分析、OWL、SPARQL、測試 | 可以 | 可以 | 可以 |
| Cypher 範例、匯入 AuraDB | 不行 | 不行 | 可以 |

要使用時，先複製範本：

```bash
cp .env.example .env
```

**OpenRouter（LLM）**
1. 到 <https://openrouter.ai> 註冊，在 Keys 頁面建立 key。
2. 在 `.env` 填入 `OPENROUTER_API_KEY`。
3. 執行 `python scripts/try_llm.py models` 列出目前的免費模型，選一個填入 `OPENROUTER_MODEL`。我們的結果使用 `nvidia/nemotron-3.5-super-vl:free`；免費模型可能下架，到時換一個即可。
4. 測試：`python scripts/try_llm.py "朋友考試考砸了，想安慰他"`，看到 `parse mode: llm_parse` 就成功。

免費帳號每天的請求次數有限（我們使用時是 50 次），一次搜尋大約用 2 次。

**Neo4j AuraDB（圖資料庫）**

不用 Neo4j 也能跑完整個網站（會用記憶體版的圖，結果相同）。要展示圖資料庫或跑 Cypher 範例時再設定：

1. **建立資料庫：**到 <https://console.neo4j.io> 註冊並登入，按 **New instance** → 選 **AuraDB Free** → 建立。畫面會跳出帳密並提供下載 `.txt` 檔，**密碼只顯示這一次**，請先下載。等狀態變成 **Running**（約 1–3 分鐘）。
2. **填入 `.env`：**打開剛下載的 `.txt`，把裡面的值填進 `.env`，並刪掉這四行開頭的 `# `：
   ```
   NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
   NEO4J_USERNAME=neo4j
   NEO4J_PASSWORD=（帳密檔裡的密碼）
   NEO4J_DATABASE=neo4j
   ```
3. **匯入資料：**`python -m memegraph.load_neo4j`。最後會印出各類節點和關係的數量（Meme 109、Usage 124），沒有 `ERROR` 開頭的行就是成功。這個指令可以重複執行，不會產生重複資料；加 `--wipe` 會先刪掉舊的 Meme／Usage／Concept 節點再匯入，`--check-only` 只做檢查不寫入。**請用這個專案專用的資料庫。**
4. **確認和記憶體版一致：**`python scripts/check_backend_parity.py`（唯讀）。
5. **讓網頁改用 Neo4j：**啟動 API 時不要加 `MEMEGRAPH_BACKEND=memory`（見[執行網頁](#執行網頁)）。打開 <http://127.0.0.1:8000/api/health>，看到 `"backend":"Neo4jBackend"` 就是正在用 Neo4j；顯示 `MemoryBackend` 表示沒連上，改用了記憶體版。
6. **在瀏覽器看圖：**在 AuraDB 主控台按 instance 的 **Query**（或 Open），用同一組帳密登入，貼上 Cypher 執行，例如：
   ```cypher
   // M123 的兩種用法和它們連到的概念（按結果可看圖）
   MATCH p = (:Meme {id: 'M123'})-[:HAS_USAGE]->(:Usage)-->(:Concept) RETURN p
   // 「考試表現不佳」往上的情境：學業表現不佳 → 表現不佳 → 遭遇挫折
   MATCH (:Situation {name: '考試表現不佳'})-[:BROADER*1..3]->(up) RETURN up.name
   ```
   節點類別是 `Meme`、`Usage`、`Situation`、`Intent`、`Emotion`（後三者也都是 `Concept`）；關係是 `HAS_USAGE`、`IN_SITUATION`、`HAS_INTENT`、`EXPRESSES_EMOTION`、`BROADER`。
7. **Cypher 範例：**`python scripts/cypher_examples.py` 會重跑 5 個範例並更新 [cypher_examples.md](results/neo4j/cypher_examples.md)。

免費版一段時間沒使用會自動暫停，連不上時到主控台按 **Resume**，等回到 Running 再試。

**其他變數**

| 變數 | 用途 |
| --- | --- |
| `MEMEGRAPH_BACKEND` | `memory` 用記憶體版的圖；預設 `neo4j`，連不上會自動改用記憶體版 |
| `OPENROUTER_REASONING` | `none`（預設）、`low`、`medium`、`high` |
| `MEMEGRAPH_LLM_CACHE` | 設為 `1` 會重用相同的 LLM 回覆，適合 demo 和測試 |

`.env` 已被 git 忽略，**不要上傳或分享**。

## 執行網頁

開兩個終端機，都在 repo 根目錄：

```bash
# 終端機 1：API（記憶體版的圖，不需要 Neo4j）
source .venv/bin/activate
MEMEGRAPH_BACKEND=memory uvicorn api.main:app --port 8000
#   已設定好 Neo4j 時改用這行：uvicorn api.main:app --port 8000

# 終端機 2：網頁
npm --prefix web run dev
```

等終端機 1 出現 `Application startup complete`、終端機 2 出現 `Local: http://localhost:5173/` 後，打開 <http://localhost:5173>，輸入「期中考考砸了，想找一張圖自嘲」。結束時在兩個終端機各按 Ctrl+C。

不想等 LLM（例如上台展示）：按右上角「Demo 模式」，搜尋和比較會直接顯示預先錄好的結果，見下面說明。

- **找梗圖：**先顯示前 5 張（可展開到 8 張）。每張有推薦理由、相符程度、總分，以及這個用法的標籤：和查詢對上的打勾，沒對上的變淡。經過上位情境找到時才畫出知識路徑。「分數怎麼來的？」列出語意和圖譜分數。可和傳統 RAG 並排比較（標出每張圖的意圖是否相符）；「進階選項」可切換方法或關掉推薦理由。
- **知識圖譜：**概念地圖、情境階層、完整圖，以及查詢後的推薦路徑。
- **本體與推理：**一個畫面、三個分頁：「推理」逐步顯示 M123 推理鏈，旁邊同步亮出用到的規則，並列出三元組數量與一致性；「本體設計」是本體圖和設計理由；「類別與屬性」列出類別、屬性和 Wikidata 對應。
- **資料：**來源、排除原因、概念分布、審核接受率。
- **圖分析：**一個畫面：左邊是四個發現和 12 個社群，中間是社群圖，右邊是中心性最高的概念。

右上角可切換中文／EN。按「Demo 模式」（或在任何網址加上 `&demo=1`）是給報告和錄影用的同一個網站：找梗圖和並排比較直接讀 `scripts/build_demo_snapshot.py` 事先用系統跑好的結果（`web/public/demo/snapshot.json`），不用等 LLM；只收錄「試試看」的 4 句，打其他句子會列出可點的句子。本體、圖譜、圖分析和梗圖頁仍即時讀 API。頂部標示「Demo 資料 · 日期錄製」，點開可看錄製時間、模型和版本。畫面底部的小控制列依序走 7 步（M123 推理鏈 → 一圖兩用法 → 安慰查詢 → 和傳統 RAG 比較 → 兩層多跳 → 圖譜上的路徑 → 圖分析），左右方向鍵或 PageUp／PageDown 切換，H 隱藏控制列方便錄影。API 文件在 <http://127.0.0.1:8000/docs>。

如果 8000 埠被占用，API 改用別的埠，並用 `MEMEGRAPH_API=http://127.0.0.1:8001 npm --prefix web run dev` 啟動網頁。

## 重現分析結果

以下都從根目錄執行，並先啟用 Python 環境。

| 指令 | 產生什麼 | 需要 |
| --- | --- | --- |
| `python scripts/kg_stats.py` | 資料統計 | — |
| `python scripts/graph_ml.py` | 中心性、社群、網路圖 | — |
| `python scripts/graph_insights.py` | 洗牌對照、新用法預測 | — |
| `python scripts/build_owl.py` | OWL 圖與推理結果 | — |
| `python scripts/sparql_examples.py` | SPARQL 範例 | — |
| `python scripts/make_figures.py` | 本體圖、架構圖 | — |
| `python scripts/compare_rag.py` | 5 題比較 | E5 模型；LLM 回覆已存在 repo |
| `python scripts/run_experiment.py score --split test` | 從已有的評分算出 40 題結果 | — |
| `python scripts/cypher_examples.py` | Cypher 範例 | Neo4j |
| `python scripts/build_demo_snapshot.py` | Demo 模式的 4 句範例結果；20 次 LLM 請求（已快取的回覆不重送），`--offline` 不用 LLM；檢查沒過就保留舊檔 | E5 模型 |
| `python scripts/demo_check.py --offline` | 檢查推薦理由；拿掉 `--offline` 會使用 LLM | E5 模型 |

**40 題盲評的其他步驟：**`gold`（核對標準答案）→ `parse`（解析查詢，需要 OpenRouter）→ `run`（產生評分頁）→ 在瀏覽器打開 `results/test/rate.html` 評分 → `score`。repo 已附上解析和評分，重算數字只需要 `score`。重跑 `parse` 的結果可能不同，因為 LLM 回覆會變。

**能重現到什麼程度：**從附上的資料可以完整重現分析、推理、評估分數和網頁。要從原始圖片重新抽取，則需要圖片的使用權、視覺 LLM 和人工審核，結果不會逐字相同。步驟見 [reproduce.md](docs/reproduce.md)。

## 常見問題

| 狀況 | 處理 |
| --- | --- |
| 網頁顯示無法連線 | 確認終端機 1 的 API 還在執行，而且埠號是 8000 |
| 第一次搜尋很慢 | 正在下載並載入 E5 模型，之後會變快 |
| 理由看起來像固定格式 | 沒有設定 LLM、額度用完或模型下架，系統改用範本；用 `try_llm.py` 檢查 |
| API 啟動後要等很久才有回應 | `.env` 的 Neo4j 網址連不上，系統會重試約一分鐘；設 `MEMEGRAPH_BACKEND=memory` 可略過 |
| `Neo4j unavailable` 警告 | 不影響使用，已自動改用記憶體版；不需要 Neo4j 時設 `MEMEGRAPH_BACKEND=memory` |
| Neo4j 原本可以用，現在連不上 | 免費版長時間沒用會暫停：到 <https://console.neo4j.io> 按 Resume |
| `load_neo4j` 顯示認證失敗 | `.env` 的帳密和帳密檔不一致，或那四行前面的 `# ` 沒刪掉 |
| `npm` 找不到或版本太舊 | 安裝 Node.js 20 以上（<https://nodejs.org>），用 `node -v` 確認 |
| `pip install torch` 失敗（macOS） | macOS 直接用 `python -m pip install torch`，不要加 `--index-url` |

## 專案結構

| 路徑 | 內容 |
| --- | --- |
| `memegraph/` | 核心程式：資料、圖譜比對、排序、LLM、搜尋 |
| `api/`、`web/` | FastAPI 後端、React 網頁 |
| `ontology/` | OWL 本體與 Wikidata 對齊 |
| `data/`、`extractions/`、`review/` | 最終資料、LLM 抽取紀錄、審核結果 |
| `prompts/` | 抽取、對應、關係的提示詞 |
| `queries/` | 測試題、標準答案、查詢解析 |
| `scripts/` | 建圖、分析、評估 |
| `results/` | 所有分析與評估輸出 |
| `docs/` | [本體設計](docs/ontology_design.md)、[重建步驟](docs/reproduce.md)、[Cypher 說明](docs/cypher_examples.md) |
| `tests/` | 自動測試 |

## 限制與權利

- 資料量小（109 張），偏向熱門梗圖，正向用途很少。
- 用法由 LLM 抽取、本組審核，沒有第二位獨立標註者；評估也只有一位評分者。
- LLM 的解析和理由每次可能不同；情境資料少時，可能只推薦到意圖相符的圖。
- **梗圖圖片的使用權未確認，只放在私人 repo，不可公開。**公開版由 `scripts/export_public.py` 匯出，不含圖片。
- 目前沒有選定軟體授權條款；第三方軟體依各自的授權。
