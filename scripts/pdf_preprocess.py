#!/usr/bin/env python3
"""
PDF 结构化预处理脚本

使用 pymupdf 提取 PDF 文本，基于医学论文标题模式自动分割为结构化 chunk，
输出 CSV 文件供 FastGPT 知识库导入。

使用方法:
    python pdf_preprocess.py path/to/document.pdf
    python pdf_preprocess.py path/to/document.pdf -o output.csv
    python pdf_preprocess.py path/to/document.pdf --min-length 100
"""

import argparse
import csv
import re
import sys
from pathlib import Path

import fitz  # pymupdf


# 医学论文常见标题模式
SECTION_PATTERNS = [
    # 中文标题（带编号）
    r"^(?:(\d+\.?\d*)\s+)?(摘要|引言|前言|背景|目的|方法|结果|讨论|结论|参考文献)\s*$",
    # 英文标题（带编号）
    r"^(?:(\d+\.?\d*)\s+)?(Abstract|Introduction|Background|Methods?|Results?|Discussion|Conclusions?|References)\s*$",
    # 章节编号标题（如 "1. 引言" "2.1 方法"）
    r"^(\d+(?:\.\d+)*)\s+(.+)$",
    # 全大写英文标题
    r"^([A-Z][A-Z\s]{3,})$",
]

# 专家共识常见标题模式
CONSENSUS_PATTERNS = [
    r"^(前言|引言|摘要|背景)\s*$",
    r"^(正文|主要内容)\s*$",
    r"^(参考文献|参考)\s*$",
    r"^(\d+)\s*[、.]\s*(.+)$",  # "1、标题" 或 "1. 标题"
    r"^(（[一二三四五六七八九十]+）)\s*(.+)$",  # "（一）标题"
    r"^([一二三四五六七八九十]+)\s*[、.]\s*(.+)$",  # "一、标题"
]


def extract_text_from_pdf(pdf_path: str) -> list:
    """
    使用 pymupdf 提取 PDF 每一页的文本。

    Args:
        pdf_path: PDF 文件路径

    Returns:
        每页文本的列表
    """
    doc = fitz.open(pdf_path)
    pages = []
    for page in doc:
        text = page.get_text("text")
        pages.append(text)
    doc.close()
    return pages


def detect_section_title(line: str) -> str | None:
    """
    检测一行文本是否为章节标题。

    Args:
        line: 待检测的文本行

    Returns:
        检测到的标题文本，或 None
    """
    line = line.strip()
    if not line or len(line) > 100:  # 标题不应过长
        return None

    # 尝试所有模式
    for pattern in SECTION_PATTERNS + CONSENSUS_PATTERNS:
        match = re.match(pattern, line, re.IGNORECASE)
        if match:
            return line

    return None


def split_into_chunks(full_text: str, min_length: int = 50) -> list:
    """
    基于标题检测将文本分割为 chunk。

    Args:
        full_text: 完整文本
        min_length: 最小 chunk 长度（字符数）

    Returns:
        chunk 列表，每个元素为 {"title": str, "chunk_text": str}
    """
    lines = full_text.split("\n")
    chunks = []
    current_title = "文档开头"
    current_lines = []

    for line in lines:
        stripped = line.strip()

        # 检测是否为新章节标题
        detected_title = detect_section_title(stripped)

        if detected_title and stripped == detected_title:
            # 保存当前 chunk（如果内容足够长）
            if current_lines:
                text = "\n".join(current_lines).strip()
                if len(text) >= min_length:
                    chunks.append({
                        "title": current_title,
                        "chunk_text": text,
                    })
            # 开始新 chunk
            current_title = detected_title
            current_lines = []
        else:
            current_lines.append(line)

    # 保存最后一个 chunk
    if current_lines:
        text = "\n".join(current_lines).strip()
        if len(text) >= min_length:
            chunks.append({
                "title": current_title,
                "chunk_text": text,
            })

    return chunks


def process_pdf(pdf_path: str, min_length: int = 50) -> list:
    """
    处理 PDF 文件，提取并分割为结构化 chunk。

    Args:
        pdf_path: PDF 文件路径
        min_length: 最小 chunk 长度

    Returns:
        chunk 列表
    """
    pdf_name = Path(pdf_path).name
    print(f"正在提取 PDF 文本: {pdf_path}")

    pages = extract_text_from_pdf(pdf_path)
    full_text = "\n".join(pages)

    print(f"提取完成: {len(pages)} 页, {len(full_text)} 字符")
    print("正在按章节分割...")

    chunks = split_into_chunks(full_text, min_length)

    # 添加 source 字段
    for chunk in chunks:
        chunk["source"] = pdf_name

    print(f"分割完成: {len(chunks)} 个 chunk")
    return chunks


def save_to_csv(chunks: list, output_path: str):
    """
    将 chunk 保存为 CSV 文件。

    Args:
        chunks: chunk 列表
        output_path: 输出文件路径
    """
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["chunk_text", "title", "source"],
        )
        writer.writeheader()
        writer.writerows(chunks)

    print(f"已保存到: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="PDF 结构化预处理：提取文本并按章节分割为 chunk",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python pdf_preprocess.py consensus.pdf
  python pdf_preprocess.py consensus.pdf -o chunks.csv
  python pdf_preprocess.py consensus.pdf --min-length 100
        """,
    )

    parser.add_argument(
        "pdf_path",
        type=str,
        help="PDF 文件路径",
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="输出 CSV 文件路径（默认: 与 PDF 同名的 .csv 文件）",
    )
    parser.add_argument(
        "--min-length",
        type=int,
        default=50,
        help="最小 chunk 长度，低于此长度的 chunk 将被合并（默认: 50）",
    )

    args = parser.parse_args()

    # 检查文件是否存在
    if not Path(args.pdf_path).exists():
        print(f"错误：文件不存在: {args.pdf_path}")
        sys.exit(1)

    # 默认输出路径
    output_path = args.output or str(Path(args.pdf_path).with_suffix(".csv"))

    # 处理 PDF
    chunks = process_pdf(args.pdf_path, args.min_length)

    if not chunks:
        print("警告：未提取到任何 chunk，请检查 PDF 内容或调整 --min-length 参数")
        sys.exit(1)

    # 保存结果
    save_to_csv(chunks, output_path)

    # 打印统计
    print("\n--- 统计信息 ---")
    print(f"总 chunk 数: {len(chunks)}")
    avg_len = sum(len(c["chunk_text"]) for c in chunks) / len(chunks)
    print(f"平均 chunk 长度: {avg_len:.0f} 字符")
    titles = set(c["title"] for c in chunks)
    print(f"检测到的章节: {len(titles)} 个")
    for t in list(titles)[:10]:
        count = sum(1 for c in chunks if c["title"] == t)
        print(f"  - {t}: {count} 个 chunk")


if __name__ == "__main__":
    main()
