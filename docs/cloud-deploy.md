# 云端部署指南

推荐先用 Render 部署这个 MVP，因为它可以直接读取仓库里的 `render.yaml`，并给 SQLite 与上传文件挂载持久盘。

## 1. 准备 GitHub 仓库

把整个 `research-agent` 目录提交到 GitHub。仓库根目录应包含：

- `Dockerfile`
- `render.yaml`
- `backend/`
- `frontend/`

## 2. 在 Render 创建 Blueprint

1. 登录 Render。
2. 选择 New -> Blueprint。
3. 连接这个 GitHub 仓库。
4. Render 会读取 `render.yaml` 并创建一个 Docker Web Service。
5. 在环境变量里填入：
   - `LLM_API_KEY`
   - `LLM_MODEL`

`DATA_DIR`、`DATABASE_PATH`、`UPLOADS_DIR` 已经在 `render.yaml` 中指向 `/data`，并通过 Render Disk 持久化。

## 3. 健康检查

部署完成后访问：

```text
https://你的服务域名/api/health
```

返回下面内容即表示后端正常：

```json
{"status":"ok"}
```

然后直接访问服务根路径：

```text
https://你的服务域名/
```

## 4. 重要限制

- 这是单用户 MVP，没有登录系统。公开部署前建议先加身份验证。
- 当前仍使用 SQLite，适合个人或小规模使用；多人高并发建议升级 PostgreSQL。
- 上传文件保存在 Render Disk，迁移服务时需要备份 `/data`。
- 如果没有设置 `LLM_API_KEY` 或 `LLM_MODEL`，系统会生成本地草稿，不会调用云端模型。
