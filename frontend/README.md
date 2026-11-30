# 前端

使用 React、TypeScript、Vite 和 Tailwind CSS。通过 FastAPI 的 `/api/v1` 接口读取账户和规划数据。

## 启动与构建

先按 [后端说明](../backend/README.md) 启动 API。在 `frontend/` 运行：

```bash
npm ci
npm run dev
npm run typecheck
npm run lint
npm run build
```

开发服务器默认使用 8080 端口，默认连接 `http://localhost:8000/api/v1`。可在前端的 `.env.local` 通过 `VITE_API_BASE_URL` 指定其他地址。跨域时需在后端的 `cors_origins` 中允许前端来源。生产构建默认使用同源的 `/api/v1`，Docker Compose 由 Nginx 转发。
运行 `npm run preview` 可本地预览构建结果，预览服务会将 `/api` 转发到 8000 端口。

## 使用流程

- 注册或登录后，可在个人中心编辑资料、修改密码和设置旅行偏好。邮件验证码重置需要后端配置 SMTP 且账号已绑定邮箱。
- 首页提供单一目的地、沿途游玩、多节点和智能推荐四种模式。创建时沿用账户偏好，也可以为本次任务单独修改。
- 提交后可留在页面查看进度，或稍后从规划历史打开。生成完成后可以查看费用明细、逐日游览、交通、住宿、地图和资料出处，并使用浏览器打印或保存 PDF。
- 同一页面会话中可调整刚提交的条件并创建新任务。规划历史支持分页、按标题或地点搜索、按模式和状态筛选、收藏与删除。
- 生成规划需要后端配置高德地图、Serper 与模型。配置缺失、查询失败或费用资料不足时，页面会显示后端返回的原因。

## 代码入口

| 位置 | 职责 |
| --- | --- |
| `src/api/`、`src/types/` | 与后端 API 对应的请求和响应 |
| `src/hooks/use-api.ts` | 查询、任务轮询及缓存更新 |
| `src/pages/PlanningTask.tsx` | 四种模式的规划表单 |
| `src/pages/PlanningResult.tsx` | 任务状态与规划结果 |
| `src/pages/PlanningHistory.tsx` | 规划记录、筛选、分页、收藏与删除 |
