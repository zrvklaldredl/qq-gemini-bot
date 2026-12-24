# QQ 机器人 × Gemini(手机端部署指南)

流程:QQ 单聊 → QQ 官方机器人 Webhook → 本程序(部署在 Render)→ Gemini API → 回复到 QQ。

## 1. 拿 Gemini API Key
aistudio.google.com → Get API key。**密钥只填到部署平台的环境变量里,不要发给任何人或写进代码。**

## 2. 创建 QQ 机器人
1. 手机浏览器打开 q.qq.com,用 QQ 登录并完成个人主体认证。
2. 创建机器人,记下 **AppID** 和 **AppSecret**。
3. 「开发管理」里把自己的 QQ 加进沙箱/内部体验号码(8.3 内部体验号码)。

## 3. 部署到 Render(免费)
1. 手机浏览器打开 render.com,用 GitHub 登录。
2. New → Blueprint → 选择本仓库 `qq-gemini-bot`。
3. 填 3 个环境变量:`QQ_APP_ID`、`QQ_APP_SECRET`、`GEMINI_API_KEY`。
4. 部署完成后得到网址,例如 `https://qq-gemini-bot.onrender.com`。打开它应显示 `ok`。

## 4. 回到 QQ 开放平台配置回调
- 回调方式选 **Webhook**,回调地址填 `https://你的网址/qqbot`。
- 事件订阅勾选 **单聊消息(C2C_MESSAGE_CREATE)**。
- 点验证,通过后保存。
- 如平台要求「服务器 IP 白名单」,需要加入你服务器的出口 IP(Render 免费版 IP 不固定,见下方注意)。

## 5. 使用
在 QQ 里给机器人发消息即可。发送 `/清空` 重置对话记忆。

## 可选环境变量
- `GEMINI_MODEL`:默认 `gemini-2.5-flash`
- `ALLOWED_OPENIDS`:只允许这些用户使用(逗号分隔),防止别人消耗你的额度
- `SYSTEM_PROMPT`:自定义人设

## 注意
- Render 免费版闲置会休眠,第一条消息可能要等约 1 分钟。
- 回复消息的 `msg_id` 有有效期,Gemini 回复过慢会发送失败。
- 内存里保存对话,重启后会清空。
