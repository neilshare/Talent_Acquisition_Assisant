# Agent_TA 工程规范

## 编码风格

### Python (后端)
- 类型注解: 所有函数完整类型注解 (参数 + 返回值)
- 导入顺序: 标准库 → 第三方 → 本地, 空行分隔
- 异步优先: 所有 I/O 使用 `async/await`
- 错误处理: 业务异常 → HTTPException, 系统异常 → 日志 + 降级
- Config: 集中在 `config.py`, 依赖注入获取
- Pydantic v2: `model_validate()` 替代 `from_orm()`

### TypeScript (前端)
- 严格模式: `tsconfig.json` 启用 `strict: true`
- 泛型: `useQuery<T>`, `useMutation<T, Args>`
- 类型: API 响应定义在 `api/types.ts`, 禁止 `any`
- 组件: 函数式组件 + hooks, 无 class component
- 样式: Mantine + `theme/colors.ts`, 无 CSS Modules

## 分支策略
- `master`: 生产就绪, 只接受 PR 合并
- `feature/*`: 特性开发
- `fix/*`: Bug 修复
- `claude/*`: Claude Code 自动工作分支

## 提交信息格式
```
<类型>: <简短描述>

<可选: 详细说明>
```
类型: `Feat` / `Fix` / `Refactor` / `Docs` / `Chore` / `Test`

## 测试规范
- 后端: pytest + pytest-asyncio (service + API)
- 前端: vitest + @testing-library/react (hooks + 组件)
- 关键场景: 并发去重、LLM 降级、PII 加密、资格门控

## 安全规则
1. `.env`/密钥/TOKEN 不提交版本控制
2. 变更端点 (POST/PUT/PATCH/DELETE) 必须 Bearer 认证
3. PII 数据 Fernet 加密, 仅 `show_pii=true` + auth 查询
4. 提示词注入: 指令层级分离系统提示词和不可信数据
5. CORS: 生产仅允许受信来源
6. 嵌入模型加载失败时优雅降级

## API 设计
- 路径: 全小写复数 (`/api/resumes`, `/api/jds`)
- 分页: `offset` + `limit`, 响应含 `total`
- 错误: `{"detail": "错误信息"}`
- 认证: `Authorization: Bearer <token>`
- 健康: `/api/health` (基础) + `/api/health/ready` (就绪)

## 数据库
- 迁移: 所有 schema 变更通过 Alembic migration, 禁止手动 DDL
- 索引: FK 列和频繁查询列必须建索引
- 向量: sqlite-vec, 1024 维余弦距离
- 全文: FTS5, 通过 `rowid` 关联主表
- 并发: UNIQUE 约束 + IntegrityError 处理重复

## 国际化
- 所有用户可见文本必须通过 i18n key
- key 命名: 点号命名空间 (`resume.upload.success`)
- 新增: 中文写入 `zh.json`, 英文写入 `en.json`
