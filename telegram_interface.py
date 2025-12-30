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

# --- FUNZIONE DI RISOLUZIONE NOMI/TICKER ---
def resolve_ticker(user_input):
    """Converte un nome (Amazon, Silver) nel ticker corretto (AMZN, SI=F)."""
    user_input = user_input.strip().upper()
    
    # 1. Mappatura manuale per Asset specifici e Commodity
    manual_mapping = {
        "SILVER": "SI=F",
        "GOLD": "GC=F",
        "OIL": "CL=F",
        "GAS": "NG=F",
        "PLATINUM": "PL=F",
        "BITCOIN": "BTC-USD",
        "ETHEREUM": "ETH-USD",
        "NATURAL GAS": "NG=F",
        "CRUDE OIL": "CL=F"
    }
    
    if user_input in manual_mapping:
        return manual_mapping[user_input]
    
    # 2. Ricerca intelligente tramite yfinance
    try:
        search = yf.Search(user_input, max_results=1)
        if search.quotes:
            return search.quotes[0]['symbol']
    except Exception:
        pass
        
    return user_input # Ritorna l'originale se la ricerca fallisce

# --- COMANDO: /START ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    welcome_text = (
        f"Hi {user_name}! 👋 Welcome to **Kinetix AI**.\n\n"
        "**Available Commands:**\n"
        "🔹 `/price [NAME/TICKER]` - Real-time institutional chart\n"
        "🔹 `/add [NAME/TICKER]` - Follow a stock/crypto\n"
        "🔹 `/remove [TICKER]` - Stop following\n"
        "🔹 `/list` - Your personal watchlist\n"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

# --- COMANDO: /PRICE (GRAFICO PREMIUM ZOOMATO) ---
async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Specify a name or ticker. Example: `/price Amazon`", parse_mode='Markdown')
        return

    # Risoluzione Nome -> Ticker
    raw_input = " ".join(context.args)
    ticker_symbol = resolve_ticker(raw_input)
    
    await update.message.reply_chat_action("upload_photo")

    try:
        ticker = yf.Ticker(ticker_symbol)
        data = yf.download(ticker_symbol, period="5d", interval="60m")
        
        if data.empty:
            await update.message.reply_text(f"❌ No data found for **{ticker_symbol}**.", parse_mode='Markdown')
            return

        prices = data['Close'].values.flatten()
        dates = data.index

        # --- LOGICA ZOOM DINAMICO ---
        p_min = prices.min()
        p_max = prices.max()
        p_range = p_max - p_min
        margin = p_range * 0.03 if p_range > 0 else p_min * 0.01

        fig, ax = plt.subplots(figsize=(10, 5), dpi=120)
        ax.set_facecolor('white')
        
        ax.plot(dates, prices, color='#00C805', linewidth=2.5, antialiased=True)
        ax.fill_between(dates, prices, p_min - margin, color='#00C805', alpha=0.08)
        ax.set_ylim(p_min - margin, p_max + margin)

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

# --- COMANDO: /ADD (CON VALIDAZIONE E RISOLUZIONE NOME) ---
async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Specify a name or ticker. Example: `/add Bitcoin`", parse_mode='Markdown')
        return
    
    raw_input = " ".join(context.args)
    ticker = resolve_ticker(raw_input)
    
    await update.message.reply_chat_action("typing")

    try:
        check = yf.Ticker(ticker)
        data = check.history(period="1d")
        
        if data.empty:
            await update.message.reply_text(f"❌ Could not resolve **{raw_input}** into a valid ticker.", parse_mode='Markdown')
            return

        db_manager.supabase.table("user_watchlists").insert({"chat_id": chat_id, "ticker": ticker}).execute()
        await update.message.reply_text(f"✅ **{ticker}** added to your premium watchlist!", parse_mode='Markdown')

    except Exception as e:
        if "duplicate key" in str(e).lower():
            await update.message.reply_text(f"⚠️ **{ticker}** is already in your watchlist.")
        else:
            await update.message.reply_text(f"⚠️ Error adding asset: {ticker}")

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
    
    raw_input = " ".join(context.args)
    ticker = resolve_ticker(raw_input)
    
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