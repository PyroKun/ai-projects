# 智售后 · 企业级售后排障 Agent（RAG + Function Calling）

> 面向设备售后场景的闭环 Agent：**政策/故障问答走 RAG（带引用），查单改单走工具调用（受控执行）**。
> 重点不是"能对话"，而是**企业红线性能力**：二次确认、幂等、审计、越权拦截、状态机校验、无依据拒答。

---

## 一、这个项目补了什么

| 能力 | 实现 | 可验证方式 |
| --- | --- | --- |
| RAG 知识引擎（父子切片 + 混合检索 + 拒答） | `rag_engine.py` | `eval_rag.py` 三档对照 |
| 真实 Function Calling（非模拟） | `agent_core.py` | `api_smoke.py` |
| 高危写操作二次确认（状态机 + 重跑校验） | `agent_tools.py` | `verify_all.py` 5.x |
| 分布式幂等（唯一索引兜底） | `agent_tools.py` | `verify_all.py` 6.1 |
| 审计日志 append-only | `ticket_events` 表 | `verify_all.py` 9.x |
| 越权拦截（不泄露存在性） | `agent_tools.py` | `verify_all.py` 2.1 |
| 状态机校验（非法流转拒绝） | `LEGAL_TRANSITIONS` | `verify_all.py` 3.x |
| 主备模型 Fallback + 末级降级 | `agent_core._call_model` | 代码内置 |
| 工单归属与审计可视化 | `web_agent.py` | Streamlit 侧边栏 |

---

## 二、快速开始

```bash
# 1) 依赖（复用 02-rag-kb 的虚拟环境，已装齐）
E:\ai-projects\02-rag-kb\.venv\Scripts\pip.exe install -r requirements.txt

# 2) 建库（幂等，可重复执行）
E:\ai-projects\02-rag-kb\.venv\Scripts\python.exe init_db.py

# 3) 离线验收（不调大模型、不花钱）
E:\ai-projects\02-rag-kb\.venv\Scripts\python.exe verify_all.py

# 4) RAG 评测（三档对照）
E:\ai-projects\02-rag-kb\.venv\Scripts\python.exe eval_rag.py --dist

# 5) 真实 API 端到端（消耗少量额度）
E:\ai-projects\02-rag-kb\.venv\Scripts\python.exe api_smoke.py

# 6) 界面
E:\ai-projects\02-rag-kb\.venv\Scripts\python.exe -m streamlit run web_agent.py
```

**API Key**：读 `E:\ai-projects\.env` 里的 `DEEPSEEK_API_KEY`（`load_dotenv()` 会自动向上查找）。

**向量模型**：优先项目内 `models/`，其次 `FASTEMBED_CACHE_PATH`，再次复用 `../06-rag-service/models`，都没有则首次自动下载约 90MB。

---

## 三、检索三级对照（本项目实测）

```
组别              L1单路向量      L2混合检索      L3+过滤+兜底
G1常规            7/8  88%       8/8 100%       7/8  88%
G3专有名词         2/6  33%       4/6  67%       4/6  67%
G4数字条款         5/5 100%       5/5 100%       5/5 100%
G5否定条件         3/4  75%       4/4 100%       4/4 100%
G6多版本           2/4  50%       1/4  25%       4/4 100%
G8干扰             0/1   0%       0/1   0%       1/1 100%
合计              19/28 67.9%    22/28 78.6%    25/28 89.3%
```

**三档结论（面试可讲）**

1. **BM25 的收益集中在 G3 专有名词组**：33% → 67%。因为 `E1005`、`ZS-PP-800`、`KT-100` 这类 token embedding 没见过，只能靠字面匹配。
2. **元数据过滤的收益集中在 G6 多版本组**：L2 25% → L3 100%。过滤掉 `status=expired` 的旧版手册后，误召回旧参数的问题消失。
3. **L3 相对 L2 在 G6 有回退到 L2 的代价**：过滤会让"问旧版手册"这类问题失去目标——本项目的处理是把这类问题改为「现行版参数是什么」，business 上更正确。

> ⚠️ **诚实说明**：企业口径 62% → 79% → 91% 是在**企业自有语料**上的数字。本项目的 67.9% → 78.6% → 89.3% 是在**自建 35 题评测集**上的数字，**趋势一致但绝对值不可直接对比**。

### 拒答为什么不在检索层做

实测数据（`eval_rag.py --dist`）：

```
应答题 top1 余弦：min 0.456 / median 0.694 / max 0.796
应拒答 top1 余弦：min 0.394 / median 0.575 / max 0.690
两类重叠：是（应拒最高 0.690 > 应答最低 0.456）
```

