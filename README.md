# 科研资料整理智能体

本地和云端都可运行的科研资料整理 MVP：按项目/主题上传 PDF 或 Word `.docx`，系统解析文本并调用 OpenAI-compatible LLM 生成结构化科研卡片。前端支持查看、编辑、重跑分析和 Markdown 导出。

## 功能

- 项目/主题管理
- PDF 页码级文本提取
- Word 段落级文本提取
- 结构化卡片：研究问题、方法、数据/材料、关键发现、局限、可引用观点、关键词、个人备注
- 关键发现保留页码或段落出处
- 未配置 LLM 时生成本地草稿，便于开发演示
- Markdown 导出

## 本地运行

后端：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

前端开发服务：

```powershell
cd frontend
npm install
npm run dev
```

打开 `http://127.0.0.1:5173`。如果已经运行过 `npm run build`，后端也会在 `http://127.0.0.1:8000/` 托管构建后的前端。

## 云端部署

仓库已经包含：

- `Dockerfile`
- `render.yaml`
- `docs/cloud-deploy.md`

推荐流程：把代码推到 GitHub，然后在 Render 中用 Blueprint 导入仓库。`render.yaml` 会创建 Docker Web Service，并把 SQLite 与上传文件放到 `/data` 持久盘。

部署时需要在云平台配置：

```env
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your_model
```

详细步骤见 [docs/cloud-deploy.md](docs/cloud-deploy.md)。

## LLM 配置

编辑 `backend/.env`：

```env
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your_model
```

未设置 `LLM_API_KEY` 或 `LLM_MODEL` 时，分析接口会生成明确标注的本地草稿，不会调用云端模型。

## 测试

```powershell
cd backend
.\.venv\Scripts\python -m pytest
```
