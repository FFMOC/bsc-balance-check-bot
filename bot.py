# bot.py
import os
import io
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional

from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, Document
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
)
from web3 import Web3

# ------------ Env & Logging ------------
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
log = logging.getLogger("tg-bsc-balance-bot")

BOT_TOKEN = os.getenv("BOT_TOKEN")
RPC_URL = os.getenv("RPC_URL", "https://bsc-dataseed1.ninicoin.io")

# ------------ Web3 Setup ------------
web3 = Web3(Web3.HTTPProvider(RPC_URL))

ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
]

def checksum(addr: str) -> str:
    return web3.to_checksum_address(addr)

def is_contract(addr: str) -> bool:
    try:
        code = web3.eth.get_code(checksum(addr))
        return code not in (b"", b"\x00")
    except Exception as e:
        log.warning("get_code failed for %s: %s", addr, e)
        return False

def normalize_amount(raw: int, decimals: int) -> float:
    try:
        return raw / (10 ** decimals)
    except Exception:
        # на всякий случай
        return float(raw)

def get_token_meta(token_address: str) -> Tuple[any, int, str]:
    """
    Возвращает (contract, decimals, symbol) с запасными значениями.
    """
    c = web3.eth.contract(address=checksum(token_address), abi=ERC20_ABI)

    # decimals с запасным вариантом
    try:
        decimals = c.functions.decimals().call()
        if not isinstance(decimals, int):
            raise ValueError("decimals is not int")
    except Exception as e:
        log.warning("decimals() failed for %s: %s — fallback to 18", token_address, e)
        decimals = 18

    # symbol с запасным вариантом
    try:
        symbol = c.functions.symbol().call()
        if not isinstance(symbol, str) or len(symbol) == 0:
            raise ValueError("symbol empty")
    except Exception as e:
        log.warning("symbol() failed for %s: %s — fallback to 'TKN'", token_address, e)
        symbol = "TKN"

    return c, decimals, symbol

async def format_balance_line(contract, decimals: int, symbol: str, wallet_address: str) -> str:
    """
    Возвращает строку формата '123.456789 USDT - 0x...' для данного wallet_address.
    """
    try:
        raw = contract.functions.balanceOf(checksum(wallet_address)).call()
        human = normalize_amount(raw, decimals)
        return f"{human:.6f} {symbol} - {wallet_address}"
    except Exception as e:
        log.error("balanceOf failed for %s: %s", wallet_address, e)
        return f"Error for {wallet_address}: {e}"

# ------------ Bot Storage & i18n ------------
BASE_DIR = Path("./data")
BASE_DIR.mkdir(exist_ok=True, parents=True)

