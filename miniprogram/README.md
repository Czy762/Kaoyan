# 考研智学助手 · 微信小程序端

复用现有 RAG-Kaoyan 后端（FastAPI + MongoDB + Milvus + Agnes/DashScope 云端 AI），与 Web 端共享同一套用户体系和数据：登录后对话记录、错题本、备考规划、练习进度两端实时互通。

## 目录结构

```
miniprogram/
├── project.config.json   # 项目配置（appid 已填入 wx7f89e574adc5f0e5）
├── app.json              # 页面与 tabBar 配置
├── app.js / app.wxss
├── config.js             # 后端接口地址（关键配置）
├── images/               # tabBar 图标（scripts/gen_icons.py 生成）
├── utils/
│   ├── auth.js           # token / 用户信息存取
│   ├── request.js        # wx.request 封装（Bearer token、401 跳登录）
│   ├── sse.js            # SSE 流式对话（enableChunked 分块解析）
│   ├── markdown.js       # 极简 Markdown -> HTML（rich-text 渲染）
│   └── util.js           # 时间格式化 / 对话 ID 生成等
└── pages/
    ├── login/            # 微信一键登录 + 账号密码登录/注册
    ├── home/             # 首页（功能入口 + 最近会话）
    ├── chat/             # 答疑对话（SSE 流式 + 引用溯源 + 图片提问）
    ├── history/          # 历史会话
    ├── exercise/         # 在线练习（抽题/评分/加入错题本）
    ├── wrongbook/        # 错题本（列表/手动添加/详情）
    ├── studyplan/        # 备考规划（生成/保存/任务进度）
    ├── knowledge/        # 知识库（分类浏览/搜索）
    └── profile/          # 我的（修改密码/退出登录）
```

## 启动步骤

### 1. 后端准备

- 项目根目录 `.env` 中已加入：
  ```
  WECHAT_APPID=wx7f89e574adc5f0e5
  WECHAT_SECRET=<你的 AppSecret>
  ```
  在微信公众平台（mp.weixin.qq.com）→ 开发管理 → 开发设置 → 小程序 AppSecret 获取并填入。**未配置时微信登录接口会返回明确提示，账号密码登录不受影响。**
- 启动后端：`docker compose up -d`（或本地 `uvicorn app.main:app --port 8000`）。

### 2. 打开小程序

1. 打开**微信开发者工具** → 导入项目 → 选择本 `miniprogram` 目录。
2. AppID 已自动填入 `wx7f89e574adc5f0e5`（若提示登录，用你的小程序管理员微信扫码）。
3. 详情 → 本地设置 → 勾选 **「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」**。
4. 按需修改 `config.js` 中的 `API_BASE_URL`：
   - 后端 Docker 运行：`http://127.0.0.1:8001/api`（默认）
   - 后端本地 uvicorn：`http://127.0.0.1:8000/api`
   - 经 Nginx：`http://localhost/api`

### 3. 真机预览 / 上线

- 真机预览要求手机与电脑同网段，且后端地址为**局域网 IP + 对应端口**（微信开发者工具 → 预览 → 生成二维码）。
- 正式上线必须：
  1. 后端部署到公网 HTTPS 域名（需 ICP 备案）；
  2. 微信公众平台 → 开发管理 → 开发设置 → 服务器域名，把 HTTPS 域名加入 request 合法域名；
  3. `config.js` 的 `API_BASE_URL` 改为该 HTTPS 域名。

## 与 Web 端互通说明

| 数据 | Web 端 | 小程序端 |
|---|---|---|
| 登录 | 账号密码 / JWT | 微信一键登录 / 账号密码 / 同一 JWT |
| 对话 | /api/conversations（SSE） | 同一接口，enableChunked 消费 SSE |
| 错题本 | /api/wrong-book | 同一接口 |
| 备考规划 | /api/study-plans | 同一接口 |
| 练习 | /api/exercises | 同一接口 |
| 知识库 | /api/knowledge | 同一接口 |

同一账号在两端登录后数据即时互通；管理员后台功能保留在 Web 端。
