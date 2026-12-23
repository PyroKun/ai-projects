# -*- coding: utf-8 -*-
"""
rag_core.py —— 设备手册检索核心（可独立运行，不依赖 LangChain / FAISS）
=====================================================================
初版问题：app_mfg.py 依赖 langchain_community + FAISS，而这两个包在本机
Python 3.13 环境装不上（faiss-cpu 无稳定 wheel），导致项目根本无法启动。

改为 fastembed + numpy 手算余弦（与 16-aftersales-agent 同一套做法）：
    - 向量模型 bge-small-zh-v1.5，本地 CPU 推理
    - 切块按「报错条目」切，而不是按字数硬切 —— 一条故障就是一个语义单元
    - 检索带相似度与来源，低分可拒答
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
MANUAL_PATH = BASE_DIR / "equipment_manual.txt"
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


def _writable_dir(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


# 云端 /mount/src 只读：项目内缓存不可写时退到系统临时目录（重启后清空，演示够用）
CACHE_DIR = (
    BASE_DIR / ".mfg_cache"
    if _writable_dir(BASE_DIR / ".mfg_cache")
    else Path(tempfile.gettempdir()) / "mfg_cache"
)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

EMBED_MODEL = "BAAI/bge-small-zh-v1.5"

# 拒答阈值：只做「纯噪声兜底」，不承担拒答主责。
# 实测（eval_mfg.py + 真实查询抽样）：域内最低 0.493（"YAG-300 冒烟报 E01"）
# 与域外最高 0.493（"你们能修冰箱吗"）完全重叠 → 阈值切不干净。
# 与 16-aftersales-agent 的结论一致：真正的拒答靠生成层提示词（资料没有就说未找到）。
MIN_SCORE = 0.45

# 型号别名：查询里出现具体型号时，只在对应型号的块里检索（元数据过滤）
MODEL_CODES = ("YAG-300", "YAG-500", "AD-500", "CNC-850", "FZ-200")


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


@dataclass
class Chunk:
    cid: int
    model: str          # 设备型号 / 章节
    title: str          # 故障代码与标题
    text: str


# ============================================================
# 1. 切块：按「报错条目」切，一条故障一个块
# ============================================================
def load_chunks(path: Path = MANUAL_PATH) -> list[Chunk]:
    raw = path.read_text(encoding="utf-8")
    chunks: list[Chunk] = []
    current_model = "通用"
    cid = 0

    # 以「【设备型号】xxx」「【通用xxx】」为分段，段内以「1. 报错 X：」为条目
    for block in re.split(r"\n(?=【)", raw):
        head = re.match(r"【([^】]+)】\s*(.*)", block.strip())
        if head:
            tag, rest = head.group(1), head.group(2).strip()
            if tag == "设备型号":
                current_model = rest or "未命名设备"
            elif tag.startswith("通用"):
                current_model = tag
            # 其余标签（如「常见故障代码及处理」）不改变当前型号归属
        # 段内条目
        parts = re.split(r"\n(?=\d+\.\s)", block)
        for p in parts:
            text = p.strip()
            if not text or text.startswith("【"):
                # 段落标题本身并入下一个条目即可，跳过
                continue
            title = text.split("\n")[0][:40]
            cid += 1
            chunks.append(Chunk(cid, current_model, title, f"【{current_model}】\n{text}"))
    return chunks


# ============================================================
# 2. 向量索引
# ============================================================
class ManualIndex:
    def __init__(self) -> None:
        self.chunks = load_chunks()
        self._build()

    def _build(self) -> None:
        from fastembed import TextEmbedding

        CACHE_DIR.mkdir(exist_ok=True)
        texts = [c.text for c in self.chunks]
        sig = f"{EMBED_MODEL}|{len(texts)}|{hash(tuple(texts)) & 0xFFFFFFFF}"
        vec_path = CACHE_DIR / "chunks.npy"
        sig_path = CACHE_DIR / "chunks.sig"

        if vec_path.exists() and sig_path.exists() and sig_path.read_text() == sig:
            self.vecs = np.load(vec_path)
            self._embedder = TextEmbedding(
                model_name=EMBED_MODEL, cache_dir=os.environ["FASTEMBED_CACHE_PATH"])
            return

        self._embedder = TextEmbedding(
            model_name=EMBED_MODEL, cache_dir=os.environ["FASTEMBED_CACHE_PATH"])
        arr = np.asarray(list(self._embedder.embed(texts)), dtype="float32")
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.vecs = arr / norms
        np.save(vec_path, self.vecs)
        sig_path.write_text(sig)

    def _embed_query(self, q: str) -> np.ndarray:
        v = np.asarray(list(self._embedder.embed([q])), dtype="float32")[0]
        n = np.linalg.norm(v)
        return v / (n or 1.0)

    def search(self, query: str, top_k: int = 4) -> dict:
        """返回 {hits, rejected, reason}；hits 带 型号/标题/分数/原文"""
        if not query.strip():
            return {"hits": [], "rejected": True, "reason": "empty_query"}

        qv = self._embed_query(query)
        scores = self.vecs @ qv

        # 元数据过滤：查询点名了型号，就只在型号命中或通用块里检索
        allowed = None
        hit_models = [m for m in MODEL_CODES if m in query.upper()]
        if hit_models:
            allowed = {i for i, c in enumerate(self.chunks)
                       if any(m in c.model for m in hit_models) or c.model.startswith("通用")}

        order = [i for i in scores.argsort()[::-1] if allowed is None or i in allowed][:top_k]
        hits = [{
            "score": round(float(scores[i]), 4),
            "model": self.chunks[i].model,
            "title": self.chunks[i].title,
            "text": self.chunks[i].text,
        } for i in order]

        rejected, reason = False, ""
        if not hits:
            rejected, reason = True, "no_candidate"
        elif hits[0]["score"] < MIN_SCORE:
            rejected, reason = True, f"low_score({hits[0]['score']})"
        return {"hits": hits, "rejected": rejected, "reason": reason}


_INDEX: ManualIndex | None = None


def get_index() -> ManualIndex:
    global _INDEX
    if _INDEX is None:
        _INDEX = ManualIndex()
    return _INDEX


def build_context(query: str, top_k: int = 4) -> tuple[str, list[dict], bool]:
    """给生成层用：返回 (拼接后的参考资料, 命中列表, 是否拒答)"""
    r = get_index().search(query, top_k=top_k)
    if r["rejected"]:
        return "", [], True
    ctx = "\n\n".join(
        f"【资料{i}】（{h['model']} · {h['title']} · 相似度 {h['score']}）\n{h['text']}"
        for i, h in enumerate(r["hits"], 1)
    )
    return ctx, r["hits"], False


if __name__ == "__main__":
    idx = get_index()
    print(f"手册切块：{len(idx.chunks)} 条")
    for q in ["YAG-300 报 E01 怎么处理", "CNC-850 主轴过热", "你们能修冰箱吗"]:
        r = idx.search(q)
        flag = "拒答" if r["rejected"] else "命中"
        top = r["hits"][0] if r["hits"] else {}
        print(f"[{flag}] {q} → {top.get('model')} | {top.get('title')} | {top.get('score')}")