I18N: Dict[str, Dict[str, str]] = {
    "en": {
        "btn_upload": "📤 Upload list",
        "btn_show": "📄 Show list",
        "btn_clear": "🗑 Clear list",
        "btn_check": "💰 Check balances",
        "btn_lang": "🌐 Language: English / Українська",

        "start": (
            "Hi! I manage a list of addresses.\n\n"
            "• 📤 Upload list — send a .txt file (one address per line)\n"
            "• 📄 Show list — I’ll display your current list\n"
            "• 🗑 Clear list — delete saved list\n"
            "• 💰 Check balances — I’ll ask for a token contract and stream results\n"
            "• 🌐 Language — switch English / Українська"
        ),
        "help": "Use the keyboard below to upload/show/clear or check balances.",
        "ask_txt": "Please send a .txt file with addresses (one per line).",
        "list_empty": "Your list is empty. Upload addresses first.",
        "list_title": "Current address list:",
        "saved": "File saved. Records: {count} ✅",
        "cleared": "Done. The list was deleted.",
        "fallback": "Choose an action on the keyboard.",
        "check_ask_token": "Send the *token contract address* (0x...) on BSC to check balances.",
        "check_invalid_token": "This is not a valid *contract* address (expected 0x... of 42 chars).",
        "check_started": "Starting balance check… I’ll post results as they’re ready.",
        "check_done": "Done ✅",
        "lang_switched": "Language switched to English 🇬🇧",
    },
    "uk": {
        "btn_upload": "📤 Завантажити список",
        "btn_show": "📄 Показати список",
        "btn_clear": "🗑 Очистити список",
        "btn_check": "💰 Перевірити баланси",
        "btn_lang": "🌐 Мова: English / Українська",

        "start": (
            "Привіт! Я керую списком адрес.\n\n"
            "• 📤 Завантажити список — надішліть .txt (по одній адресі в рядку)\n"
            "• 📄 Показати список — покажу поточний список\n"
            "• 🗑 Очистити список — видалити збережений список\n"
            "• 💰 Перевірити баланси — попрошу адресу контракту і надішлю результати\n"
            "• 🌐 Мова — перемкнути English / Українська"
        ),
        "help": "Скористайтеся клавіатурою нижче: завантажити/показати/очистити або перевірити баланси.",
        "ask_txt": "Будь ласка, надішліть .txt файл з адресами (по одній у рядку).",
        "list_empty": "Список порожній. Спочатку завантажте адреси.",
        "list_title": "Поточний список адрес:",
        "saved": "Файл збережено. Записів: {count} ✅",
        "cleared": "Готово. Список видалено.",
        "fallback": "Оберіть дію на клавіатурі.",
        "check_ask_token": "Надішліть *адресу контракту токена* (0x...) у мережі BSC для перевірки балансів.",
        "check_invalid_token": "Це не схоже на *адресу контракту* (очікую 0x... довжиною 42 символи).",
        "check_started": "Починаю перевірку балансів… Результати надсилатиму по мірі готовності.",
        "check_done": "Готово ✅",
        "lang_switched": "Мову перемкнено на Українську 🇺🇦",
    }
}

def user_dir(user_id: int) -> Path:
    d = BASE_DIR / str(user_id)
    d.mkdir(exist_ok=True, parents=True)
    return d

def addr_file(user_id: int) -> Path:
    return user_dir(user_id) / "addresses.txt"

def lang_file(user_id: int) -> Path:
    return user_dir(user_id) / "lang.txt"

def get_lang(user_id: int) -> str:
    f = lang_file(user_id)
    if f.exists():
        val = f.read_text(encoding="utf-8").strip()
        if val in ("en", "uk"):
            return val
    f.write_text("en", encoding="utf-8")
    return "en"

def set_lang(user_id: int, lang: str):
    if lang not in ("en", "uk"):
        lang = "en"
    lang_file(user_id).write_text(lang, encoding="utf-8")

def t(user_id: int, key: str) -> str:
    lang = get_lang(user_id)
    return I18N[lang][key]

