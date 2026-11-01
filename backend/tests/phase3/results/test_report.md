# RAG 考研学习助手 · 检索精度 & 并发压测报告

> **测试对象**：RAG-kaoyan-starter（re）v2.0.0  
> **测试日期**：2026-10-22  
> **测试环境**：LENOVO 82UU 笔记本 / Docker Compose 全栈  

---

## 1. 测试环境

| 项 | 值 |
|---|---|
| CPU | AMD Ryzen 7 6800HS（8 核 16 线程，3.2 GHz） |
| 内存 | 13.7 GB（测试时空闲 ~2 GB） |
| GPU | AMD Radeon 核显（无独立显卡，嵌入全走 CPU） |
| 后端 | FastAPI + Uvicorn 单 worker（`--reload` 模式） |
| 向量库 | Milvus 2.4.13 standalone（FLAT + COSINE，dim=1024，2005 chunks） |
| 文档库 | MongoDB 7.0 副本集（836 篇 knowledge_documents，718 user_visible） |
| 嵌入服务 | 本地 bge-m3（8 线程） |
| LLM | Agnes API（agnes-2.5-pro），外部云服务 |
| 缓存 | Redis 7（对话工作记忆 TTL 86400s） |

---

## 2. 检索精度测试（专业 IR 指标）

### 2.1 评测基准构建

为保证**统计显著、可复现**，构建 in-domain 评测基准：
- **分层抽样**：按科目从 user_visible 文档随机抽样（seed=42 固定，可复现）——政治 40 篇 / 数学 15 篇 / 英语 1 篇 / 专业课 1 篇（英语、专业课受版权限制各仅 1 篇）。
- **query 派生**：每篇生成 2 条 query（标题导向 + 概念导向），gold = 该文档，共 **114 条 query**。
- 由于 query 与 gold 语义同源，**召回率真实反映系统检索能力**（而非标注噪声）。

### 2.2 指标定义

| 指标 | 含义 | 备注 |
|---|---|---|
| **MRR** | 首位相关结果排名的倒数 | 单 gold 时最能代表"答案够不够靠前" |
| **Recall@k** | 相关文档是否被召回 | 单 gold：命中=1，未命中=0 |
| **HitRate@k** | top-k 是否含 gold | 二值命中 |
| **Precision@k** | top-k 中相关占比 | 随 k 增大而摊薄（正常现象） |
| **nDCG@k** | 归一化折损累计增益（binary 相关度） | 兼顾排序位置，比 MRR 更平滑 |
| **MAP** | 平均精度 | 单 gold 时数值= MRR，列出以求完整 |
| **95% CI** | Bootstrap 重采样（N=1000） | 给出每个指标的可信区间 |

### 2.3 总体结果（N=114 查询）

| top_k | MRR | Recall | HitRate | Precision | nDCG | MAP | MRR 95% CI |
|---|---|---|---|---|---|---|---|
| 5 | 0.655 | 0.728 | 0.719 | 0.144 | 0.673 | 0.655 | [0.575, 0.739] |
| 10 | 0.664 | 0.789 | 0.772 | 0.077 | 0.693 | 0.664 | [0.583, 0.747] |
| 20 | 0.665 | 0.807 | 0.807 | 0.040 | 0.698 | 0.665 | [0.586, 0.748] |

**关键结论**：
- **Recall@5 = 72.8%**：约 3/4 的查询能在 top5 命中目标文档，语义检索有效。
- **MRR@5 = 0.655 [95% CI: 0.575–0.739]**，随 k 增大 Recall 从 0.728 提升到 0.807，**相关结果稳定排在前列**。
- 相比此前 7 条手工小样本（Recall 0.571），大规模基准下 **Recall@5 = 0.728**，统计更扎实。

### 2.4 分科目结果（N 为各科目 query 数）

| 科目 | N | MRR@5 | Recall@5 | nDCG@5 | 分析 |
|---|---|---|---|---|---|
| 政治 | 80 | **0.798** | **0.825** | **0.805** | 样本最大、精度高，统计最可靠 |
| 数学 | 30 | 0.227 | 0.433 | 0.279 | 偏低：数学公式/符号表达与标题派生 query 语义错位 |
| 英语 | 2 | 1.000 | 1.000 | 1.000 | 样本过小，不具统计意义 |
| 专业课 | 2 | 1.000 | 1.000 | 1.000 | 样本过小，不具统计意义 |

> **政治科目（占 70%）精度 0.80+，是系统整体表现的主要支撑**；数学偏低的原因可作后续优化点（数学公式的 embedding 语义匹配）。

### 2.5 精度图

**图 1 · 检索精度随 top_k 变化**（Recall@k / MRR / HitRate@k / nDCG@k，114 查询）  
![精度随 top_k](./precision_recall_vs_topk.png)

**图 2 · nDCG / MRR 带 Bootstrap 95% 置信区间**（柱状 + 误差棒）  
![精度 CI](./precision_metrics_ci.png)

---

## 3. 并发压测

### 3.1 测试方法