**两类分数严重重叠，阈值切不干净**——这与 02-rag-kb 的 R0/R6 结论一致。
所以设计上：**检索层只做低分兜底（0.42 以下），真正的拒答由生成层提示词承担**（无依据就说未找到）。
`api_smoke.py` 第 2 项验证了生成层拒答：问「你们卖不卖机票」，模型明确拒绝且没有编造。

---

## 四、企业红线的实现细节

### 4.1 高危操作：模型只有建议权

```
用户要求改单 → 模型调用 update_ticket_status → 代码拦截，生成 confirm 记录
            → 界面弹确认卡片（用户点）→ 重跑业务校验 → 幂等 → 写库 → 审计
```

关键设计：
- **确认参数存在库里**，前端只回传 `confirm_id`，防止前端篡改参数。
- **确认后必须重跑业务校验**：用户点确认到实际执行之间可能过去几分钟，工单可能已被他人改动。
- **无 `confirm_id` 一律拒绝**：即使模型直接调工具也写不进去。

### 4.2 幂等

```python
idem_token = sha256(operator_id | action | ticket_id | confirm_id)[:32]
```

`idempotency_records.idem_token` 是主键 —— 重复插入直接触发 `IntegrityError`，这是幂等的权威兜底（Redis 可能因主从切换丢数据，唯一索引不会）。
重复提交时**返回原结果**而不是报错（符合幂等语义）。

### 4.3 越权拦截

- `operator_id` 由 Streamlit 会话生成（`OP-xxxxxx`），**不在模型的工具入参 Schema 里**。
- 查询/修改前校验工单归属；不匹配时返回"未找到工单"，**不区分「不存在」与「无权访问」**，防存在性泄露。

### 4.4 状态机

```
待处理 → 处理中 / 已解决 / 已挂起 / 已取消
处理中 → 已解决 / 已挂起
已挂起 → 处理中 / 已解决
已解决、已取消 → 终态
```

### 4.5 审计日志

`ticket_events` 只 INSERT，记录 `event_type / from_status / to_status / operator_id / idem_token / confirm_id / detail`。
包括**被拒绝的操作**（越权、非法流转、参数篡改）——这些恰恰是事后追责最需要的。

---

## 五、本地实现的降级说明（面试要主动讲）

| 企业实现 | 本项目实现 | 语义是否降级 |
| --- | --- | --- |
| PostgreSQL + pgvector | SQLite + numpy 手算余弦 | ❌ 无（用 06 的手写余弦思路） |
| Redis（幂等/确认/TTL） | SQLite 唯一索引 + 过期时间字段 | ❌ 无（UNIQUE 语义一致） |
| PG tsvector + BM25 | SQLite FTS5 内置 `bm25()` | ❌ 无（FTS5 是真 BM25） |
| Redis Lua 令牌桶限流 | 未实现 | 🔴 **有缺口** |
| SSE 流式输出 | 未实现（Streamlit 非流式） | 🔴 **有缺口** |
| Docker 容器化 | 未实跑 | 🔴 **有缺口** |

**没做的三项，面试要如实说「知道要做、本地没做」，不要含糊。**

---

## 六、目录

```
16-aftersales-agent/
├─ init_db.py            建表 + 迁移（operator_id / 审计 / 幂等 / 确认单）
├─ agent_tools.py        工具层 + 四条红线（状态机/越权/幂等/审计）+ 确认单管理
├─ agent_core.py         Agent 主循环（真实 Function Calling / 多工具 / Fallback）
├─ rag_engine.py         RAG 引擎（父子切片 / 混合检索 / 元数据过滤 / 拒答兜底）
├─ web_agent.py          Streamlit 界面（看板 + 审计 + 确认卡片）
├─ eval_set.jsonl        35 题评测集（按检索失败机制分组）
├─ eval_rag.py           三档对照评测
├─ verify_all.py         离线验收 18 项
├─ api_smoke.py          真实 API 端到端 7 项
├─ kb_corpus/            5 份设备手册语料（含旧版/干扰文档）
└─ requirements.txt
```

---

## 七、已知局限

1. **检索层拒答能力弱**：两类分数重叠，只能兜底；主责在生成层。
2. **G3 专有名词组仍有 33% 未命中**：部分错误码只出现在父块而子块未覆盖（切片粒度问题）。
3. **无 SSE / 限流 / Docker**：见第五节。
4. **单租户**：`tenant_id` 字段已预留但未做分区索引。
5. **Multi-tool 只串行执行**：模型一次返回多个 `tool_call` 时依次执行，未做并发。