def main_kb(user_id: int) -> ReplyKeyboardMarkup:
    L = I18N[get_lang(user_id)]
    kb = [
        [L["btn_upload"], L["btn_show"]],
        [L["btn_clear"], L["btn_check"]],
        [L["btn_lang"]],
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def normalize_lines(raw: str) -> List[str]:
    lines = [ln.strip() for ln in raw.splitlines()]
    return [ln for ln in lines if ln]

def save_addresses(user_id: int, content: str) -> int:
    lines = normalize_lines(content)
    addr_file(user_id).write_text("\n".join(lines), encoding="utf-8")
    return len(lines)

def read_addresses(user_id: int) -> List[str]:
    f = addr_file(user_id)
    if not f.exists():
        return []
    return normalize_lines(f.read_text(encoding="utf-8"))

def clear_addresses(user_id: int) -> None:
    f = addr_file(user_id)
    if f.exists():
        f.unlink()

# ------------ Handlers ------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(t(uid, "start"), reply_markup=main_kb(uid))

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await update.message.reply_text(t(uid, "help"), reply_markup=main_kb(uid))

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = (update.message.text or "").strip()
    L = I18N[get_lang(uid)]

    # --- Сценарий ожидания адреса контракта ---
    if context.user_data.get("awaiting_token"):
        # простая проверка вида 0x + 40 hex
        if not (text.startswith("0x") and len(text) == 42):
            await update.message.reply_text(t(uid, "check_invalid_token"), reply_markup=main_kb(uid), parse_mode="Markdown")
            return

        # проверяем, что это именно контракт
        if not is_contract(text):
            await update.message.reply_text(t(uid, "check_invalid_token"), reply_markup=main_kb(uid), parse_mode="Markdown")
            return

        context.user_data["awaiting_token"] = False
        token_address = text

        addresses = read_addresses(uid)
        if not addresses:
            await update.message.reply_text(t(uid, "list_empty"), reply_markup=main_kb(uid))
            return

        await update.message.reply_text(t(uid, "check_started"), reply_markup=main_kb(uid))

        # кэшируем мету токена на текущий прогон
        try:
            contract, decimals, symbol = get_token_meta(token_address)
        except Exception as e:
            log.error("get_token_meta failed: %s", e)
            await update.message.reply_text(t(uid, "check_invalid_token"), reply_markup=main_kb(uid))
            return

        # стримим результаты по одному сообщению
        for w in addresses:
            line = await format_balance_line(contract, decimals, symbol, w)
            await update.effective_chat.send_message(line)
            # мягкий лимит, чтобы не спамить RPC/Telegram
            await asyncio.sleep(0.2)

        await update.message.reply_text(t(uid, "check_done"), reply_markup=main_kb(uid))
        return

    # --- Кнопки ---
    if text == L["btn_upload"]:
        await update.message.reply_text(t(uid, "ask_txt"), reply_markup=main_kb(uid))
        return

    if text == L["btn_show"]:
        addrs = read_addresses(uid)
        if not addrs:
            await update.message.reply_text(t(uid, "list_empty"), reply_markup=main_kb(uid))
            return
        joined = "\n".join(addrs)
        if len(joined) <= 3500:
            await update.message.reply_text(f"{t(uid, 'list_title')}\n\n{joined}", reply_markup=main_kb(uid))
        else:
            bio = io.BytesIO(joined.encode("utf-8"))
            bio.name = "addresses.txt"
            await update.message.reply_document(document=bio, caption=t(uid, "list_title"), reply_markup=main_kb(uid))
        return

    if text == L["btn_clear"]:
        clear_addresses(uid)
        await update.message.reply_text(t(uid, "cleared"), reply_markup=main_kb(uid))
        return

    if text == L["btn_lang"]:
        cur = get_lang(uid)
        new = "uk" if cur == "en" else "en"
        set_lang(uid, new)
        await update.message.reply_text(I18N[new]["lang_switched"], reply_markup=main_kb(uid))
        return

    if text == L["btn_check"]:
        addrs = read_addresses(uid)
        if not addrs:
            await update.message.reply_text(t(uid, "list_empty"), reply_markup=main_kb(uid))
            return
        context.user_data["awaiting_token"] = True
        await update.message.reply_text(t(uid, "check_ask_token"), reply_markup=main_kb(uid), parse_mode="Markdown")
        return

    # фоллбек
    await update.message.reply_text(t(uid, "fallback"), reply_markup=main_kb(uid))

async def on_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    doc: Document = update.message.document

    if not (doc.mime_type == "text/plain" or (doc.file_name or "").lower().endswith(".txt")):
        # короткое сообщение на текущем языке
        await update.message.reply_text(t(uid, "ask_txt"), reply_markup=main_kb(uid))
        return

    file = await context.bot.get_file(doc.file_id)
    content = (await file.download_as_bytearray()).decode("utf-8", errors="ignore")
    count = save_addresses(uid, content)
    await update.message.reply_text(t(uid, "saved").format(count=count), reply_markup=main_kb(uid))

def main():
    if not BOT_TOKEN:
        raise RuntimeError("Set BOT_TOKEN in .env")
    if not web3.is_connected():
        log.warning("Web3 not connected to %s — balances may fail.", RPC_URL)

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))

    log.info("Bot started. Using RPC_URL=%s", RPC_URL)
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
