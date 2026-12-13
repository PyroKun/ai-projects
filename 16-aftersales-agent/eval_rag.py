# -*- coding: utf-8 -*-
"""
eval_rag.py —— RAG 检索效果评测（对应方案里的 L1 / L2 / L3 三档对照）
=====================================================================
只用检索侧，不调生成模型、不花钱、可无限重跑。

判定规则（写死，避免主观）：
    应答题  —— top1 的 doc_id 在 gold_docs 内，且召回文本（child+parent）含关键词 kw
    应拒答题 —— 单列「检索层拦截率」参考值。检索层只做纯噪声兜底，
               真正的拒答由生成层提示词承担（阈值两类分数重叠，切不干净）。

用法：
    python eval_rag.py           # 三档 + 分组明细
    python eval_rag.py --dist    # 额外打印分数分布（标定阈值用）
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from rag_engine import get_index  # noqa: E402

EVAL_FILE = Path(__file__).resolve().parent / "eval_set.jsonl"


def load_cases() -> list[dict]:
    cases = []
    for line in EVAL_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def judge(case: dict, result: dict) -> tuple[bool, str]:
    """只判应答题；应拒答题单独统计"""
    hits = result["hits"]
    if result["rejected"]:
        return False, f"误拒({result['reason']})"
    if not hits:
        return False, "无召回"
    top = hits[0]
    if top["doc_id"] not in case["gold_docs"]:
        return False, f"召回错文档({top['doc_id']})"
    haystack = top["child"] + "\n" + top["parent"]
    if case["kw"] and case["kw"] not in haystack:
        return False, f"文档对但要点缺失({case['kw']})"
    return True, "命中"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", action="store_true", help="打印分数分布，用于标定阈值")
    args = ap.parse_args()

    cases = load_cases()
    answerable = [c for c in cases if not c["should_reject"]]
    rejectable = [c for c in cases if c["should_reject"]]

    idx = get_index()
    print(f"语料：parent {len(idx.parents)} / child {len(idx.chunks)}")
    print(f"评测集：{len(cases)} 题（应答题 {len(answerable)} / 应拒答 {len(rejectable)}）")
    print(f"模型缓存：{os.environ.get('FASTEMBED_CACHE_PATH')}\n")

    levels = ["L1", "L2", "L3"]
    groups = sorted({c["group"] for c in answerable})
    table: dict[str, dict[str, list[int]]] = {lv: defaultdict(lambda: [0, 0]) for lv in levels}
    rejects: dict[str, int] = {lv: 0 for lv in levels}
    fails: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    dist: list[tuple[str, bool, float]] = []

    for lv in levels:
        for case in answerable:
            r = idx.retrieve(case["query"], level=lv, top_k=5)
            ok, why = judge(case, r)
            table[lv][case["group"]][1] += 1
            if ok:
                table[lv][case["group"]][0] += 1
            else:
                fails[lv].append((case["qid"], case["query"], why))
        for case in rejectable:
            r = idx.retrieve(case["query"], level=lv, top_k=5)
            if r["rejected"]:
                rejects[lv] += 1
            if lv == "L3":
                dist.append((case["qid"], True, r["hits"][0]["score"] if r["hits"] else 0.0))
        if lv == "L3":
            for case in answerable:
                r = idx.retrieve(case["query"], level="L3", top_k=5)
                dist.append((case["qid"], False, r["hits"][0]["score"] if r["hits"] else 0.0))

    # ---------- 应答题命中率 ----------
    header = f"{'组别':<12}" + "".join(f"{lv:>12}" for lv in levels)
    print(header)
    print("-" * len(header))
    total = {lv: [0, 0] for lv in levels}
    for g in groups:
        row = f"{g:<12}"
        for lv in levels:
            hit, tot = table[lv].get(g, [0, 0])
            row += f"{hit}/{tot} ({hit / tot * 100:.0f}%)".rjust(12)
            total[lv][0] += hit
            total[lv][1] += tot
        print(row)
    print("-" * len(header))
    row = f"{'合计':<12}"
    for lv in levels:
        hit, tot = total[lv]
        row += f"{hit}/{tot} ({hit / tot * 100:.1f}%)".rjust(12)
    print(row)

    # ---------- 应拒答题的检索层拦截率（参考） ----------
    print(f"\n【应拒答题 · 检索层拦截率（参考值，不是最终拒答能力）】")
    for lv in levels:
        print(f"  {lv}: {rejects[lv]}/{len(rejectable)}"
              f"  —— 其余由生成层提示词拒答")

    # ---------- 未命中明细 ----------
    print("\n【应答题未命中明细】")
    for lv in levels:
        if not fails[lv]:
            print(f"  {lv}: 全部命中")
            continue
        print(f"  {lv}:")
        for qid, q, why in fails[lv]:
            print(f"    {qid} 「{q}」 → {why}")

    # ---------- 分数分布 ----------
    if args.dist:
        print("\n【L3 top1 余弦分布（标定阈值用）】")
        ans = sorted(s for _, rej, s in dist if not rej)
        rej = sorted(s for _, rej, s in dist if rej)
        if ans:
            print(f"  应答题：min {ans[0]:.3f} / median {ans[len(ans)//2]:.3f} / max {ans[-1]:.3f}")
        if rej:
            print(f"  应拒答：min {rej[0]:.3f} / median {rej[len(rej)//2]:.3f} / max {rej[-1]:.3f}")
        if ans and rej:
            overlap = "是" if rej[-1] > ans[0] else "否"
            print(f"  两类是否重叠：{overlap}（应拒最高 {rej[-1]:.3f} vs 应答最低 {ans[0]:.3f}）")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
