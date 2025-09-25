# BSC Token Balance Checker Bot

Telegram-бот, який перевіряє **баланси BEP-20 токенів** для списку адрес у мережі **BSC**.  
UI англійська/українська, завантаження **.txt** зі списком, показ/очищення, запит контракту токена і **потокова** відправка результатів.


## Features
- 📤 Upload `.txt` (one address per line)
- 📄 Show current list
- 🗑 Clear list
- 🌐 Language toggle: **English ↔ Українська**
- 💰 Check balances: надсилаєш **адресу контракту токена**, бот стрімить результати по кожній адресі
- Перевірка, що адреса — **контракт** (`get_code`)
- Надійні виклики Web3 з fallback для `decimals/symbol`
- Асинхронна затримка (`asyncio.sleep`) і базовий логінг

## Tech Stack
Python · python-telegram-bot 21.x · Web3.py 6.x · dotenv · asyncio

## Quickstart
```bash
git clone https://github.com/FFMOC/bsc-balance-check-bot.git
cd bsc-balance-check-bot

python -m venv .venv
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1
# Linux/Mac:
# source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
# відредагуйте .env:
# BOT_TOKEN=123:ABC...
# RPC_URL=https://bsc-dataseed1.ninicoin.io

python bot.py
```

## Usage
1. `/start` → отримаєте клавіатуру.
2. **Upload list** → надішліть `.txt` (по одній адресі в рядку).
3. **Check balances** → натисніть кнопку, відправте адресу контракту токена (`0x...`).
4. Бот стрімить рядки:
   ```
   1120.091004 USDT - 0x88Fa8e97fc23871Cf89B1be3d0EaD131D0BBe8A7
   0.000000 USDT   - 0xA5048538F0f6Eff2E7CF9e5A0Cc03EC80ca4DB1d
   ```

## Notes
- Публічні RPC можуть лімітувати запити — за потреби замініть `RPC_URL` на власний провайдер.
- MVP підтримує лише **BSC**; мультичейн — у планах.

## Roadmap
- Перемикач мереж (ETH/Polygon/Arbitrum)
- Пресети токенів (USDT/USDC/BNB…)
- CSV-експорт результатів
- Валідатор EIP-55 і звіт по невалідних рядках
- Multicall / батч-оптимізація

## License
MIT © FFMOC
