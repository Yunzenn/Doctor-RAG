#!/usr/bin/env python3
"""
Doctor RAG — 图形化控制台

双击运行即可使用，所有操作通过按钮完成。
打包为 exe 后无需 Python 环境。
"""

import json
import os
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path

# PyInstaller 打包后的路径处理
if getattr(sys, 'frozen', False):
    # exe 运行：数据文件在临时目录，用户文件在 exe 所在目录
    BUNDLE_DIR = Path(sys._MEIPASS)
    PROJECT_DIR = Path(sys.executable).parent
else:
    # 源码运行
    BUNDLE_DIR = Path(__file__).parent.resolve()
    PROJECT_DIR = BUNDLE_DIR

ENV_FILE = PROJECT_DIR / ".env"

# 将 scripts 目录加入 Python 路径（优先从 bundle 目录找）
sys.path.insert(0, str(BUNDLE_DIR / "scripts"))


# ─────────────────────────────────────────────
# 配置持久化
# ─────────────────────────────────────────────

def load_config() -> dict:
    """从 .env 文件加载配置。"""
    config = {
        "FASTGPT_KEY": "",
        "WORKFLOW_ID": "",
        "FASTGPT_API_URL": "http://localhost:3000/api/v1/chat/completions",
    }
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key in config:
                    config[key] = value
    return config


def save_config(config: dict):
    """保存配置到 .env 文件。"""
    lines = ["# Doctor RAG 配置文件", ""]
    for key, value in config.items():
        lines.append(f'{key}={value}')
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ─────────────────────────────────────────────
# 主 GUI
# ─────────────────────────────────────────────

class DoctorRAGGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Doctor RAG 控制台")
        self.root.geometry("800x650")
        self.root.minsize(700, 550)

        # 加载配置
        self.config = load_config()

        # 构建界面
        self._build_config_frame()
        self._build_button_frame()
        self._build_log_frame()
        self._build_status_bar()

        # 运行状态
        self.running = False

    # ── 界面构建 ──────────────────────────────

    def _build_config_frame(self):
        """配置输入区。"""
        frame = ttk.LabelFrame(self.root, text="FastGPT 配置", padding=10)
        frame.pack(fill="x", padx=10, pady=(10, 5))

        # API Key
        ttk.Label(frame, text="API Key:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.api_key_var = tk.StringVar(value=self.config["FASTGPT_KEY"])
        self.api_key_entry = ttk.Entry(frame, textvariable=self.api_key_var, show="*", width=50)
        self.api_key_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        # 显示/隐藏密码
        self.show_key_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame, text="显示", variable=self.show_key_var,
                         command=self._toggle_key_visibility).grid(row=0, column=2)

        # 工作流 ID
        ttk.Label(frame, text="工作流 ID:").grid(row=1, column=0, sticky="w", padx=(0, 5), pady=(5, 0))
        self.workflow_var = tk.StringVar(value=self.config["WORKFLOW_ID"])
        ttk.Entry(frame, textvariable=self.workflow_var, width=50).grid(
            row=1, column=1, columnspan=2, sticky="ew", pady=(5, 0))

        # API 地址
        ttk.Label(frame, text="API 地址:").grid(row=2, column=0, sticky="w", padx=(0, 5), pady=(5, 0))
        self.api_url_var = tk.StringVar(value=self.config["FASTGPT_API_URL"])
        ttk.Entry(frame, textvariable=self.api_url_var, width=50).grid(
            row=2, column=1, columnspan=2, sticky="ew", pady=(5, 0))

        frame.columnconfigure(1, weight=1)

    def _build_button_frame(self):
        """操作按钮区。"""
        frame = ttk.Frame(self.root, padding=(10, 5))
        frame.pack(fill="x")

        btn_style = ttk.Style()
        btn_style.configure("Big.TButton", font=("Microsoft YaHei", 10))

        ttk.Button(frame, text="▶ 运行 10 轮测试", style="Big.TButton",
                    command=self._run_test).pack(side="left", padx=(0, 5), ipady=4)
        ttk.Button(frame, text="📄 预处理 PDF", style="Big.TButton",
                    command=self._run_pdf_preprocess).pack(side="left", padx=(0, 5), ipady=4)
        ttk.Button(frame, text="✓ 校验引用", style="Big.TButton",
                    command=self._run_check_citations).pack(side="left", padx=(0, 5), ipady=4)
        ttk.Button(frame, text="📋 查看提示词",
                    command=self._show_prompts).pack(side="left", padx=(0, 5))
        ttk.Button(frame, text="❓ 查看问题",
                    command=self._show_questions).pack(side="left")

    def _build_log_frame(self):
        """日志输出区。"""
        frame = ttk.LabelFrame(self.root, text="运行日志", padding=5)
        frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(
            frame, wrap="word", font=("Consolas", 9), state="disabled"
        )
        self.log_text.pack(fill="both", expand=True)

        # 日志标签颜色
        self.log_text.tag_configure("success", foreground="#2e7d32")
        self.log_text.tag_configure("error", foreground="#c62828")
        self.log_text.tag_configure("info", foreground="#1565c0")
        self.log_text.tag_configure("warn", foreground="#ef6c00")

    def _build_status_bar(self):
        """底部状态栏。"""
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(self.root, textvariable=self.status_var,
                                relief="sunken", anchor="w", padding=(10, 3))
        status_bar.pack(fill="x", side="bottom")

    # ── 日志工具 ──────────────────────────────

    def log(self, message: str, tag: str = ""):
        """向日志区追加一行消息。"""
        self.log_text.config(state="normal")
        if tag:
            self.log_text.insert("end", message + "\n", tag)
        else:
            self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def clear_log(self):
        """清空日志。"""
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

    def set_status(self, text: str):
        """更新状态栏。"""
        self.status_var.set(text)

    # ── 配置工具 ──────────────────────────────

    def _toggle_key_visibility(self):
        self.api_key_entry.config(show="" if self.show_key_var.get() else "*")

    def _save_current_config(self):
        """保存当前输入框的配置。"""
        self.config["FASTGPT_KEY"] = self.api_key_var.get().strip()
        self.config["WORKFLOW_ID"] = self.workflow_var.get().strip()
        self.config["FASTGPT_API_URL"] = self.api_url_var.get().strip()
        save_config(self.config)

    def _check_config(self) -> bool:
        """检查配置是否完整。"""
        self._save_current_config()
        if not self.config["FASTGPT_KEY"]:
            messagebox.showwarning("配置缺失", "请输入 FastGPT API Key")
            return False
        if not self.config["WORKFLOW_ID"]:
            messagebox.showwarning("配置缺失", "请输入工作流 ID")
            return False
        return True

    # ── 操作：运行 10 轮测试 ──────────────────

    def _run_test(self):
        """启动 10 轮测试（后台线程）。"""
        if self.running:
            messagebox.showinfo("提示", "有任务正在运行，请等待完成")
            return
        if not self._check_config():
            return

        self.running = True
        self.clear_log()
        self.set_status("正在运行 10 轮测试...")
        self.log("启动 10 轮自动化测试", "info")
        self.log(f"API 地址: {self.config['FASTGPT_API_URL']}", "info")
        self.log("-" * 50, "info")

        thread = threading.Thread(target=self._test_worker, daemon=True)
        thread.start()

    def _test_worker(self):
        """测试工作线程。"""
        try:
            # 导入脚本模块
            from test_rag_workflow import load_questions, call_fastgpt, extract_sources

            questions = load_questions(str(BUNDLE_DIR / "questions" / "patient_questions.json"))
            self.root.after(0, self.log, f"已加载 {len(questions)} 个问题", "info")

            results = []
            for q in questions:
                round_num = q["round"]
                q_type = q["type"]
                question = q["question"]

                self.root.after(0, self.log, f"\n第 {round_num} 轮 [{q_type}]", "info")
                self.root.after(0, self.log, f"  问题: {question[:60]}...", "")
                self.root.after(0, self.set_status, f"正在测试第 {round_num}/{len(questions)} 轮...")

                try:
                    answer = call_fastgpt(
                        question,
                        self.config["FASTGPT_API_URL"],
                        self.config["FASTGPT_KEY"],
                        self.config["WORKFLOW_ID"],
                    )
                    sources = extract_sources(answer)

                    results.append({
                        "round": round_num,
                        "type": q_type,
                        "question": question,
                        "answer": answer,
                        "sources": sources,
                        "status": "success",
                    })

                    tag = "success" if sources else "warn"
                    self.root.after(0, self.log,
                                    f"  ✅ 完成 | 引用来源: {len(sources)} 条", tag)

                except Exception as e:
                    results.append({
                        "round": round_num,
                        "type": q_type,
                        "question": question,
                        "answer": "",
                        "sources": [],
                        "status": f"error: {e}",
                    })
                    self.root.after(0, self.log, f"  ❌ 错误: {e}", "error")

                time.sleep(1)

            # 保存结果
            output_path = PROJECT_DIR / "demo_results.json"
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)

            # 汇总
            success = sum(1 for r in results if r["status"] == "success")
            with_sources = sum(1 for r in results if r["sources"])
            self.root.after(0, self.log, "\n" + "=" * 50, "info")
            self.root.after(0, self.log,
                            f"测试完成! 成功: {success}/{len(results)}, 有引用: {with_sources}/{len(results)}",
                            "success")
            self.root.after(0, self.log, f"结果已保存到: {output_path}", "info")
            self.root.after(0, self.set_status,
                            f"测试完成 ({with_sources}/{len(results)} 有引用)")

        except Exception as e:
            self.root.after(0, self.log, f"运行失败: {e}", "error")
            self.root.after(0, self.set_status, "测试失败")
        finally:
            self.running = False

    # ── 操作：预处理 PDF ─────────────────────

    def _run_pdf_preprocess(self):
        """弹出文件选择并预处理 PDF。"""
        if self.running:
            messagebox.showinfo("提示", "有任务正在运行，请等待完成")
            return

        pdf_path = filedialog.askopenfilename(
            title="选择 PDF 文件",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")],
        )
        if not pdf_path:
            return

        self.running = True
        self.clear_log()
        self.set_status("正在预处理 PDF...")
        self.log(f"选择文件: {pdf_path}", "info")

        thread = threading.Thread(target=self._pdf_worker, args=(pdf_path,), daemon=True)
        thread.start()

    def _pdf_worker(self, pdf_path: str):
        """PDF 预处理工作线程。"""
        try:
            from pdf_preprocess import process_pdf, save_to_csv

            self.root.after(0, self.log, "正在提取文本...", "info")
            chunks = process_pdf(pdf_path, min_length=50)

            if not chunks:
                self.root.after(0, self.log, "未提取到任何 chunk，请检查 PDF", "error")
                self.root.after(0, self.set_status, "预处理失败：无内容")
                return

            # 保存 CSV
            output_path = str(Path(pdf_path).with_suffix(".csv"))
            save_to_csv(chunks, output_path)

            # 统计
            avg_len = sum(len(c["chunk_text"]) for c in chunks) / len(chunks)
            self.root.after(0, self.log, f"\n--- 统计 ---", "info")
            self.root.after(0, self.log, f"总 chunk 数: {len(chunks)}", "success")
            self.root.after(0, self.log, f"平均长度: {avg_len:.0f} 字符", "")
            self.root.after(0, self.log, f"已保存到: {output_path}", "info")
            self.root.after(0, self.set_status, f"预处理完成: {len(chunks)} 个 chunk")

        except Exception as e:
            self.root.after(0, self.log, f"预处理失败: {e}", "error")
            self.root.after(0, self.set_status, "预处理失败")
        finally:
            self.running = False

    # ── 操作：校验引用 ───────────────────────

    def _run_check_citations(self):
        """校验引用准确性。"""
        if self.running:
            messagebox.showinfo("提示", "有任务正在运行，请等待完成")
            return

        results_path = PROJECT_DIR / "demo_results.json"
        chunks_path = PROJECT_DIR / "chunks_export.json"

        if not results_path.exists():
            messagebox.showwarning("文件缺失",
                                    f"未找到 demo_results.json\n请先运行 10 轮测试")
            return
        if not chunks_path.exists():
            messagebox.showwarning("文件缺失",
                                    f"未找到 chunks_export.json\n请从 FastGPT 导出知识库并放到项目目录")
            return

        self.running = True
        self.clear_log()
        self.set_status("正在校验引用...")
        self.log("开始校验引用准确性", "info")

        thread = threading.Thread(target=self._check_worker, daemon=True)
        thread.start()

    def _check_worker(self):
        """引用校验工作线程。"""
        try:
            from check_citations import (
                load_questions as _unused,
                tokenize, jaccard_similarity,
                extract_source_keywords, find_matching_chunk,
                check_single_round, generate_report,
            )

            # 加载数据
            results_path = PROJECT_DIR / "demo_results.json"
            chunks_path = PROJECT_DIR / "chunks_export.json"

            with open(results_path, "r", encoding="utf-8") as f:
                results = json.load(f)
            with open(chunks_path, "r", encoding="utf-8") as f:
                chunks = json.load(f)

            self.root.after(0, self.log,
                            f"加载 {len(results)} 轮结果, {len(chunks)} 个 chunk", "info")

            threshold = 0.30
            check_results = []

            for result in results:
                round_num = result.get("round", 0)
                check_result = check_single_round(result, chunks, threshold)
                check_results.append(check_result)

                tag = "success" if check_result["status"] == "valid" else (
                    "warn" if check_result["status"] == "missing" else "error")
                self.root.after(0, self.log,
                                f"第 {round_num} 轮 {check_result['symbol']} {check_result['message']}",
                                tag)
                self.root.after(0, self.set_status,
                                f"校验第 {round_num}/{len(results)} 轮...")

            # 生成报告
            report_path = str(PROJECT_DIR / "qc_report.md")
            generate_report(check_results, report_path)

            valid = sum(1 for r in check_results if r["status"] == "valid")
            self.root.after(0, self.log, "\n" + "=" * 50, "info")
            self.root.after(0, self.log,
                            f"校验完成! 准确率: {valid}/{len(check_results)} = {valid / len(check_results) * 100:.1f}%",
                            "success")
            self.root.after(0, self.log, f"报告已保存到: {report_path}", "info")
            self.root.after(0, self.set_status,
                            f"校验完成 (准确率 {valid / len(check_results) * 100:.0f}%)")

        except Exception as e:
            self.root.after(0, self.log, f"校验失败: {e}", "error")
            self.root.after(0, self.set_status, "校验失败")
        finally:
            self.running = False

    # ── 操作：查看提示词 ─────────────────────

    def _show_prompts(self):
        """在新窗口展示 FastGPT 提示词。"""
        win = tk.Toplevel(self.root)
        win.title("FastGPT 节点提示词")
        win.geometry("700x600")

        notebook = ttk.Notebook(win)
        notebook.pack(fill="both", expand=True, padx=5, pady=5)

        prompts_dir = BUNDLE_DIR / "fastgpt_prompts"
        files = [
            ("节点1: 问题预处理", "node1_preprocess.md"),
            ("节点2: 答案生成", "node2_answer_gen.md"),
            ("节点3: 引用校验", "node3_citation_check.md"),
        ]

        for title, filename in files:
            frame = ttk.Frame(notebook)
            notebook.add(frame, text=title)

            filepath = prompts_dir / filename
            content = filepath.read_text(encoding="utf-8") if filepath.exists() else "文件不存在"

            text_widget = scrolledtext.ScrolledText(frame, wrap="word", font=("Microsoft YaHei", 10))
            text_widget.insert("1.0", content)
            text_widget.config(state="disabled")
            text_widget.pack(fill="both", expand=True)

            # 复制按钮
            def make_copy_func(tw):
                def copy():
                    win.clipboard_clear()
                    win.clipboard_append(tw.get("1.0", "end"))
                    messagebox.showinfo("提示", "已复制到剪贴板", parent=win)
                return copy

            btn_frame = ttk.Frame(frame)
            btn_frame.pack(fill="x", padx=5, pady=2)
            ttk.Button(btn_frame, text="📋 复制全部内容",
                        command=make_copy_func(text_widget)).pack(side="right")

    # ── 操作：查看问题列表 ───────────────────

    def _show_questions(self):
        """在新窗口展示 10 轮问题。"""
        win = tk.Toplevel(self.root)
        win.title("10 轮患者用药问题")
        win.geometry("650x500")

        questions_path = BUNDLE_DIR / "questions" / "patient_questions.md"
        content = questions_path.read_text(encoding="utf-8") if questions_path.exists() else "文件不存在"

        text_widget = scrolledtext.ScrolledText(win, wrap="word", font=("Microsoft YaHei", 10))
        text_widget.insert("1.0", content)
        text_widget.config(state="disabled")
        text_widget.pack(fill="both", expand=True, padx=5, pady=5)

    # ── 启动 ─────────────────────────────────

    def run(self):
        self.root.mainloop()


# ─────────────────────────────────────────────
# 入口
# ─────────────────────────────────────────────

if __name__ == "__main__":
    try:
        app = DoctorRAGGUI()
        app.run()
    except Exception as e:
        import traceback
        # 启动失败时弹出错误窗口
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "启动错误",
            f"Doctor RAG 启动失败:\n\n{e}\n\n{traceback.format_exc()}"
        )
        root.destroy()
