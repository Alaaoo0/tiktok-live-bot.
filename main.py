import asyncio
import os
from TikTokLive import TikTokLiveClient
from TikTokLive.events import CommentEvent, ConnectEvent
import edge_tts
import openai
import pygame
import threading
import queue

# --- الإعدادات ---
TIKTOK_USERNAME = "اسم_حسابك_على_تيك_توك"  # بدون @
OPENAI_API_KEY = "مفتاح_API_تبعك"  # من OpenAI أو DeepSeek
VOICE = "ar-EG-SalmaNeural"  # صوت عربي أنثوي من Edge TTS

# إعداد عميل الذكاء الاصطناعي
client_ai = openai.OpenAI(api_key=OPENAI_API_KEY, base_url="https://api.deepseek.com") # أو base_url حسب المزود

# طابور الصوت عشان ما يتداخل الكلام
audio_queue = queue.Queue()

async def text_to_speech(text: str, filename: str):
    """تحويل النص لصوت بشري باستخدام Edge TTS"""
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(filename)
    return filename

def play_audio(filename: str):
    """تشغيل الصوت"""
    pygame.mixer.init()
    pygame.mixer.music.load(filename)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        pygame.time.Clock().tick(10)
    pygame.mixer.music.stop()
    pygame.mixer.quit()
    os.remove(filename) # مسح الملف المؤقت

async def handle_comment(event: CommentEvent):
    """التعامل مع التعليقات"""
    comment = event.comment
    user = event.user.nickname
    print(f"💬 {user}: {comment}")

    # 1. نسأل الذكاء الاصطناعي
    try:
        response = client_ai.chat.completions.create(
            model="deepseek-chat", # أو gpt-3.5-turbo
            messages=[
                {"role": "system", "content": "أنت مساعد ذكي ومرح ترد على أسئلة المشاهدين في بث مباشر باللغة العربية."},
                {"role": "user", "content": comment}
            ],
            max_tokens=150
        )
        answer = response.choices[0].message.content
        print(f"🤖 الجواب: {answer}")

        # 2. نحول الجواب لصوت
        temp_file = f"temp_{event.user.unique_id}.mp3"
        await text_to_speech(answer, temp_file)

        # 3. نحط الصوت بالطابور عشان يشتغل
        audio_queue.put(temp_file)

    except Exception as e:
        print(f"❌ خطأ: {e}")

def audio_worker():
    """عامل بيشتغل بالخلفية لتشغيل الأصوات بالترتيب"""
    while True:
        filename = audio_queue.get()
        play_audio(filename)
        audio_queue.task_done()

async def main():
    # تشغيل عامل الصوت
    threading.Thread(target=audio_worker, daemon=True).start()

    # الاتصال بالبث
    tiktok_client = TikTokLiveClient(unique_id=TIKTOK_USERNAME)

    @tiktok_client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"✅ متصل ببث @{TIKTOK_USERNAME}")

    @tiktok_client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await handle_comment(event)

    await tiktok_client.start()

if __name__ == "__main__":
    asyncio.run(main())
