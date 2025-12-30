import os
import matplotlib
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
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
        "🔹 `/price [TICKER]` - Real-time institutional chart\n"
        "🔹 `/add [TICKER]` - Follow a stock/crypto\n"
        "🔹 `/remove [TICKER]` - Stop following\n"
        "🔹 `/list` - Your personal watchlist\n"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

# --- COMANDO: /PRICE (GRAFICO PREMIUM ZOOMATO) ---
async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/price AAPL`", parse_mode='Markdown')
        return

    ticker_symbol = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("upload_photo")

    try:
        ticker = yf.Ticker(ticker_symbol)
        # Scarichiamo i dati (5 giorni, intervallo 60m per pulizia)
        data = yf.download(ticker_symbol, period="5d", interval="60m")
        
        if data.empty:
            await update.message.reply_text(f"❌ No data found for **{ticker_symbol}**.", parse_mode='Markdown')
            return

        prices = data['Close'].values.flatten()
        dates = data.index

        # --- LOGICA ZOOM DINAMICO (IDENTICA ALLE NEWS) ---
        p_min = prices.min()
        p_max = prices.max()
        p_range = p_max - p_min
        margin = p_range * 0.03 if p_range > 0 else p_min * 0.01

        # Generazione Grafico Style Ultra-Clean
        fig, ax = plt.subplots(figsize=(10, 5), dpi=120)
        ax.set_facecolor('white')
        
        # Linea Verde Trading
        ax.plot(dates, prices, color='#00C805', linewidth=2.5, antialiased=True)
        ax.fill_between(dates, prices, p_min - margin, color='#00C805', alpha=0.08)

        # Zoom asse Y
        ax.set_ylim(p_min - margin, p_max + margin)

        # Estetica Moderna
        for spine in ['top', 'right']:
            ax.spines[spine].set_visible(False)
        ax.spines['left'].set_color('#eeeeee')
        ax.spines['bottom'].set_color('#eeeeee')
        ax.grid(True, linestyle='--', alpha=0.3, color='#cccccc')
        
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
        plt.xticks(fontsize=9, color='#666666')
        plt.yticks(fontsize=9, color='#666666')
        plt.title(f"{ticker_symbol} - 5 Day Institutional View", fontsize=12, fontweight='bold', color='#333333')

        chart_path = "price_chart.png"
        plt.savefig(chart_path, bbox_inches='tight', facecolor='white')
        plt.close()

        # --- DATI E MESSAGGIO ---
        info = ticker.info
        current_price = prices[-1]
        price_24h_ago = prices[0]
        name = info.get('longName', ticker_symbol)
        currency = info.get('currency', 'USD')
        emoji = "📈" if current_price >= price_24h_ago else "📉"
        
        caption = (
            f"💰 **{name}** ({ticker_symbol})\n"
            f"───────────────────\n"
            f"💵 **Current Price:** {current_price:.2f} {currency}\n"
            f"🕒 **Period Start:** {price_24h_ago:.2f} {currency}\n"
            f"{emoji} **Status:** {'BULLISH' if current_price >= price_24h_ago else 'BEARISH'}\n"
            f"───────────────────\n"
            f"📊 **Volume:** {info.get('regularMarketVolume', 0):,}\n\n"
            f"💡 _Data analyzed by Kinetix Premium Engine_"
        )

        with open(chart_path, 'rb') as photo:
            await update.message.reply_photo(photo=photo, caption=caption, parse_mode='Markdown')
        
        os.remove(chart_path)

    except Exception as e:
        await update.message.reply_text(f"⚠️ Market Data Error: {str(e)}")

# --- COMANDO: /ADD (CON VALIDAZIONE REALE) ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Specify a ticker. Example: `/add AAPL`", parse_mode='Markdown')
        return
    
    ticker = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("typing")

    try:
        # Validazione
        check = yf.Ticker(ticker)
        data = check.history(period="1d")
        
        if data.empty and "-" not in ticker:
            crypto_ticker = f"{ticker}-USD"
            check_crypto = yf.Ticker(crypto_ticker)
            data_crypto = check_crypto.history(period="1d")
            if not data_crypto.empty:
                ticker = crypto_ticker
                data = data_crypto

        if data.empty:
            await update.message.reply_text(f"❌ Ticker **{ticker}** not found.", parse_mode='Markdown')
            return

        db_manager.supabase.table("user_watchlists").insert({"chat_id": chat_id, "ticker": ticker}).execute()
        await update.message.reply_text(f"✅ **{ticker}** added to your premium watchlist!", parse_mode='Markdown')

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
    msg = "📋 **Your Premium Watchlist:**\n" + "\n".join([f"• {i['ticker']}" for i in res.data])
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