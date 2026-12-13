# -*- coding: utf-8 -*-
"""
rag_engine.py —— 企业级 RAG 知识引擎（本地可跑版）
================================================
给售后 Agent 提供「设备手册检索」能力。设计目标不是做得花，而是
**每一步都能说清数据形态、并且能用评测集量化效果**。

三级检索（对应 02-rag-kb 的 R0 / R2 / R6 三轮对照）：
    L1  vector   —— 单路向量检索（基线）
    L2  hybrid   —— 向量 + BM25，RRF 融合（专有名词/错误码靠这条救）
    L3  guarded  —— L2 + 元数据过滤（只查现行版）+ 无依据拒答

本地实现说明（面试要主动讲）：
    - 向量库：用 numpy 手算余弦，不依赖 FAISS（复用 06 的手写余弦思路）
    - BM25  ：SQLite FTS5 内置 bm25()，是真 BM25，不是简化版
    - 切片  ：父子切片 —— child 小（检索准）、parent 大（送模型上下文完整）
    - 模型  ：bge-small-zh-v1.5，本地 CPU 推理，首次需下载约 90MB
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

# ---------- 路径与环境（必须在 import fastembed 之前设好）----------
BASE_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BASE_DIR / "kb_corpus"
CACHE_DIR = BASE_DIR / ".kb_cache"
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

# 向量模型缓存：优先项目内 models/，其次环境变量，再次复用兄弟项目 06 的缓存，最后走默认下载
def _resolve_model_cache() -> str:
    local = BASE_DIR / "models"
    if local.is_dir():
        return str(local)
    env = os.getenv("FASTEMBED_CACHE_PATH")
    if env and Path(env).is_dir():
        return env
    sibling = BASE_DIR.parent / "06-rag-service" / "models"
    if sibling.is_dir():
        return str(sibling)
    return str(CACHE_DIR / "models")

os.environ["FASTEMBED_CACHE_PATH"] = _resolve_model_cache()

EMBED_MODEL = "BAAI/bge-small-zh-v1.5"

# ---------- 可调旋钮 ----------
CHILD_SIZE = 150          # child 块目标字数（检索单位）
CHILD_OVERLAP = 30
PARENT_MAX = 900          # parent 块上限字数（送模型的单位）

# L3 拒答阈值（已用 eval_rag.py 标定，不要照抄业界默认值）
# 🔴 标定结论：应答题 top1 最低 0.456，应拒答题 top1 最高 0.690 —— 两类严重重叠。
# 所以「阈值切干净」这条路走不通（与 02-rag-kb 的 R0/R6 结论一致）。
# 检索层阈值只做「纯噪声兜底」，真正的拒答靠生成层的提示词约束。
REJECT_ABS = 0.42         # 只拦明显无关的召回，不承担主要拒答职责


# ============================================================
# 0. 数据结构
# ============================================================
@dataclass
class Chunk:
    cid: int
    doc_id: str
    title_path: str
    content: str
    parent_id: int
    status: str = "current"      # current / expired


@dataclass
class Parent:
    pid: int
    doc_id: str
    title_path: str
    content: str
    status: str = "current"


# ============================================================
# 1. 读文档 + 父子切片
# ============================================================
_DOC_ID_RE = re.compile(r"文档编号：\s*([A-Z0-9\-]+)")
_EXPIRED_MARKERS = ("已废止", "旧版", "非正式制度文件", "不作为执行依据")


def _doc_status(text: str) -> str:
    """靠正文自述判断文档是否现行版 —— 这是元数据过滤的依据"""
    head = text[:400]
    if any(m in head for m in _EXPIRED_MARKERS):
        return "expired"
    return "current"


def _split_sections(text: str) -> list[tuple[str, str]]:
    """按 Markdown 二/三级标题切 section，返回 [(标题路径, 正文)]"""
    lines = text.split("\n")
    sections: list[tuple[str, str]] = []
    h1 = ""
    h2 = ""
    buf: list[str] = []

    def flush():
        body = "\n".join(buf).strip()
        if body:
            path = " > ".join(p for p in (h1, h2) if p)
            sections.append((path or "正文", body))

    for ln in lines:
        if ln.startswith("# ") and not ln.startswith("## "):
            flush(); buf = []
            h1 = ln[2:].strip(); h2 = ""
        elif ln.startswith("## "):
            flush(); buf = []
            h2 = ln[3:].strip()
        elif ln.startswith("### "):
            flush(); buf = []
            h2 = (h2 + " > " if h2 else "") + ln[4:].strip()
        else:
            buf.append(ln)
    flush()
    return sections


def _sliding(text: str, size: int, overlap: int) -> list[str]:
    """按字数滑窗切块（保留 overlap 防止关键句被切在两块之间）"""
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    out, step = [], max(1, size - overlap)
    for i in range(0, len(text), step):
        piece = text[i:i + size].strip()
        if piece:
            out.append(piece)
        if i + size >= len(text):
            break
    return out


def build_chunks() -> tuple[list[Parent], list[Chunk]]:
    """扫描 kb_corpus/ 建成 parent + child 两级"""
    parents: list[Parent] = []
    chunks: list[Chunk] = []
    pid = cid = 0
    for path in sorted(CORPUS_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc_id = (_DOC_ID_RE.search(raw).group(1) if _DOC_ID_RE.search(raw) else path.stem)
        status = _doc_status(raw)
        for title_path, body in _split_sections(raw):
            # 超长 section 再按字数切 parent，保证送模型的上下文不超预算
            for ptext in _sliding(f"{title_path}\n{body}", PARENT_MAX, 80):
                pid += 1
                parents.append(Parent(pid, doc_id, title_path, ptext, status))
                for ctext in _sliding(ptext, CHILD_SIZE, CHILD_OVERLAP):
                    cid += 1
                    chunks.append(Chunk(cid, doc_id, title_path, ctext, pid, status))
    return parents, chunks


# ============================================================
# 2. 向量化（本地 CPU，只跑一次，缓存到 .kb_cache）
# ============================================================
_embedder = None


def _get_embedder():
    global _embedder
    if _embedder is None:
        from fastembed import TextEmbedding
        _embedder = TextEmbedding(model_name=EMBED_MODEL, cache_dir=os.environ["FASTEMBED_CACHE_PATH"])
    return _embedder


def _embed(texts: list[str]):
    import numpy as np
    vecs = list(_get_embedder().embed(texts))
    arr = np.asarray(vecs, dtype="float32")
    # L2 归一化 —— 归一化后内积即余弦相似度
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return arr / norms


# ============================================================
# 3. 索引（内存级，启动时构建；向量有磁盘缓存）
# ============================================================
class KBIndex:
    def __init__(self) -> None:
        t0 = time.time()
        self.parents, self.chunks = build_chunks()
        self.pmap = {p.pid: p for p in self.parents}
        self.cmap = {c.cid: c for c in self.chunks}
        self._build_vectors()
        self._build_bm25()
        self.build_ms = round((time.time() - t0) * 1000)

    # ---- 向量索引 ----
    def _build_vectors(self):
        import numpy as np
        CACHE_DIR.mkdir(exist_ok=True)
        texts = [c.content for c in self.chunks]
        sig = f"{EMBED_MODEL}|{len(texts)}|{hash(tuple(texts)) & 0xFFFFFFFF}"
        vec_path = CACHE_DIR / "child_vecs.npy"
        sig_path = CACHE_DIR / "child_vecs.sig"
        if vec_path.exists() and sig_path.exists() and sig_path.read_text() == sig:
            self.vecs = np.load(vec_path)
        else:
            self.vecs = _embed(texts)
            np.save(vec_path, self.vecs)
            sig_path.write_text(sig)

    # ---- BM25 索引（SQLite FTS5，内存库）----
    def _build_bm25(self):
        import jieba
        self._jieba = jieba
        self.fts = sqlite3.connect(":memory:")
        self.fts.execute(
            "CREATE VIRTUAL TABLE child_fts USING fts5(cid UNINDEXED, tokens, tokenize='unicode61')"
        )
        rows = [(str(c.cid), self._tokenize(c.content)) for c in self.chunks]
        self.fts.executemany("INSERT INTO child_fts(cid, tokens) VALUES (?, ?)", rows)
        self.fts.commit()

    def _tokenize(self, text: str) -> str:
        # 写入与查询必须用同一个分词函数，否则 BM25 几乎不命中
        return " ".join(t for t in self._jieba.cut_for_search(text) if len(t.strip()) > 1)

    # ---- 三路检索 ----
    def _dense(self, query: str, k: int, allowed: set[int] | None):
        qv = _embed([query])[0]
        scores = self.vecs @ qv                      # 归一化后内积 = 余弦
        order = scores.argsort()[::-1]
        out = []
        for i in order:
            cid = self.chunks[i].cid
            if allowed is not None and cid not in allowed:
                continue
            out.append((cid, float(scores[i])))
            if len(out) >= k:
                break
        return out

    def _sparse(self, query: str, k: int, allowed: set[int] | None):
        toks = self._tokenize(query)
        if not toks:
            return []
        # FTS5 的 bm25() 返回负值，越小越相关 → 取反后再排序
        rows = self.fts.execute(
            "SELECT cid, bm25(child_fts) AS s FROM child_fts WHERE child_fts MATCH ? "
            "ORDER BY s LIMIT ?",
            (toks.replace(" ", " OR "), k * 3),
        ).fetchall()
        out = []
        for cid_s, s in rows:
            cid = int(cid_s)
            if allowed is not None and cid not in allowed:
                continue
            out.append((cid, -float(s)))
            if len(out) >= k:
                break
        return out

    def retrieve(self, query: str, level: str = "L3", top_k: int = 5) -> dict:
        """按 level 走不同检索策略，返回 hits + 是否拒答"""
        allowed = None
        if level == "L3":
            # 元数据过滤：只查现行版（对应 02 的 R6，把全命中 0.7 拉回 1.0）
            allowed = {c.cid for c in self.chunks if c.status == "current"}

        dense = self._dense(query, top_k, allowed)
        if level == "L1":
            fused = [(cid, sc, 0.0) for cid, sc in dense]
        else:
            sparse = self._sparse(query, top_k, allowed)
            rrf: dict[int, float] = {}
            for rank, (cid, _) in enumerate(dense):
                rrf[cid] = rrf.get(cid, 0) + 1.0 / (60 + rank + 1)
            for rank, (cid, _) in enumerate(sparse):
                rrf[cid] = rrf.get(cid, 0) + 1.0 / (60 + rank + 1)
            dmap = dict(dense)
            fused = [(cid, dmap.get(cid, 0.0), sc) for cid, sc in
                     sorted(rrf.items(), key=lambda x: -x[1])[:top_k]]

        rejected, reason = False, ""
        if level == "L3":
            if not fused:
                rejected, reason = True, "no_candidate"
            else:
                top = fused[0][1]
                if top < REJECT_ABS:
                    rejected, reason = True, f"low_score({top:.3f})"

        hits = []
        for cid, cos, rrf_s in fused:
            c = self.cmap.get(cid)
            if not c:
                continue
            p = self.pmap.get(c.parent_id)
            hits.append({
                "cid": cid,
                "doc_id": c.doc_id,
                "title_path": c.title_path,
                "score": round(cos, 4),        # 展示用余弦分（与 02 口径一致）
                "rrf": round(rrf_s, 6),
                "status": c.status,
                "child": c.content,
                "parent": p.content if p else c.content,
            })
        return {"hits": hits, "rejected": rejected, "reason": reason,
                "level": level, "allowed": len(allowed) if allowed else len(self.chunks)}


# ============================================================
# 4. 单例
# ============================================================
_INDEX: KBIndex | None = None


def get_index() -> KBIndex:
    global _INDEX
    if _INDEX is None:
        _INDEX = KBIndex()
    return _INDEX


# ============================================================
# 5. 给 Agent 用的工具函数
# ============================================================
def search_manual(query: str, top_k: int = 3) -> str:
    """
    检索设备手册，返回带引用的原文片段。
    没有依据时明确说"未找到"，绝不编造 —— 这是拒答在工具层的落点。
    """
    idx = get_index()
    r = idx.retrieve(query, level="L3", top_k=top_k)
    if r["rejected"] or not r["hits"]:
        return (f"知识库中未找到与「{query}」相关的可靠依据（{r['reason'] or '无匹配'}）。"
                f"请不要凭猜测回答，应转人工或要求客户提供更具体的信息。")

    parts = [f"检索到 {len(r['hits'])} 段相关原文（现行版手册）："]
    for i, h in enumerate(r["hits"], 1):
        parts.append(f"\n【参考资料{i}】（{h['doc_id']} · {h['title_path']} · 相似度 {h['score']}）\n{h['parent']}")
    parts.append("\n回答时必须标注来源，且只能依据以上资料。")
    return "\n".join(parts)


if __name__ == "__main__":
    idx = get_index()
    print(f"文档块：parent {len(idx.parents)} / child {len(idx.chunks)}，构建耗时 {idx.build_ms} ms")
    for q in ["E1003 液压油泄漏怎么处理", "液压系统保修多久", "你们卖不卖机票"]:
        r = idx.retrieve(q, "L3")
        flag = "拒答" if r["rejected"] else "作答"
        top = r["hits"][0] if r["hits"] else {}
        print(f"[{flag}] {q} → top={top.get('doc_id')} {top.get('title_path')} score={top.get('score')} {r['reason']}")
