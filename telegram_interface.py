import os
import matplotlib
matplotlib.use('Agg') # Necessario per far girare matplotlib su server senza monitor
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
        await update.message.reply_text("❌ Specify a ticker. Example: `/price AAPL` o `/price BTC-USD`", parse_mode='Markdown')
        return

    ticker_symbol = context.args[0].upper().replace("$", "")
    await update.message.reply_chat_action("upload_photo")

    try:
        ticker = yf.Ticker(ticker_symbol)
        # Dati intraday (1 giorno) con intervallo di 2 minuti per una linea fluida
        hist_daily = ticker.history(period="1d", interval="2m")
        # Dati storici (2 giorni) per il calcolo del confronto a 24 ore
        hist_prev = ticker.history(period="2d")
        
        if hist_daily.empty:
            await update.message.reply_text(f"❌ No data found for **{ticker_symbol}**.", parse_mode='Markdown')
            return

        info = ticker.info
        current_price = hist_daily['Close'].iloc[-1]
        price_24h_ago = hist_prev['Close'].iloc[0] if len(hist_prev) > 1 else current_price
        
        # --- GENERAZIONE GRAFICO GIORNALIERO ---
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(10, 5))
        
        # Colore dinamico in base al trend giornaliero
        color = '#00ff41' if current_price >= price_24h_ago else '#ff3333'
        
        # Plot della linea del prezzo
        ax.plot(hist_daily.index, hist_daily['Close'], color=color, linewidth=2, antialiased=True)
        # Area sfumata sotto la linea
        ax.fill_between(hist_daily.index, hist_daily['Close'], alpha=0.1, color=color)
        # Linea tratteggiata di riferimento (prezzo 24h fa)
        ax.axhline(y=price_24h_ago, color='white', linestyle='--', alpha=0.3, linewidth=1)

        plt.title(f"{ticker_symbol} - Intraday Performance", color='white', fontsize=12, pad=10)
        plt.axis('off') 
        
        chart_path = "daily_chart.png"
        plt.savefig(chart_path, bbox_inches='tight', facecolor='black')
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

# --- COMANDO: /ADD ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Usage: `/add BTC`", parse_mode='Markdown')
        return
        
    ticker = context.args[0].upper().replace("$", "")
    
    try:
        # Inserimento nel DB (user_watchlists plurale)
        db_manager.supabase.table("user_watchlists").insert({
            "chat_id": chat_id, 
            "ticker": ticker
        }).execute()
        
        await update.message.reply_text(f"✅ **{ticker}** added to your watchlist!", parse_mode='Markdown')
        
    except Exception:
        # Se il vincolo UNIQUE di Supabase blocca l'inserimento
        await update.message.reply_text(
            f"⚠️ **Note:** {ticker} is already in your watchlist.", 
            parse_mode='Markdown'
        )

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
    if not context.args:
        await update.message.reply_text("❌ Usage: `/remove BTC`", parse_mode='Markdown')
        return
        
    ticker = context.args[0].upper().replace("$", "")
    db_manager.supabase.table("user_watchlists").delete().eq("chat_id", chat_id).eq("ticker", ticker).execute()
    await update.message.reply_text(f"🗑️ **{ticker}** removed from your watchlist.", parse_mode='Markdown')

# --- AVVIO APPLICAZIONE ---
if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('price', price))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('remove', remove))
    application.add_handler(CommandHandler('list', list_watchlist))
    
    print("Kinetix Telegram Interface is running...")
    application.run_polling(drop_pending_updates=True)