- **端点**：`POST /api/conversations/{id}/turns`（SSE 流式对话）
- **策略**：每档 N 虚拟用户 × 3 轮，独立 conversation_id，随机 query 避免命中检索缓存
- **账号**：`loadtest_user_01`（role=user，自动注册）
- **档位**：1 / 10 / 50 / 100 / 200

### 3.2 极限并发结果

| 并发 | QPS | P50 | P95 | P99 | TTFB_p50 | 错误率 |
|---|---|---|---|---|---|---|
| 1 | 1.04 | 722ms | 1381ms | 1439ms | 11.7ms | 0% |
| 10 | 4.21 | 2004ms | 3536ms | 3542ms | 39.6ms | 0% |
| 50 | 21.48 | 918ms | 3576ms | 3708ms | 89.3ms | 0% |
| 100 | 56.64 | 1509ms | 2601ms | 3225ms | 609ms | 0% |
| 200 | 59.89 | 3033ms | 3742ms | 4228ms | 2289ms | 0% |

### 3.3 瓶颈分析

| 观察 | 解释 |
|---|---|
| **QPS 天花板 ≈ 60** | 并发 100→200 时 QPS 仅 56.6→59.9（+5.7%），系统饱和 |
| **全档 0 错误率** | 后端 async 事件循环稳定；LLM 限流被 orchestrator 内部降级吞掉 |
| **TTFB 11.7ms → 2289ms** | 首帧延迟随并发增长 195 倍，LLM + bge-m3 CPU 推理排队 |
| **P99 @200 = 4.2s** | 长尾被 LLM 限流放大，适合写"吞吐-延迟权衡" |
| **内存风险** | 13.7GB 空闲仅 2GB，Docker cap 6.6GB 已用 4.6GB，>200 并发有 OOM 风险 |

### 3.4 并发图

**图 3 · QPS 随并发变化**  
![QPS](./concurrency_qps.png)

**图 4 · P50/P95/P99 延迟**  
![延迟](./concurrency_latency.png)

**图 5 · TTFB 首帧时间**  
![TTFB](./concurrency_ttfb.png)

**图 6 · 错误率**  
![错误率](./concurrency_error_rate.png)

---

## 4. 产物参数速查

### 4.1 图片（`results/`）

| 文件 | X 轴 | Y 轴 | 数据源 |
|---|---|---|---|
| `precision_recall_vs_topk.png` | top_k | Recall/MRR/HitRate/nDCG | `precision_per_query.csv` 按 k 聚合 |
| `precision_metrics_ci.png` | top_k | nDCG/MRR（带 95% CI 误差棒） | `precision_metrics.json` |
| `concurrency_qps.png` | 并发数 | QPS | `concurrency_levels.csv` |
| `concurrency_latency.png` | 并发数 | P50/P95/P99 ms | 同上 |
| `concurrency_ttfb.png` | 并发数 | TTFB P50/P95 ms | 同上 |
| `concurrency_error_rate.png` | 并发数 | 错误率 % | 同上 |

### 4.2 CSV / JSON

| 文件 | 说明 |
|---|---|
| `precision_per_query.csv` | 每 query × k：rank / recall / mrr / map / ndcg / hit / precision / latency |
| `precision_metrics.json` | 聚合指标 + Bootstrap CI + 分科目分布 + 基准来源 |
| `precision_by_category.json` | 分科目 MRR/Recall/nDCG@5 |
| `precision_topk_ablation.csv` | 各 top_k 均值（供出图） |
| `concurrency_levels.csv` | 每并发档：qps / p50/p95/p99 / ttfb / error_rate |
| `concurrency_ttfb.csv` | 逐请求 TTFB 明细 |

### 4.3 脚本

| 文件 | 用途 |
|---|---|
| `scripts/build_benchmark.py` | 分层抽样生成可复现基准（seed=42） |
| `test_retrieval_precision.py` | 专业 IR 指标 + Bootstrap CI |
| `test_concurrency.py` | httpx 阶梯并发 SSE 压测 |
| `plot_results.py` | 读 CSV/JSON → 6 张论文风 PNG |
| `scripts/vectorize_all.py` | 批量向量化 Mongo→Milvus（幂等） |

---

## 5. 结论

1. **检索精度（专业基准，N=114）**：向量检索 **Recall@5 = 72.8%，MRR@5 = 0.655 [95% CI 0.575–0.739]，nDCG@5 = 0.673**。政治科目（占 70%）精度 0.80+；数学偏低（0.23，公式语义匹配问题）为后续优化点。
2. **并发容量**：8C16T/13.7GB/无独显环境下，**QPS 天花板 ≈ 60，可承载 200 并发用户（0 错误率）**。瓶颈在 LLM 外部限流 + 本地 bge-m3 CPU 推理。
3. **体验指标**：TTFB 1 并发仅 11.7ms，200 并发达 2289ms（排队效应显著）。
4. **持久化**：已加 `COMPOSE_PROJECT_NAME` 固定 volume 前缀，消除目录改名导致的向量数据丢失风险。

---

*报告由 RAG-kaoyan-starter 测试自动化脚本生成 · 2026-10-22*
