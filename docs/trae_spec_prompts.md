# Trae Spec 模式辅助提示词

在环境搭建或配置过程中遇到阻塞时，可使用 Trae 的 Spec 模式生成解决方案。

---

## 提示词 1：FastGPT pdf-mineru 中文 PDF 解析乱码修复

```
在 Trae 的 Spec 模式下，请生成一个完整的修复方案：

问题：FastGPT 的 pdf-mineru 插件无法正确解析中文 PDF，报错 "UnicodeDecodeError" 或解析后文本出现乱码。

环境信息：
- 操作系统：Windows 11
- FastGPT 部署方式：Docker Compose
- PDF 文件：《山东省超药品说明书用药专家共识（2021年版）》
- PDF 包含中文宋体和黑体字体

请提供：
1. 修改 docker-compose.yml 或 docker-compose.override.yml 的具体步骤
2. 在容器内安装中文字体（SimSun、Noto Sans CJK）的命令
3. 验证字体安装成功的方法
4. 重新解析 PDF 并确认无乱码的测试步骤
5. 如果上述方案无效，提供替代方案（如使用 pymupdf 预处理后导入）
```

---

## 提示词 2：FastGPT API 调用调试

```
在 Trae 的 Spec 模式下，请生成一个调试方案：

问题：调用 FastGPT 工作流 API 时返回 401 Unauthorized 或 403 Forbidden。

环境信息：
- FastGPT 地址：http://localhost:3000
- API 端点：/api/v1/chat/completions
- 已在 FastGPT 后台创建 API Key

请提供：
1. 检查 FastGPT API Key 是否正确的验证步骤
2. 正确的请求 Header 格式
3. 常见的认证错误及对应解决方案
4. 使用 curl 命令进行快速测试的示例
5. 检查 FastGPT 日志排查问题的方法
```

---

## 提示词 3：知识库检索质量优化

```
在 Trae 的 Spec 模式下，请生成一个优化方案：

问题：FastGPT 知识库检索返回的结果不够精确，与用户问题相关性低。

已知信息：
- 知识库来源：医学专家共识 PDF
- 文档已按章节分割并导入
- 使用默认的向量检索

请提供：
1. 检查 chunk 质量的方法（大小、边界、完整性）
2. 调整相似度阈值的建议
3. 优化 chunk 分割策略的方案
4. 是否需要添加混合检索（向量 + BM25）
5. 测试检索质量的评估方法
```
