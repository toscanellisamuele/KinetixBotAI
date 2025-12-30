import os
import matplotlib
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from database_manager import DatabaseManager

# --- CONFIGURAZIONE ---
db_manager = DatabaseManager()
TOKEN = os.environ.get("TELEGRAM_TOKEN")

# --- COMANDO: /START ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    welcome_text = (
        f"Hi {user_name}! 👋 Welcome to **Kinetix AI**.\n\n"
        "**Available Commands:**\n"
        "🔹 `/price [TICKER]` - Real-time chart & market data\n"
        "🔹 `/add [TICKER]` - Follow a stock/crypto\n"
        "🔹 `/remove [TICKER]` - Stop following\n"
        "🔹 `/list` - Your personal watchlist\n"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

# --- COMANDO: /PRICE ---
async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/price AAPL`", parse_mode='Markdown')
        return

    ticker_symbol = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("upload_photo")

    try:
        ticker = yf.Ticker(ticker_symbol)
        # Scarichiamo i dati (5 giorni, intervallo 30 min)
        data = yf.download(ticker_symbol, period="5d", interval="30m")
        
        if data.empty:
            await update.message.reply_text(f"❌ No data found for **{ticker_symbol}**.", parse_mode='Markdown')
            return

        # --- FIX ERRORE 'y1' IS NOT 1-DIMENSIONAL ---
        prices = data['Close'].values.flatten()
        dates = data.index

        info = ticker.info
        current_price = prices[-1]
        price_24h_ago = prices[0]
        
        # --- GENERAZIONE GRAFICO (STILE WHITE BACKGROUND) ---
        plt.figure(figsize=(10, 6))
        plt.style.use('default') 
        
        line_color = '#2ecc71' # Verde smeraldo chiaro
        
        plt.plot(dates, prices, color=line_color, linewidth=2)
        plt.fill_between(dates, prices, color=line_color, alpha=0.1)
        
        plt.title(f"{info.get('longName', ticker_symbol)} - 5 Day Performance", fontsize=14, pad=15)
        plt.grid(True, linestyle='--', alpha=0.5)
        
        plt.xticks(fontsize=8)
        plt.yticks(fontsize=8)
        
        chart_path = "performance_chart.png"
        plt.savefig(chart_path, bbox_inches='tight', facecolor='white')
        plt.close()

        # --- MESSAGGIO FORMATTATO ---
        name = info.get('longName', ticker_symbol)
        currency = info.get('currency', 'USD')
        volume_formatted = f"{info.get('regularMarketVolume', 0):,}".replace(",", ".")
        emoji = "📈" if current_price >= price_24h_ago else "📉"
        
        caption = (
            f"💰 **{name}** ({ticker_symbol})\n"
            f"───────────────────\n"
            f"💵 **Current Price:** {current_price:.2f} {currency}\n"
            f"🕒 **24h Ago:** {price_24h_ago:.2f} {currency}\n"
            f"{emoji} **Status:** {'Bullish' if current_price >= price_24h_ago else 'Bearish'}\n"
            f"───────────────────\n"
            f"📊 **Volume:** {volume_formatted}\n\n"
            f"💡 _Data provided by Kinetix AI_"
        )

        with open(chart_path, 'rb') as photo:
            await update.message.reply_photo(photo=photo, caption=caption, parse_mode='Markdown')
        
        os.remove(chart_path)

    except Exception as e:
        await update.message.reply_text(f"⚠️ Error: {str(e)}")

# --- COMANDO: /ADD (CON VALIDAZIONE) ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/add AAPL`", parse_mode='Markdown')
        return
    
    ticker = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("typing")

    try:
        # 1. Validazione reale con yfinance
        check = yf.Ticker(ticker)
        data = check.history(period="1d")
        
        # 2. Se non trova nulla, prova il formato Crypto (Ticker-USD)
        if data.empty and "-" not in ticker:
            crypto_ticker = f"{ticker}-USD"
            check_crypto = yf.Ticker(crypto_ticker)
            data_crypto = check_crypto.history(period="1d")
            if not data_crypto.empty:
                ticker = crypto_ticker
                data = data_crypto

        # 3. Se ancora vuoto, il ticker non esiste
        if data.empty:
            await update.message.reply_text(f"❌ Ticker **{ticker}** not found or invalid.", parse_mode='Markdown')
            return

        # 4. Inserimento nel Database
        db_manager.supabase.table("user_watchlists").insert({"chat_id": chat_id, "ticker": ticker}).execute()
        await update.message.reply_text(f"✅ **{ticker}** added to your watchlist!", parse_mode='Markdown')

    except Exception as e:
        if "duplicate key" in str(e).lower():
            await update.message.reply_text(f"⚠️ **{ticker}** is already in your watchlist.")
        else:
            await update.message.reply_text(f"⚠️ Error adding ticker: {ticker}")

# --- COMANDO: /LIST ---
async def list_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    res = db_manager.supabase.table("user_watchlists").select("ticker").eq("chat_id", chat_id).execute()
    if not res.data:
        await update.message.reply_text("📋 Your watchlist is empty.")
        return
    msg = "📋 **Your Watchlist:**\n" + "\n".join([f"• {i['ticker']}" for i in res.data])
    await update.message.reply_text(msg, parse_mode='Markdown')

# --- COMANDO: /REMOVE ---
async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args: return
    ticker = context.args[0].upper().replace("$", "")
    db_manager.supabase.table("user_watchlists").delete().eq("chat_id", chat_id).eq("ticker", ticker).execute()
    await update.message.reply_text(f"🗑️ **{ticker}** removed from your watchlist.", parse_mode='Markdown')

if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('remove', remove))
    application.add_handler(CommandHandler('list', list_watchlist))
    application.run_polling(drop_pending_updates=True)