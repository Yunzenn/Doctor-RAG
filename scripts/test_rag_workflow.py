#!/usr/bin/env python3
"""
自动化 10 轮 RAG 工作流测试脚本

调用 FastGPT 工作流 API，依次发送 10 个患者用药问题，
提取回答和引用来源，保存结果到 demo_results.json。

使用方法:
    export FASTGPT_KEY=your_api_key
    export WORKFLOW_ID=your_workflow_id
    python test_rag_workflow.py

    # 可选：自定义 API 地址
    export FASTGPT_API_URL=http://localhost:3000/api/v1/chat/completions
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from tqdm import tqdm


def check_env():
    """检查必要的环境变量是否存在。"""
    required = ["FASTGPT_KEY", "WORKFLOW_ID"]
    missing = [var for var in required if not os.environ.get(var)]
    if missing:
        print(f"错误：缺少环境变量: {', '.join(missing)}")
        print("请设置后重试：")
        print("  export FASTGPT_KEY=your_api_key")
        print("  export WORKFLOW_ID=your_workflow_id")
        sys.exit(1)


def load_questions(questions_path: str = None) -> list:
    """从 JSON 文件加载问题列表。"""
    if questions_path is None:
        # 默认路径：脚本同级目录的 ../questions/patient_questions.json
        questions_path = Path(__file__).parent.parent / "questions" / "patient_questions.json"

    with open(questions_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["questions"]


def extract_sources(answer: str) -> list:
    """
    从回答中提取【引用来源】部分。

    返回来源列表，每个元素是一条来源字符串。
    """
    # 匹配【引用来源】后的内容
    pattern = r"【引用来源】\s*(.*?)(?=\n【|$)"
    match = re.search(pattern, answer, re.DOTALL)

    if not match:
        return []

    sources_text = match.group(1).strip()
    # 按 "- 来源" 分割
    sources = []
    for line in sources_text.split("\n"):
        line = line.strip()
        if line.startswith("-"):
            sources.append(line.lstrip("- ").strip())
        elif line and sources:
            # 续行，追加到最后一条来源
            sources[-1] += " " + line

    return sources


def call_fastgpt(question: str, api_url: str, api_key: str, workflow_id: str) -> str:
    """
    调用 FastGPT 工作流 API。

    Args:
        question: 用户问题
        api_url: FastGPT API 地址
        api_key: API 密钥
        workflow_id: 工作流 ID

    Returns:
        回答文本
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "chatId": f"test-{int(time.time())}",
        "stream": False,
        "detail": False,
        "variables": {
            "用户原始问题": question,
        },
        "messages": [
            {
                "role": "user",
                "content": question,
            }
        ],
    }

    # 如果提供了 workflow_id，添加到请求中
    if workflow_id:
        payload["workflowId"] = workflow_id

    response = requests.post(
        api_url,
        headers=headers,
        json=payload,
        timeout=120,
    )
    response.raise_for_status()

    result = response.json()

    # FastGPT 返回格式可能因版本不同而异
    # 常见格式: {"choices": [{"message": {"content": "..."}}]}
    # 或: {"responseData": [...]}
    if "choices" in result:
        return result["choices"][0]["message"]["content"]
    elif "responseData" in result:
        # 提取最后一个 AI 回复
        for item in reversed(result["responseData"]):
            if item.get("type") == "answer":
                return item.get("text", "")
        return json.dumps(result, ensure_ascii=False)
    else:
        return json.dumps(result, ensure_ascii=False)


def main():
    """主函数。"""
    check_env()

    api_key = os.environ["FASTGPT_KEY"]
    workflow_id = os.environ.get("WORKFLOW_ID", "")
    api_url = os.environ.get(
        "FASTGPT_API_URL",
        "http://localhost:3000/api/v1/chat/completions",
    )

    # 加载问题
    questions = load_questions()
    print(f"已加载 {len(questions)} 个问题")
    print(f"API 地址: {api_url}")
    print(f"工作流 ID: {workflow_id or '(未指定)'}")
    print("-" * 60)

    results = []

    # 逐轮测试
    for q in tqdm(questions, desc="测试进度", unit="轮"):
        round_num = q["round"]
        question = q["question"]
        q_type = q["type"]

        try:
            answer = call_fastgpt(question, api_url, api_key, workflow_id)
            sources = extract_sources(answer)

            results.append({
                "round": round_num,
                "type": q_type,
                "question": question,
                "answer": answer,
                "sources": sources,
                "status": "success",
            })

            # 打印摘要
            answer_preview = answer[:80].replace("\n", " ")
            tqdm.write(f"  第 {round_num} 轮 [{q_type}] | 来源数: {len(sources)} | {answer_preview}...")

        except requests.exceptions.RequestException as e:
            tqdm.write(f"  第 {round_num} 轮 [{q_type}] | 错误: {e}")
            results.append({
                "round": round_num,
                "type": q_type,
                "question": question,
                "answer": "",
                "sources": [],
                "status": f"error: {str(e)}",
            })

        # 轮次间隔，避免 API 限流
        time.sleep(1)

    # 保存结果
    output_path = Path(__file__).parent.parent / "demo_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("-" * 60)
    print(f"测试完成！结果已保存到: {output_path}")

    # 打印汇总
    success_count = sum(1 for r in results if r["status"] == "success")
    with_sources = sum(1 for r in results if r["sources"])
    print(f"成功: {success_count}/{len(results)}")
    print(f"有引用来源: {with_sources}/{len(results)}")


if __name__ == "__main__":
    main()
