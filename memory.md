# Agent_TA 项目记忆

## 项目状态
- **阶段**: 基础功能已完成, 主要模块测试通过
- **数据库**: SQLite (2026-05 从 PostgreSQL 迁入)
- **嵌入模型**: BGE-M3, 支持优雅降级
- **文档**: README, REVIEW_REPORT.md, TEST_REPORT.md (已反映 SQLite 切换)
- **新增功能**: 批量上传、JD 招聘人数、候选人决策记录、正负面标杆、匹配基准控制

## 已知问题 / 待办
- 嵌入模型首次加载较慢 (~2.2GB), 建议 Docker 构建时预加载
- sqlite-vec 需手动加载扩展, 确保连接字符串正确
- 生产环境更换默认 PII_ENCRYPTION_KEY
- 无访客模式
- LLM_RANK_TOP_K 默认值不一致 (config.py:5 vs .env.example:15)
- JD_EXTRACT_TIMEOUT_SECONDS 默认值差异 (config.py:20 vs .env.example:6)

## 关键技术细节

### DeepSeek 客户端
- `backend/app/services/deepseek_client.py`
- lazy settings (首次调用时读取 Config)
- transient retry (幂等重试)
- 超时: 连接 30s, 读取 120s

### 匹配流水线 (search.py)
1. JD 查询向量构建
2. 向量 + BM25 → Rank Fusion 混合评分
3. Top N + 资格门控 (score_cap=69)
4. 历史标杆搜索 (已录用 + 已淘汰)
5. LLM 排名 + 门控约束
6. 校验输出: score_cap, 重排, 去重

### PII 处理
- 字段: 姓名/邮箱/电话 → Fernet 加密
- 存储: 独立 `resume_pii` 表 (1:1 FK)
- 查询: `show_pii=true` + auth

### API 认证
- `AUTH_API_KEY` 环境变量
- 开发留空跳过认证
- `Authorization: Bearer <key>`

### 新增后端路由
- `POST /api/candidate-outcomes/` — 创建候选人决策
- `PATCH /api/candidate-outcomes/{id}` — 更新决策
- `DELETE /api/candidate-outcomes/{id}` — 删除决策

## 端口

| 服务 | 端口 | 备注 |
|------|------|------|
| 前端 | 3000 | vite.config.ts 代理 /api → :8000 |
| 后端 | 8000 | Docker / uvicorn |
| SQLite | — | `data/agent_ta.db` |

## 关键文件索引

| 文件 | 说明 |
|------|------|
| `backend/app/main.py` | FastAPI 入口 |
| `backend/app/config.py` | 环境变量定义 (Pydantic Settings) |
| `backend/app/database.py` | 异步引擎 + session |
| `backend/app/services/search.py` | Rank Fusion 核心逻辑 |
| `backend/app/services/embedding.py` | BGE-M3 加载 + batch 向量化 |
| `backend/app/services/deepseek_client.py` | DeepSeek API + retry |
| `backend/app/models/db.py` | 7 个 ORM 模型 |
| `backend/app/middleware/auth.py` | Bearer token 认证 |
| `backend/app/api/routes/outcomes.py` | 候选人决策路由 |
| `frontend/src/api/types.ts` | TypeScript 类型定义 |
| `frontend/src/i18n/zh.json` | 中文翻译 |
| `frontend/src/i18n/en.json` | 英文翻译 |
