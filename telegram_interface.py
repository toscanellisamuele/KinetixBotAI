import os
import matplotlib
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from database_manager import DatabaseManager

# --- CONFIGURAZIONE INIZIALE ---
db_manager = DatabaseManager()
TOKEN = os.environ.get("TELEGRAM_TOKEN")

# --- COMANDO: /START ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    welcome_text = (
        f"Hi {user_name}! 👋 Welcome to **Kinetix AI**.\n\n"
        "**Available Commands:**\n"
        "🔹 `/price [TICKER]` - 5-day chart & detailed data\n"
        "🔹 `/add [TICKER]` - Follow a stock/crypto\n"
        "🔹 `/remove [TICKER]` - Stop following\n"
        "🔹 `/list` - Your watchlist\n"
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
        # Scarichiamo 2 giorni per avere il dato di "24h fa" preciso
        hist = ticker.history(period="2d")
        
        if hist.empty or len(hist) < 1:
            await update.message.reply_text(f"❌ No data for **{ticker_symbol}**.", parse_mode='Markdown')
            return

        info = ticker.info
        current_price = hist['Close'].iloc[-1]
        # Prezzo di circa 24 ore fa (chiusura della sessione precedente)
        price_24h_ago = hist['Close'].iloc[0] if len(hist) > 1 else current_price
        
        name = info.get('longName', ticker_symbol)
        currency = info.get('currency', 'USD')
        
        # Formattazione Volume con i punti (es: 1.000.000)
        volume_raw = info.get('regularMarketVolume', 0)
        volume_formatted = f"{volume_raw:,}".replace(",", ".")

        # --- GENERAZIONE GRAFICO ---
        hist_5d = ticker.history(period="5d")
        plt.figure(figsize=(12, 6))
        plt.plot(hist_5d.index, hist_5d['Close'], color='#00ff41', linewidth=2)
        plt.fill_between(hist_5d.index, hist_5d['Close'], alpha=0.1, color='#00ff41')
        plt.title(f"{name} - 5 Day Trend", color='white')
        plt.style.use('dark_background')
        chart_path = "p.png"
        plt.savefig(chart_path, bbox_inches='tight')
        plt.close()

        # --- MESSAGGIO FORMATTATO CON LINEE ---
        # Usiamo linee di separazione e il prezzo 24h
        emoji = "📈" if current_price >= price_24h_ago else "📉"
        
        caption = (
            f"💰 **{name}** ({ticker_symbol})\n"
            f"───────────────────\n" # Linea di separazione
            f"💵 **Current Price:** {current_price:.2f} {currency}\n"
            f"🕒 **24h Ago:** {price_24h_ago:.2f} {currency}\n"
            f"{emoji} **Status:** {'Bullish' if current_price >= price_24h_ago else 'Bearish'}\n"
            f"───────────────────\n" # Linea di separazione
            f"📊 **Volume:** {volume_formatted}\n\n"
            f"💡 _Data provided by Kinetix AI_"
        )

        with open(chart_path, 'rb') as photo:
            await update.message.reply_photo(photo=photo, caption=caption, parse_mode='Markdown')
        
        os.remove(chart_path)

    except Exception as e:
        await update.message.reply_text(f"⚠️ Error: {str(e)}")

# --- COMANDO: /ADD ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args: return
    ticker = context.args[0].upper()
    try:
        # Corretto in 'user_watchlists'
        db_manager.supabase.table("user_watchlists").insert({"chat_id": chat_id, "ticker": ticker}).execute()
        await update.message.reply_text(f"✅ **{ticker}** added!", parse_mode='Markdown')
    except:
        await update.message.reply_text("⚠️ Already in watchlist.")

# --- COMANDO: /LIST ---
async def list_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    # Corretto in 'user_watchlists'
    res = db_manager.supabase.table("user_watchlists").select("ticker").eq("chat_id", chat_id).execute()
    if not res.data:
        await update.message.reply_text("Watchlist empty.")
        return
    msg = "📋 **Watchlist:**\n" + "\n".join([f"• {i['ticker']}" for i in res.data])
    await update.message.reply_text(msg, parse_mode='Markdown')

# --- COMANDO: /REMOVE ---
async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args: return
    ticker = context.args[0].upper()
    # Corretto in 'user_watchlists'
    db_manager.supabase.table("user_watchlists").delete().eq("chat_id", chat_id).eq("ticker", ticker).execute()
    await update.message.reply_text(f"🗑️ **{ticker}** removed.", parse_mode='Markdown')

if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('remove', remove))
    application.add_handler(CommandHandler('list', list_watchlist))
    application.run_polling(drop_pending_updates=True)