"""
논산플레이스 텔레그램 블로그봇
- 텔레그램으로 사진 + 소감 전송
- Claude API로 블로그 초안 자동 생성
- 텔레그램으로 결과 전송
"""

import asyncio
import base64
import anthropic
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

# ────────────────────────────────────────────
# ⚙️  설정 (여기만 수정하세요)
# ────────────────────────────────────────────
TELEGRAM_TOKEN = "8939018864:AAHS3fKHrYban8rq4u64t3K7TVOTCXXXWQA"
CLAUDE_API_KEY = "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"

BLOG_STYLE = """
- 네이버 블로그 SEO 최적화 글
- 자연스럽고 친근한 말투 (AI 느낌 없이)
- 이모지 최소화 (1~2개만, 자연스러운 위치)
- 주제 전환 시 단락 구분
- 음식점/카페/여행 장소 리뷰 스타일
- 글 마지막에 네이버 태그 (#태그명 형식, 한 줄에 하나씩)
- 영상 섹션 포함 (제목/설명/태그 형식으로)
"""

user_sessions = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "안녕하세요! 논산플레이스 블로그봇이에요 😊\n\n"
        "사용법:\n"
        "1️⃣ 사진 전송 (여러 장 가능)\n"
        "2️⃣ 소감 텍스트 전송\n"
        "3️⃣ /write 입력 → 블로그 초안 완성!\n\n"
        "/reset - 초기화"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in user_sessions:
        user_sessions[user_id] = {"photos": [], "memo": ""}

    if update.message.photo:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        photo_bytes = await file.download_as_bytearray()
        photo_b64 = base64.b64encode(photo_bytes).decode('utf-8')
        user_sessions[user_id]["photos"].append(photo_b64)
        if update.message.caption:
            user_sessions[user_id]["memo"] = update.message.caption
        count = len(user_sessions[user_id]["photos"])
        await update.message.reply_text(
            f"📷 사진 {count}장 받았어요!\n더 보내거나 /write 로 블로그 작성하세요."
        )

    elif update.message.text and not update.message.text.startswith('/'):
        user_sessions[user_id]["memo"] = update.message.text
        count = len(user_sessions[user_id]["photos"])
        if count > 0:
            await update.message.reply_text(
                f"📝 메모 저장! 사진 {count}장 + 메모 준비 완료\n/write 로 블로그 작성하세요!"
            )
        else:
            await update.message.reply_text("📝 메모 저장! 이제 사진을 보내주세요.")

async def write_blog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = user_sessions.get(user_id, {"photos": [], "memo": ""})

    if not session["photos"]:
        await update.message.reply_text("❌ 사진이 없어요! 먼저 사진을 보내주세요.")
        return

    await update.message.reply_text("🤖 블로그 초안 작성 중... 잠깐만요!")

    try:
        client = anthropic.Anthropic(api_key=CLAUDE_API_KEY)
        content = []
        for photo_b64 in session["photos"][:5]:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": "image/jpeg", "data": photo_b64}
            })

        memo_text = f"\n\n📝 작성자 메모: {session['memo']}" if session["memo"] else ""
        prompt = f"""당신은 '논산플레이스' 네이버 블로그 작성자입니다.
위 사진들을 보고 블로그 포스팅을 작성해주세요.{memo_text}

글쓰기 스타일:{BLOG_STYLE}

사진 삽입 규칙:
- 본문을 문단으로 나눌 때, 매 3번째 문단 위에 반드시 [사진 삽입: 사진 내용 설명] 형식으로 표시해주세요.
- 예시: [사진 삽입: 식당 외관 사진], [사진 삽입: 대표 메뉴 음식 사진], [사진 삽입: 내부 분위기 사진]
- 사진 설명은 실제 사진 내용을 보고 구체적으로 작성해주세요.

형식:
[제목]
(SEO 최적화 제목)

[본문]
(문단1)

(문단2)

[사진 삽입: 구체적인 사진 설명]

(문단3)

(문단4)

(문단5)

[사진 삽입: 구체적인 사진 설명]

(문단6...)

[영상]
제목: 
설명: 
태그: 

[태그]
#태그1
#태그2
(15개 이상)"""

        content.append({"type": "text", "text": prompt})
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=3000,
            messages=[{"role": "user", "content": content}]
        )

        blog_text = response.content[0].text
        chunks = [blog_text[i:i+4000] for i in range(0, len(blog_text), 4000)]
        for i, chunk in enumerate(chunks):
            if i == 0:
                await update.message.reply_text(f"✅ 블로그 초안 완성!\n\n{chunk}")
            else:
                await update.message.reply_text(chunk)

        user_sessions[user_id] = {"photos": [], "memo": ""}
        await update.message.reply_text("📋 완료! 다음 포스팅을 위해 초기화됐어요.")

    except Exception as e:
        await update.message.reply_text(f"❌ 오류: {e}")

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_sessions[user_id] = {"photos": [], "memo": ""}
    await update.message.reply_text("🔄 초기화 완료!")

def main():
    print("✅ 논산플레이스 텔레그램 블로그봇 시작!")
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("write", write_blog))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.ALL, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
