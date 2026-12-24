"""QQ 官方机器人 <-> Gemini 转发程序 (Webhook 方式)。
环境变量: QQ_APP_ID, QQ_APP_SECRET, GEMINI_API_KEY, 可选 GEMINI_MODEL, ALLOWED_OPENIDS
"""
import os, time, json, threading, logging
from collections import defaultdict, deque
import requests
from flask import Flask, request, jsonify
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("qqbot")
app = Flask(__name__)

APP_ID = os.environ.get("QQ_APP_ID", "")
APP_SECRET = os.environ.get("QQ_APP_SECRET", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
ALLOWED = {x.strip() for x in os.environ.get("ALLOWED_OPENIDS", "").split(",") if x.strip()}
SYSTEM = os.environ.get("SYSTEM_PROMPT", "你是一个友好、简洁的中文助手,回答尽量控制在 500 字以内。")

def _private_key(secret: str) -> Ed25519PrivateKey:
    seed = secret
    while len(seed) < 32:
        seed += seed
    return Ed25519PrivateKey.from_private_bytes(seed[:32].encode())

def sign(secret, event_ts, plain_token):
    return _private_key(secret).sign((event_ts + plain_token).encode()).hex()

_tok = {"v": None, "exp": 0}
def access_token():
    if _tok["v"] and time.time() < _tok["exp"] - 60:
        return _tok["v"]
    r = requests.post("https://bots.qq.com/app/getAppAccessToken",
                      json={"appId": APP_ID, "clientSecret": APP_SECRET}, timeout=10)
    r.raise_for_status()
    j = r.json()
    _tok["v"], _tok["exp"] = j["access_token"], time.time() + int(j["expires_in"])
    return _tok["v"]

history = defaultdict(lambda: deque(maxlen=12))  # 每个用户保留最近 6 轮

def ask_gemini(uid, text):
    h = history[uid]
    h.append({"role": "user", "parts": [{"text": text}]})
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": GEMINI_KEY},
        json={"systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": list(h)},
        timeout=60)
    r.raise_for_status()
    ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    h.append({"role": "model", "parts": [{"text": ans}]})
    return ans

def reply(openid, msg_id, text, seq=1):
    for attempt in range(2):
        r = requests.post(
            f"https://api.bot.qq.com/v2/users/{openid}/messages",
            headers={"Authorization": f"QQBot {access_token()}"},
            json={"content": text, "msg_type": 0, "msg_id": msg_id, "msg_seq": seq}, timeout=10)
        if r.status_code == 200:
            return
        log.error("send failed %s %s", r.status_code, r.text)
        if '40011027' in r.text:
            _tok["v"] = None
            continue
        return

def handle_c2c(d):
    openid = d["author"]["user_openid"]
    msg_id = d["id"]
    text = (d.get("content") or "").strip()
    if ALLOWED and openid not in ALLOWED:
        reply(openid, msg_id, "抱歉,你没有使用权限。")
        return
    if not text:
        return
    if text in ("/清空", "/reset"):
        history.pop(openid, None)
        reply(openid, msg_id, "已清空对话记忆。")
        return
    try:
        ans = ask_gemini(openid, text)
    except Exception as e:
        log.exception("gemini error")
        ans = "Gemini 暂时出错了,请稍后再试。"
    # QQ 单条消息有长度限制,分段发送
    for i, k in enumerate(range(0, len(ans), 1500), 1):
        reply(openid, msg_id, ans[k:k + 1500], seq=i)

@app.get("/")
def health():
    return "ok"

@app.post("/qqbot")
def webhook():
    body = request.get_data()
    payload = json.loads(body or b"{}")
    op = payload.get("op")
    if op == 13:  # 配置回调地址时的验证
        d = payload["d"]
        return jsonify({"plain_token": d["plain_token"],
                        "signature": sign(APP_SECRET, d["event_ts"], d["plain_token"])})
    # 校验请求确实来自 QQ
    try:
        pub = _private_key(APP_SECRET).public_key()
        pub.verify(bytes.fromhex(request.headers.get("X-Signature-Ed25519", "")),
                   request.headers.get("X-Signature-Timestamp", "").encode() + body)
    except (InvalidSignature, ValueError):
        return "bad signature", 401
    if op == 0 and payload.get("t") == "C2C_MESSAGE_CREATE":
        threading.Thread(target=handle_c2c, args=(payload["d"],), daemon=True).start()
    return jsonify({"op": 12})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
