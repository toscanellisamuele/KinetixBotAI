import os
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
        "I am your advanced financial assistant. I'll notify you only about the "
        "most impactful news regarding your favorite stocks and cryptos.\n\n"
        "**Available Commands:**\n"
        "🔹 `/add [TICKER]` - Start following a stock (e.g., `/add AAPL` or `/add BTC`)\n"
        "🔹 `/remove [TICKER]` - Stop following a stock\n"
        "🔹 `/list` - See your active watchlist\n\n"
        "Get ready for institutional-grade insights! 🚀"
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Please specify a ticker. Example: `/add TSLA`", parse_mode='Markdown')
        return

    ticker = context.args[0].upper().replace("$", "")
    
    # Inserimento su Supabase
    try:
        db_manager.supabase.table("user_watchlist").insert({
            "chat_id": chat_id,
            "ticker": ticker
        }).execute()
        await update.message.reply_text(f"✅ **{ticker}** has been added to your watchlist! I'll notify you of any major moves. 📈", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"⚠️ You are already following **{ticker}** or there was an error.", parse_mode='Markdown')

async def remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if not context.args:
        await update.message.reply_text("❌ Please specify a ticker to remove. Example: `/remove TSLA`", parse_mode='Markdown')
        return

    ticker = context.args[0].upper().replace("$", "")
    
    try:
        db_manager.supabase.table("user_watchlist").delete().eq("chat_id", chat_id).eq("ticker", ticker).execute()
        await update.message.reply_text(f"🗑️ **{ticker}** removed from your watchlist.", parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ Error: Could not remove **{ticker}**.", parse_mode='Markdown')

async def list_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    res = db_manager.supabase.table("user_watchlist").select("ticker").eq("chat_id", chat_id).execute()
    
    if not res.data:
        await update.message.reply_text("Your watchlist is currently empty. Use `/add` to start! 📥")
        return

    tickers = [item['ticker'] for item in res.data]
    list_text = "📋 **Your Kinetix Watchlist:**\n\n" + "\n".join([f"• ${t}" for t in tickers])
    await update.message.reply_text(list_text, parse_mode='Markdown')

if __name__ == '__main__':
    application = ApplicationBuilder().token(TOKEN).build()
    
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('remove', remove))
    application.add_handler(CommandHandler('list', list_watchlist))
    
    print("Kinetix Telegram Interface is running...")
    application.run_polling()