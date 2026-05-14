#!/usr/bin/env python3
"""
引用准确性自动校验脚本

读取 demo_results.json（测试结果）和 chunks_export.json（知识库导出），
检查每个回答的引用来源是否存在于知识库中，并评估相关性。

使用方法:
    python check_citations.py
    python check_citations.py --results demo_results.json --chunks chunks_export.json
    python check_citations.py --threshold 0.25
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import jieba
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False

# 中文停用词（精简版）
STOPWORDS = set([
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人",
    "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去",
    "你", "会", "着", "没有", "看", "好", "自己", "这", "他", "她",
    "吗", "那", "被", "从", "把", "些", "之", "而", "其", "与",
    "对", "为", "以", "等", "但", "中", "或", "可以", "这个", "那个",
    "什么", "怎么", "如果", "因为", "所以", "但是", "虽然", "而且",
    "并且", "或者", "以及", "关于", "根据", "通过", "使用", "进行",
])


def tokenize(text: str) -> set:
    """
    对文本进行分词并去停用词。

    Args:
        text: 输入文本

    Returns:
        分词结果集合
    """
    if HAS_JIEBA:
        words = jieba.lcut(text)
    else:
        # 简单的按字符和标点分割（无 jieba 时的降级方案）
        words = re.findall(r"[一-鿿]+|[a-zA-Z]+|\d+", text)

    return set(w.strip() for w in words if w.strip() and w.strip() not in STOPWORDS and len(w.strip()) > 1)


def jaccard_similarity(set1: set, set2: set) -> float:
    """
    计算 Jaccard 相似度。

    Args:
        set1: 集合 1
        set2: 集合 2

    Returns:
        Jaccard 相似度 (0-1)
    """
    if not set1 or not set2:
        return 0.0
    intersection = set1 & set2
    union = set1 | set2
    return len(intersection) / len(union)


def extract_source_keywords(source_text: str) -> set:
    """
    从引用来源文本中提取关键词。

    Args:
        source_text: 引用来源字符串

    Returns:
        关键词集合
    """
    # 移除格式标记
    cleaned = re.sub(r"来源\s*\d*\s*[:：]\s*", "", source_text)
    cleaned = re.sub(r"段落位置[：:]\s*第?\s*\d+\s*段", "", cleaned)
    cleaned = re.sub(r"（\d{4}年?）", "", cleaned)

    return tokenize(cleaned)


def find_matching_chunk(source_keywords: set, chunks: list, threshold: float) -> tuple:
    """
    在知识库 chunks 中查找与引用来源最匹配的 chunk。

    Args:
        source_keywords: 引用来源的关键词集合
        chunks: 知识库 chunk 列表
        threshold: 相似度阈值

    Returns:
        (最佳匹配 chunk, 相似度分数) 或 (None, 0.0)
    """
    best_chunk = None
    best_score = 0.0

    for chunk in chunks:
        chunk_text = chunk.get("chunk_text", "")
        chunk_keywords = tokenize(chunk_text)
        score = jaccard_similarity(source_keywords, chunk_keywords)

        if score > best_score:
            best_score = score
            best_chunk = chunk

    if best_score >= threshold:
        return best_chunk, best_score
    return None, best_score


def check_single_round(result: dict, chunks: list, threshold: float) -> dict:
    """
    检查单轮回答的引用准确性。

    Args:
        result: 单轮测试结果
        chunks: 知识库 chunk 列表
        threshold: 相似度阈值

    Returns:
        检查结果字典
    """
    round_num = result.get("round", 0)
    sources = result.get("sources", [])
    answer = result.get("answer", "")

    if not sources:
        return {
            "round": round_num,
            "status": "missing",
            "symbol": "⚠️",
            "message": "引用缺失：回答中未包含任何引用来源",
            "details": [],
        }

    details = []
    all_valid = True

    for i, source in enumerate(sources, 1):
        source_keywords = extract_source_keywords(source)
        matched_chunk, score = find_matching_chunk(source_keywords, chunks, threshold)

        if matched_chunk:
            details.append({
                "source_index": i,
                "source_text": source,
                "status": "valid",
                "similarity": round(score, 3),
                "matched_title": matched_chunk.get("title", "未知"),
            })
        else:
            all_valid = False
            details.append({
                "source_index": i,
                "source_text": source,
                "status": "unmatched",
                "similarity": round(score, 3),
                "message": f"相似度 {score:.3f} 低于阈值 {threshold}",
            })

    if all_valid:
        return {
            "round": round_num,
            "status": "valid",
            "symbol": "✅",
            "message": f"引用准确：{len(sources)} 条来源均匹配成功",
            "details": details,
        }
    else:
        valid_count = sum(1 for d in details if d["status"] == "valid")
        return {
            "round": round_num,
            "status": "partial",
            "symbol": "❌",
            "message": f"引用错误：{valid_count}/{len(sources)} 条来源匹配",
            "details": details,
        }


def generate_report(check_results: list, output_path: str):
    """
    生成 Markdown 格式的校验报告。

    Args:
        check_results: 检查结果列表
        output_path: 报告输出路径
    """
    lines = [
        "# 引用准确性校验报告",
        "",
        f"共检查 {len(check_results)} 轮回答。",
        "",
        "---",
        "",
        "## 逐轮检查结果",
        "",
    ]

    valid_count = 0
    partial_count = 0
    missing_count = 0

    for result in check_results:
        symbol = result["symbol"]
        round_num = result["round"]
        message = result["message"]

        lines.append(f"### 第 {round_num} 轮 {symbol}")
        lines.append("")
        lines.append(f"- **状态**: {message}")
        lines.append("")

        if result["details"]:
            lines.append("- **来源详情**:")
            for detail in result["details"]:
                if detail["status"] == "valid":
                    lines.append(
                        f"  - 来源 {detail['source_index']}: ✅ "
                        f"相似度 {detail['similarity']:.3f} "
                        f"匹配章节: {detail['matched_title']}"
                    )
                else:
                    lines.append(
                        f"  - 来源 {detail['source_index']}: ❌ "
                        f"相似度 {detail['similarity']:.3f} "
                        f"{detail.get('message', '')}"
                    )
            lines.append("")

        if result["status"] == "valid":
            valid_count += 1
        elif result["status"] == "partial":
            partial_count += 1
        else:
            missing_count += 1

    # 总结
    lines.extend([
        "---",
        "",
        "## 总结",
        "",
        f"| 指标 | 数量 | 占比 |",
        f"|------|------|------|",
        f"| ✅ 引用准确 | {valid_count} | {valid_count / len(check_results) * 100:.1f}% |",
        f"| ❌ 引用错误 | {partial_count} | {partial_count / len(check_results) * 100:.1f}% |",
        f"| ⚠️ 引用缺失 | {missing_count} | {missing_count / len(check_results) * 100:.1f}% |",
        "",
        f"**总体准确率: {valid_count / len(check_results) * 100:.1f}%**",
        "",
    ])

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"报告已保存到: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="引用准确性自动校验",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--results",
        type=str,
        default="demo_results.json",
        help="测试结果文件路径（默认: demo_results.json）",
    )
    parser.add_argument(
        "--chunks",
        type=str,
        default="chunks_export.json",
        help="知识库导出文件路径（默认: chunks_export.json）",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.30,
        help="关键词重叠率阈值（默认: 0.30）",
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default="qc_report.md",
        help="报告输出路径（默认: qc_report.md）",
    )

    args = parser.parse_args()

    # 检查文件是否存在
    results_path = Path(args.results)
    chunks_path = Path(args.chunks)

    if not results_path.exists():
        print(f"错误：测试结果文件不存在: {results_path}")
        print("请先运行 test_rag_workflow.py 生成 demo_results.json")
        sys.exit(1)

    if not chunks_path.exists():
        print(f"错误：知识库导出文件不存在: {chunks_path}")
        print("请从 FastGPT 导出知识库并保存为 chunks_export.json")
        print("格式: [{\"chunk_text\": \"...\", \"title\": \"...\", \"source\": \"...\"}]")
        sys.exit(1)

    # 加载数据
    print(f"加载测试结果: {results_path}")
    with open(results_path, "r", encoding="utf-8") as f:
        results = json.load(f)

    print(f"加载知识库 chunks: {chunks_path}")
    with open(chunks_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    print(f"共 {len(results)} 轮回答, {len(chunks)} 个知识库 chunk")
    print(f"相似度阈值: {args.threshold}")
    print("-" * 60)

    # 逐轮检查
    check_results = []
    for result in results:
        round_num = result.get("round", 0)
        print(f"检查第 {round_num} 轮...", end=" ")

        check_result = check_single_round(result, chunks, args.threshold)
        check_results.append(check_result)

        print(f"{check_result['symbol']} {check_result['message']}")

    # 生成报告
    print("-" * 60)
    generate_report(check_results, args.output)

    # 打印汇总
    valid_count = sum(1 for r in check_results if r["status"] == "valid")
    print(f"\n总体准确率: {valid_count}/{len(check_results)} = {valid_count / len(check_results) * 100:.1f}%")


if __name__ == "__main__":
    main()
