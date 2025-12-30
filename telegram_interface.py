import os
import matplotlib
# Questa riga DEVE stare prima di importare pyplot
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from database_manager import DatabaseManager

# Inizializzazione
db_manager = DatabaseManager()
TOKEN = os.environ.get("TELEGRAM_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    welcome_text = (
        f"Hi {user_name}! 👋 Welcome to **Kinetix AI**.\n\n"
        "I am your financial assistant. Use the menu to manage your watchlist or check prices.\n\n"
        "**Main Commands:**\n"
        "🔹 `/price [TICKER]` - 5-day chart & data\n"
        "🔹 `/add [TICKER]` - Follow a stock/crypto\n"
        "🔹 `/list` - See your watchlist\n"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/price AAPL` or `/price BTC-USD`")
        return

    ticker_symbol = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("upload_photo")

    try:
        ticker = yf.Ticker(ticker_symbol)
        hist = ticker.history(period="5d")

        if hist.empty:
            await update.message.reply_text(f"❌ No data found for {ticker_symbol}.")
            return

        # Dati per il messaggio
        info = ticker.info
        current_price = hist['Close'].iloc[-1]
        prev_close = hist['Close'].iloc[0]
        perf_5d = ((current_price - prev_close) / prev_close) * 100
        name = info.get('longName', ticker_symbol)

        # Creazione Grafico (Dark Mode)
        plt.figure(figsize=(10, 5))
        plt.plot(hist.index, hist['Close'], marker='o', color='#00ff41', linewidth=2)
        plt.title(f"{name} - 5 Day Performance", color='white')
        plt.grid(True, alpha=0.2)
        
        # Styling scuro per Telegram
        ax = plt.gca()
        ax.set_facecolor('#121212')
        plt.gcf().set_facecolor('#121212')
        ax.tick_params(axis='x', colors='white')
        ax.tick_params(axis='y', colors='white')

        chart_path = "price_chart.png"
        plt.savefig(chart_path, facecolor='#121212')
        plt.close()

        emoji = "📈" if perf_5d >= 0 else "📉"
        caption = (
            f"💰 **{name}**\n\n"
            f"💵 Price: **{current_price:.2f}**\n"
            f"{emoji} 5D Perf: **{perf_5d:+.2f}%**\n\n"
            f"💡 _Kinetix AI Analysis_"
        )

        with open(chart_path, 'rb') as photo:
            await update.message.reply_photo(photo=photo, caption=caption, parse_mode='Markdown')
        
        os.remove(chart_path)

    except Exception as e:
        print(f"Error: {e}")
        await update.message.reply_text("⚠️ Error retrieving data.")

async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    ticker = context.args[0].upper() if context.args else None
    if not ticker:
        await update.message.reply_text("❌ Usage: `/add AAPL`")
        return
    db_manager.supabase.table("user_watchlist").insert({"chat_id": chat_id, "ticker": ticker}).execute()
    await update.message.reply_text(f"✅ {ticker} added!")

async def list_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    res = db_manager.supabase.table("user_watchlist").select("ticker").eq("chat_id", chat_id).execute()
    tickers = [f"• ${i['ticker']}" for i in res.data]
    await update.message.reply_text("📋 **Watchlist:**\n" + "\n".join(tickers), parse_mode='Markdown')

if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('list', list_watchlist))
    
    print("Kinetix Bot is online...")
    application.run_polling(drop_pending_updates=True)