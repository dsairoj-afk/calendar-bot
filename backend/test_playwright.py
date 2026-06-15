import asyncio
import os
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Dict, List
from playwright.async_api import async_playwright

# -----------------------
# WINDOWS FIX
# -----------------------
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------
# MODELS
# -----------------------
class DateRange(BaseModel):
    start: str
    end: str

class SchedulePayload(BaseModel):
    dateRange: DateRange
    selectedBlocks: Dict[str, List[int]]

# -----------------------
# TIME MAP
# -----------------------
TIME_BLOCKS = [
    "06:45:00",
    "10:45:00",
    "14:45:00",
    "18:45:00",
    "22:45:00",
    "02:45:00"
]

pending_payload = {}

# -----------------------
# LOGIN DETECTION
# -----------------------
async def is_logged_in(page) -> bool:
    """
    Heuristic login detection.
    Adjust selectors if CloudFactory UI changes.
    """
    try:
        # common indicators of authenticated session
        if await page.locator("text=Logout").count() > 0:
            return True
        if await page.locator("text=Dashboard").count() > 0:
            return True
        if await page.locator("[data-testid='user-avatar']").count() > 0:
            return True

        return False
    except:
        return False


# -----------------------
# BOOK SLOT
# -----------------------
async def book_slot(page, time_str, log_queue):
    try:
        await log_queue.put(f"🎯 Targeting {time_str}")

        slot = page.locator(f"td[data-time='{time_str}']").first

        if await slot.count() == 0:
            await log_queue.put(f"❌ Slot not found: {time_str}")
            return False

        # CLICK SLOT
        await slot.click()
        await log_queue.put("🟡 Slot clicked → modal opening")

        # MODAL
        modal = page.locator("[role='dialog'], .modal").first
        await modal.wait_for(timeout=7000)

        # RESERVE BUTTON
        reserve = modal.locator(
            "button:has-text('Reserve'), button:has-text('Reserve block')"
        ).first

        if await reserve.count() == 0:
            await log_queue.put("❌ Reserve button not found")
            return False

        await reserve.click()
        await log_queue.put(f"✅ Reserved {time_str}")

        return True

    except Exception as e:
        await log_queue.put(f"⚠️ Error {time_str}: {e}")
        return False


# -----------------------
# BOT PIPELINE
# -----------------------
async def run_bot(blocks, log_queue):
    async with async_playwright() as p:

        # -----------------------
        # PERSISTENT PROFILE
        # -----------------------
        profile = os.path.abspath("./chrome_profile")
        os.makedirs(profile, exist_ok=True)

        await log_queue.put(f"📁 Using Chrome profile: {profile}")

        context = await p.chromium.launch_persistent_context(
            user_data_dir=profile,
            channel="chrome",
            headless=False
        )

        page = context.pages[0] if context.pages else await context.new_page()

        # -----------------------
        # OPEN CALENDAR
        # -----------------------
        await log_queue.put("🌐 Opening calendar...")
        await page.goto("https://cloudfactory.app/calendar")
        await page.wait_for_timeout(5000)

        # -----------------------
        # LOGIN CHECK
        # -----------------------
        if not await is_logged_in(page):
            await log_queue.put("🔐 Not logged in → please login manually")

            await page.goto("https://cloudfactory.app")

            await log_queue.put("👉 Complete login in browser, then restart bot")

            # pause execution safely
            while True:
                await asyncio.sleep(999999)

        await log_queue.put("✅ Logged in → starting automation")

        # -----------------------
        # BUILD QUEUE
        # -----------------------
        queue = [(d, i) for d, idxs in blocks.items() for i in idxs]

        retry = []

        await log_queue.put("🚀 Starting booking cycle")

        for date, idx in queue:
            ok = await book_slot(page, TIME_BLOCKS[idx], log_queue)
            if not ok:
                retry.append((date, idx))

        # -----------------------
        # RETRY LOGIC
        # -----------------------
        for _ in range(3):
            if not retry:
                break

            await asyncio.sleep(10)

            new_retry = []
            for date, idx in retry:
                ok = await book_slot(page, TIME_BLOCKS[idx], log_queue)
                if not ok:
                    new_retry.append((date, idx))

            retry = new_retry

        await log_queue.put("🏁 DONE")
        await context.close()
        await log_queue.put(None)


# -----------------------
# API
# -----------------------
@app.post("/schedule")
async def schedule(payload: SchedulePayload):
    global pending_payload
    pending_payload = payload.selectedBlocks
    return {"ok": True}


@app.get("/schedule/stream")
async def stream():
    global pending_payload
    q = asyncio.Queue()

    blocks = pending_payload.copy()
    pending_payload.clear()

    asyncio.create_task(run_bot(blocks, q))

    async def gen():
        while True:
            msg = await q.get()
            if msg is None:
                break
            yield f"data: {msg}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


# -----------------------
# RUN SERVER
# -----------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)