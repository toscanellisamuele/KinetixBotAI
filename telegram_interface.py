import os
import matplotlib
# Forza l'uso del backend non interattivo per evitare crash su Koyeb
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
    """Messaggio di benvenuto con istruzioni chiare."""
    user_name = update.effective_user.first_name
    welcome_text = (
        f"Hi {user_name}! 👋 Welcome to **Kinetix AI**.\n\n"
        "I am your advanced financial assistant. I'll notify you only about the "
        "most impactful news regarding your favorite stocks and cryptos.\n\n"
        "**Available Commands:**\n"
        "🔹 `/price [TICKER]` - 5-day chart & financial data\n"
        "🔹 `/add [TICKER]` - Start following a stock (e.g., `/add AAPL`)\n"
        "🔹 `/remove [TICKER]` - Stop following a stock\n"
        "🔹 `/list` - See your active watchlist\n\n"
        "Get ready for institutional-grade insights! 🚀"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

# --- COMANDO: /PRICE (GRAFICO E DATI) ---
async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Genera un grafico professionale in Dark Mode e mostra i dati del ticker."""
    if not context.args:
        await update.message.reply_text("❌ Please specify a ticker. Example: `/price AAPL` or `/price BTC-USD`", parse_mode='Markdown')
        return

    ticker_symbol = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("upload_photo")

    try:
        # Recupero dati
        ticker = yf.Ticker(ticker_symbol)
        hist = ticker.history(period="5d")

        if hist.empty:
            await update.message.reply_text(f"❌ Could not find data for **{ticker_symbol}**. (Use -USD for cryptos)", parse_mode='Markdown')
            return

        # Calcolo performance e dati finanziari
        info = ticker.info
        current_price = hist['Close'].iloc[-1]
        prev_close = hist['Close'].iloc[0]
        perf_5d = ((current_price - prev_close) / prev_close) * 100
        name = info.get('longName', ticker_symbol)
        currency = info.get('currency', 'USD')

        # --- GENERAZIONE GRAFICO ESTETICO ---
        plt.figure(figsize=(12, 6))
        plt.plot(hist.index, hist['Close'], marker='o', linestyle='-', color='#00ff41', linewidth=2, markersize=4)
        
        # Styling Dark Mode
        ax = plt.gca()
        ax.set_facecolor('#121212')
        plt.gcf().set_facecolor('#121212')
        
        plt.title(f"{name} ({ticker_symbol}) - Last 5 Days", color='white', fontsize=14, pad=20)
        plt.grid(True, linestyle='--', alpha=0.1, color='white')
        plt.tick_params(colors='white')
        
        # Rimuove i bordi del grafico per un look più pulito
        for spine in ax.spines.values():
            spine.set_visible(False)

        chart_path = "kinetix_chart.png"
        plt.savefig(chart_path, facecolor='#121212', bbox_inches='tight')
        plt.close()

        # Messaggio finale carino
        emoji = "📈" if perf_5d >= 0 else "📉"
        caption = (
            f"💰 **{name} ({ticker_symbol})**\n\n"
            f"💵 **Price:** {current_price:.2f} {currency}\n"
            f"{emoji} **5D Perf:** {perf_5d:+.2f}%\n"
            f"📊 **Volume:** {info.get('regularMarketVolume', 'N/A')}\n\n"
            f"💡 _Institutional-grade data by Kinetix AI_"
        )

        with open(chart_path, 'rb') as photo:
            await update.message.reply_photo(photo=photo, caption=caption, parse_mode='Markdown')
        
        if os.path.exists(chart_path):
            os.remove(chart_path)

    except Exception as e:
        print(f"Error in price command: {e}")
        await update.message.reply_text(f"⚠️ Error retrieving data for {ticker_symbol}. Try again later.")

# --- COMANDO: /ADD ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/add TSLA`", parse_mode='Markdown')
        return
    ticker = context.args[0].upper().replace("$", "")
    try:
        db_manager.supabase.table("user_watchlist").insert({"chat_id": chat_id, "ticker": ticker}).execute()
        await update.message.reply_text(f"✅ **{ticker}** added to your watchlist!", parse_mode='Markdown')
    except:
        await update.message.reply_text(f"⚠️ **{ticker}** is already in your watchlist.", parse_mode='Markdown')

# --- COMANDO: /LIST ---
async def list_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    res = db_manager.supabase.table("user_watchlist").select("ticker").eq("chat_id", chat_id).execute()
    if not res.data:
        await update.message.reply_text("Your watchlist is empty. Use `/add` to start! 📥")
        return
    tickers = [f"• ${item['ticker']}" for item in res.data]
    await update.message.reply_text(f"📋 **Your Kinetix Watchlist:**\n\n" + "\n".join(tickers), parse_mode='Markdown')

# --- COMANDO: /REMOVE ---
async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker to remove. Example: `/remove AAPL`", parse_mode='Markdown')
        return
    ticker = context.args[0].upper().replace("$", "")
    db_manager.supabase.table("user_watchlist").delete().eq("chat_id", chat_id).eq("ticker", ticker).execute()
    await update.message.reply_text(f"🗑️ **{ticker}** removed.", parse_mode='Markdown')

# --- AVVIO DEL BOT ---
if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    
    # Registrazione handler
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('remove', remove))
    application.add_handler(CommandHandler('list', list_watchlist))
    
    print("Kinetix Bot is online and running...")
    # drop_pending_updates=True evita i conflitti all'avvio
    application.run_polling(drop_pending_updates=True)