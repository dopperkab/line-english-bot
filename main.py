import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage
)
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent
)
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load environment variables
load_dotenv()

LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET")
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Setup LINE Bot
configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)

# Setup Gemini AI
try:
    client = genai.Client(api_key=GEMINI_API_KEY)
except Exception as e:
    print("Warning: Gemini API Key not set properly.")
    client = None

app = FastAPI()

# System prompt for our Language Agent (คำสั่งสั่งการ AI เบื้องต้น)
SYSTEM_INSTRUCTION = """
คุณคือผู้ช่วยสอนภาษาอังกฤษส่วนตัว (English Language Buddy)
หน้าที่ของคุณคือ:
1. ชวนคุยเป็นภาษาอังกฤษเพื่อฝึกทักษะ
2. หากผู้ใช้พิมพ์ผิดแกรมม่า ให้แก้ไขให้อย่างสุภาพพร้อมอธิบาย
3. ให้กำลังใจและช่วยสอนคำศัพท์ใหม่ๆ
ให้ตอบกลับแบบเป็นกันเอง สั้น กระชับ และพิมพ์ภาษาไทยผสมได้เพื่อให้อธิบายเข้าใจง่าย
"""

@app.post("/callback")
async def callback(request: Request):
    signature = request.headers.get("X-Line-Signature", "")
    body = await request.body()
    body_text = body.decode("utf-8")

    try:
        handler.handle(body_text, signature)
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    return JSONResponse(content={"status": "ok"})

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    user_message = event.message.text
    
    try:
        if not client:
            raise ValueError("Gemini Client is not initialized.")
            
        # Request reply from Gemini
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.7,
            )
        )
        ai_reply = response.text

        # Send reply back to LINE
        with ApiClient(configuration) as api_client:
            line_bot_api = MessagingApi(api_client)
            line_bot_api.reply_message_with_http_info(
                ReplyMessageRequest(
                    reply_token=event.reply_token,
                    messages=[TextMessage(text=ai_reply)]
                )
            )
    except Exception as e:
        print(f"Error: {e}")
        # Send error message back
        with ApiClient(configuration) as api_client:
            line_bot_api = MessagingApi(api_client)
            line_bot_api.reply_message_with_http_info(
                ReplyMessageRequest(
                    reply_token=event.reply_token,
                    messages=[TextMessage(text="ขออภัยครับ ระบบ AI กำลังปรับปรุง หรือยังตั้งค่า Key ไม่สมบูรณ์ กรุณาลองใหม่อีกครั้ง")]
                )
            )

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
