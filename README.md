# Doctor RAG — 患者用药咨询 RAG Demo

基于 FastGPT 的患者用药咨询 RAG 工作流，利用《山东省超药品说明书用药专家共识》PDF 作为知识库，连续回答 10 轮氯吡格雷延伸问题，自动引用文献段落。

## 项目结构

```
doctor-rag-demo/
├── gui.py                        # 图形界面主程序（双击运行或打包为 exe）
├── setup_and_build.bat           # 一键安装依赖 + 打包 exe
├── fastgpt_prompts/              # FastGPT 工作流节点提示词
│   ├── node1_preprocess.md       # 节点1：问题预处理
│   ├── node2_answer_gen.md       # 节点2：答案生成（主系统提示词）
│   ├── node3_citation_check.md   # 节点3：引用格式校验
│   └── fastgpt_prompts.json      # 三个节点提示词的 JSON 版本
│
├── questions/                    # 10 轮患者问题
│   ├── patient_questions.md      # Markdown 版（人工阅读）
│   └── patient_questions.json    # JSON 版（脚本读取）
│
├── scripts/                      # 辅助脚本
│   ├── test_rag_workflow.py      # 自动化 10 轮测试
│   ├── pdf_preprocess.py         # PDF 结构化预处理
│   ├── check_citations.py        # 引用准确性校验
│   ├── docker-compose.override.yml  # Docker 配置
│   └── requirements.txt          # 脚本依赖
│
├── docs/                         # 文档
│   ├── demo_narration.md         # 演示视频解说词（5分钟）
│   └── trae_spec_prompts.md      # Trae Spec 辅助提示词
│
└── README.md
```

## 快速开始（三种方式）

### 方式一：直接下载 exe（最简单，无需任何环境）

从本仓库根目录下载 `Doctor_RAG_Demo.exe`（约 260MB，通过 Git LFS 存储），双击即可运行。

> 如果你通过 `git clone` 获取仓库，exe 文件会自动通过 Git LFS 下载。也可以在 GitHub 页面直接点击下载。

### 方式二：图形界面（需要 Python 环境）

```bash
pip install -r scripts/requirements.txt
python gui.py
```

### 方式三：自行打包 exe

```bash
# 双击运行一键打包脚本
setup_and_build.bat
```

打包完成后，双击 `dist/Doctor_RAG_Demo.exe` 即可使用。

界面功能：
- 输入 API Key、工作流 ID（自动保存，下次无需重填）
- 点击「运行 10 轮测试」自动执行全部问答
- 点击「预处理 PDF」选择文件并分割
- 点击「校验引用」检查回答引用准确性
- 点击「查看提示词」/「查看问题」浏览内容并一键复制

### 方式二：命令行（适合开发者）

### 1. 安装脚本依赖

```bash
pip install -r scripts/requirements.txt
```

### 2. 配置 FastGPT

1. 部署 FastGPT（Docker Compose）
2. 创建知识库，导入《山东省超药品说明书用药专家共识》PDF
3. 创建工作流，按 `fastgpt_prompts/` 中的提示词配置三个节点
4. 获取 API Key 和工作流 ID

### 3. 运行自动化测试

```bash
export FASTGPT_KEY=your_api_key
export WORKFLOW_ID=your_workflow_id
python scripts/test_rag_workflow.py
```

### 4. 校验引用准确性

```bash
# 从 FastGPT 导出知识库为 chunks_export.json
python scripts/check_citations.py
```

### 5. PDF 预处理（可选）

```bash
python scripts/pdf_preprocess.py path/to/consensus.pdf -o chunks.csv
```

## FastGPT 节点配置

将 `fastgpt_prompts/` 中的提示词复制到对应节点的"系统提示词"中：

| 节点 | 文件 | 说明 |
|------|------|------|
| 节点1 | `node1_preprocess.md` | 医学实体识别与标准化 |
| 节点2 | `node2_answer_gen.md` | 基于知识库的答案生成 |
| 节点3 | `node3_citation_check.md` | 引用格式校验 |

## 10 轮测试覆盖

| 轮次 | 咨询类型 | 关键点 |
|------|----------|--------|
| 1 | 适应证 | 氯吡格雷适应证范围 |
| 2 | 用法用量 | 服用方法、漏服处理 |
| 3 | 不良反应 | 出血症状识别与处理 |
| 4 | 特殊人群 | 老年人、肾功能不全 |
| 5 | 药物相互作用 | 三联用药风险评估 |
| 6 | 疗程与停药 | 支架术后用药时长 |
| 7 | 储存条件 | 保存方法与有效期 |
| 8 | 替代药物 | 替格瑞洛对比 |
| 9 | 循证证据 | 临床研究证据 |
| 10 | 日常管理 | 饮食、手术前准备 |
