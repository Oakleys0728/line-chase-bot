import os
from flask import Flask, request, abort
import requests
import google.generativeai as genai
import json

app = Flask(__name__)

# ================= 設定區 =================
# 請把這裡換成您自己的 LINE Token 與 User ID
LINE_TOKEN = '53j023nBeFxQqHuv714l22VXaSJu8qLDp7HG5UQKT61OOT/GoPWF8tOk7JGqLKLCwKVD4na7z2Py4MyLfTk7NEzlJqwbuNI+nDfKfNYTdzRJwKBoLJa+4wKW5xWXHaJBMNISMBLlKJ4bQwmM3Sam0AdB04t89/1O/w1cDnyilFU='
MY_USER_ID = 'Ud47a6b81464da353ed67613622875390'

# 這裡會從 Render 的環境變數自動抓取您的金鑰 (AQ. 憑證或 AIza 金鑰都可以)
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '這裡填入您的金鑰或憑證')
# ==========================================

# 初始化 Gemini
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

@app.route("/", methods=["POST"])
def webhook():
    body = request.get_json()
    if not body:
        abort(400)
        
    events = body.get("events", [])
    for event in events:
        if event.get("type") == "message" and event["message"].get("type") == "text":
            user_message = event["message"]["text"]
            
            # 1. 呼叫 Gemini AI 進行思考比對
            ai_result = analyze_with_gemini(user_message)
            
            # 如果 AI 判斷這是一句催單訊息
            if ai_result.get("is_chasing"):
                part_number = ai_result.get("part_number", "未知料號")
                customer = ai_result.get("customer", "未知客戶")
                
                # 2. 組裝私訊提醒您
                reminder_msg = (
                    f"⚠️ 【系統提醒：發現潛在催單】\n"
                    f"客戶：{customer}\n"
                    f"識別料號：{part_number}\n"
                    f"業務訊息：「{user_message}」\n\n"
                    f"💡 建議您至資料庫檢查歷史紀錄並回覆群組！"
                )
                send_line_push(MY_USER_ID, reminder_msg)
                
    return "OK", 200

def analyze_with_gemini(text):
    """利用 Gemini 判斷是否為催單"""
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = (
            "你是一個生管助理。請分析以下業務發送的訊息。判斷這是否在「催單」、「詢問交期」或「詢問出貨狀況」。"
            "請嚴格以 JSON 格式回傳，格式如下："
            "{\"is_chasing\": true或false, \"part_number\": \"提取出的料號或訂單號(若無則留空)\", \"customer\": \"提取出的客戶名稱(若無則留空)\"}"
            f"\n\n業務訊息：{text}"
        )
        response = model.generate_content(prompt)
        # 清理回應文字並轉成 JSON
        clean_text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_text)
    except Exception as e:
        print(f"AI 解析錯誤: {e}")
        return {"is_chasing": False}

def send_line_push(to_user_id, text_msg):
    """透過 LINE Messaging API 發送私訊給管理者"""
    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_TOKEN}"
    }
    payload = {
        "to": to_user_id,
        "messages": [{"type": "text", "text": text_msg}]
    }
    requests.post(url, headers=headers, json=payload)

if __name__ == "__main__":
    # Render 雲端平台預設使用 10000 port
    app.run(host="0.0.0.0", port=10000)
