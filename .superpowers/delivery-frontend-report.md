# 前端核心交付报告

## 状态

前端核心代码与前端环境配置已完成。按用户要求未新增、修改或运行测试，也未运行构建；现有测试文件保留。

## 主要文件

- `frontend/src/api/request.js`：统一 Axios API 客户端、Bearer 鉴权、错误处理，以及 fetch POST SSE 分帧解析。
- `frontend/src/utils/request.js`：保留旧导入兼容层，实际转发到统一客户端。
- `frontend/src/api/chat.js`：会话、认证流式 turn、语音转写和统一图片上传接口。
- `frontend/src/pinia/chatStore.js`：真实会话加载、本地离线回退、消息持久化、助手 token 合并和取消流。
- `frontend/src/views/front/ChatHall.vue`：真实历史状态、正确档案字段、typed SSE、多模态输入、体检指标确认。
- `frontend/src/components/chat/VoiceRecorder.vue`：MediaRecorder、时长/大小限制、轨道释放、转写确认后填入。
- `frontend/src/components/chat/AttachmentTray.vue`：食物/体检单分类、MIME/大小校验、预览、上传进度。
- `frontend/src/api/diet.js`、`frontend/src/pinia/dietStore.js`、`frontend/src/views/front/SingleDiet.vue`：显式 adjustment、局部 RFC 6902 patch、后端保存。
- `frontend/src/components/DishCard.vue`、`frontend/src/views/front/DishList.vue`、`frontend/src/views/front/DishDetail.vue`：统一 `recipe_id` 和命名详情路由。
- `frontend/src/views/front/HistoryPlan.vue`：确认后调用后端删除方案。
- `frontend/src/api/periodPlans.js`、`frontend/src/stores/periodPlan.js`、`frontend/src/views/front/PeriodPlan.vue`：3/7/30 天周期计划、展示、锁定、打卡、局部重规划和版本 patch。
- `frontend/src/router/frontRoutes.js`、`frontend/src/components/FrontLayout.vue`：周期计划导航、`recipe-detail` 命名路由。
- `frontend/src/views/front/Profile.vue`：体检单上传入口；医生能力未增加独立导航。
- `frontend/src/styles/global.scss`、`frontend/src/styles/front.scss`：44px 点击目标、可见焦点、减少动态、移动端布局。
- `frontend/.env.development`、`frontend/.env.production`、`frontend/.env.example`：API 地址及图片/音频限制配置。

## 已实现功能

- 修复原生 EventSource GET 无法可靠携带 Authorization 的问题，改为 `POST /api/conversations/{id}/turns`。
- 请求字段使用 `message`，处理 `accepted`、`token`、`clarification`、`plan_patch`、`warning`、`completed`、`error`。
- Chat 显示 `height_cm`，活动量只读取真实 API 字段，缺失时显示“未记录”，不再构造默认档案。
- 移除静态假会话；优先读取后端历史，后端不可用时保留真实本地会话；用户与助手消息均持久化。
- 语音转写在发送前强制用户确认；图片上传支持食物/体检单分类和安全校验。
- 单餐微调将明确 adjustment 提交后端，并只应用返回 patch；保存调用后端。
- 菜谱标识统一为 `recipe_id`，详情使用 `recipe-detail` 命名路由；历史删除调用后端。
- 新增周期计划页面与 Pinia/API 闭环，支持周期选择、锁定、打卡与局部重规划。
- 保持现有薄荷/祖母绿与 Element Plus，功能控件使用 SVG 图标并改善响应式和键盘焦点。

## 仍需后端匹配的契约

- `GET /api/conversations`、`GET /api/conversations/{id}`；返回会话列表及 `messages`/`turns`。
- `POST /api/conversations/{id}/turns`；JSON 接受 `message`、`profile_ids`、`attachments`，返回 typed SSE，并在 `completed` 前持久化助手消息。
- `POST /api/uploads/transcriptions`；multipart 字段 `file`、`kind=audio`，返回 `transcript` 或 `text`。
- `POST /api/uploads`；multipart 字段 `file`、`kind=food|medical_report`、可选 `profile_id`，返回 `attachment_id`，体检单可返回 `metrics`/`confirmations`。
- `POST /api/plans/{id}/adjustments`；接受 `adjustment`、`expected_version`，返回 `plan` 或 RFC 6902 `patch`/`operations` 与新 `version`。
- `POST /api/plans/{id}/save`；接受 `expected_version`，返回保存后的 plan。
- `DELETE /api/plans/{id}`。
- `POST /api/period-plans`、`GET /api/period-plans/{id}`、`POST /api/period-plans/{id}/replan`、`POST /api/period-plans/{id}/locks`、`POST /api/period-plans/{id}/checkins`、`GET /api/period-plans/{id}/nutrition`。

周期计划的变更响应应返回完整 `plan`，或返回 `patch`/`operations` 和递增 `version`；版本冲突使用 HTTP 409。
