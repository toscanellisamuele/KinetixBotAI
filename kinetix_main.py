import os
import time
import hashlib
import requests
import tweepy
import asyncio
from datetime import datetime, timedelta, timezone
from telegram import Bot
from database_manager import DatabaseManager
from ai_engine import AIEngine
from chart_generator import generate_5day_chart

# --- CONFIGURAZIONE ---
NEWS_API_KEY = os.environ.get("NEWS_API_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")

# Inizializzazione DB e AI
db = DatabaseManager()
ai = AIEngine()
tg_bot = Bot(token=TELEGRAM_TOKEN)

# Inizializzazione X (Twitter) API - v1.1 per Media, v2 per Tweets
auth = tweepy.OAuthHandler(os.environ.get("X_API_KEY"), os.environ.get("X_API_SECRET"))
auth.set_access_token(os.environ.get("X_ACCESS_TOKEN"), os.environ.get("X_ACCESS_SECRET"))
api_x = tweepy.API(auth, wait_on_rate_limit=True)

client_x = tweepy.Client(
    bearer_token=os.environ.get("X_BEARER_TOKEN"),
    consumer_key=os.environ.get("X_API_KEY"),
    consumer_secret=os.environ.get("X_API_SECRET"),
    access_token=os.environ.get("X_ACCESS_TOKEN"),
    access_token_secret=os.environ.get("X_ACCESS_SECRET")
)

def get_dynamic_sleep_time():
    """Ottimizza le chiamate: 15m durante il mercato, 30m di notte."""
    now = datetime.now(timezone.utc)
    if 8 <= now.hour <= 22:
        return 900  # 15 minuti
    else:
        return 1800 # 30 minuti

def fetch_from_news_api():
    """Recupera solo notizie recenti con filtri di esclusione sportiva."""
    exclude_terms = "-nfl -nba -nhl -soccer -football -playoffs -jets -broncos -lions -texans -penguins"
    query = f"(stock+market+OR+wall+street+OR+crypto+analysis) {exclude_terms}"
    
    # FORZATURA FRESCHEZZA: Chiediamo solo notizie delle ultime 2 ore
    from_time = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%S')
    
    url = (
        f"https://newsapi.org/v2/everything?q={query}&"
        f"from={from_time}&"
        f"searchIn=title&" 
        f"language=en&sortBy=publishedAt&pageSize=15&apiKey={NEWS_API_KEY}"
    )
    try:
        response = requests.get(url)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            forbidden = ['match', 'game', 'vs', 'scored', 'odds', 'coach', 'highlights']
            valid_articles = [
                a for a in articles 
                if not any(word in a['title'].lower() for word in forbidden)
            ]
            return valid_articles
        return []
    except Exception as e:
        print(f"Errore rete news: {e}")
        return []

async def send_to_telegram(analysis):
    """Invia analisi dettagliata e grafico ai sottoscrittori."""
    chat_ids = db.get_watchlist_users(analysis['ticker'])
    if not chat_ids: return

    success = generate_5day_chart(analysis['ticker'], "chart.png")
    prefix = "🚨 **EMERGENCY ALERT** 🚨\n\n" if analysis['score'] == 10 else "📈 **KINETIX ANALYSIS**\n\n"
    
    message = (
        f"{prefix}📊 **Asset:** ${analysis['ticker']}\n"
        f"🎯 **Target Zone:** {analysis.get('target_zone', 'N/A')}\n"
        f"🌡️ **Sentiment:** {analysis['sentiment'].upper()} ({analysis['score']}/10)\n"
        f"───────────────────\n"
        f"{analysis.get('tg_analysis', 'No detailed analysis available.')}\n"
    )
    
    for cid in chat_ids:
        try:
            if success:
                with open("chart.png", "rb") as photo:
                    await tg_bot.send_photo(chat_id=cid, photo=photo, caption=message, parse_mode='Markdown')
            else:
                await tg_bot.send_message(chat_id=cid, text=message, parse_mode='Markdown')
        except Exception as e:
            print(f"Errore TG: {e}")
    db.mark_as_posted(analysis['url_hash'], "tg")

def send_to_x(analysis):
    """Posta analisi su X con lo stesso formato di Telegram."""
    chart_filename = f"chart_x_{analysis['ticker']}.png"
    chart_exists = generate_5day_chart(analysis['ticker'], chart_filename)
    try:
        media_id = None
        if chart_exists:
            try:
                media = api_x.media_upload(chart_filename)
                media_id = media.media_id
            except: pass

        if media_id:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'), media_ids=[media_id])
        else:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'))
            
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        if os.path.exists(chart_filename): os.remove(chart_filename)
    except Exception as e:
        print(f"Errore X: {e}")

async def process_cycle():
    """Logica principale: filtra, analizza e distribuisce."""
    print(f"--- Ciclo avviato: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
    articles = fetch_from_news_api()
    
    for article in articles:
        # HASH del TITOLO per stabilità contro URL dinamici
        title_for_hash = article['title'].strip().lower()
        url_hash = hashlib.md5(title_for_hash.encode()).hexdigest()
        
        if db.is_news_processed(url_hash):
            print(f"⏩ Salto duplicato (Titolo): {article['title'][:40]}...")
            continue
            
        print(f"🔍 Elaborazione Nuova: {article['title'][:50]}...")
        
        try:
            analysis = ai.analyze_news(f"{article['title']}. {article['description']}")
            analysis['url_hash'] = url_hash
            
            if analysis['ticker'] == 'NONE' or analysis['score'] < 2:
                db.save_news({"url_hash": url_hash, "ticker": "NONE", "score": 1, "sentiment": "neutral"})
                continue

            db.save_news({
                "url_hash": url_hash, "ticker": analysis['ticker'], "score": analysis['score'],
                "sentiment": analysis['sentiment'], "x_tweet": analysis['x_tweet'],
                "tg_analysis": analysis['tg_analysis'], "target_zone": analysis.get('target_zone', 'N/A')
            })
            
            if analysis['score'] >= 8:
                await send_to_telegram(analysis)
                
            last_x = db.get_last_x_post_time()
            if last_x.tzinfo is None: last_x = last_x.replace(tzinfo=timezone.utc)
            
            if analysis['score'] == 10 or (analysis['score'] >= 7 and (datetime.now(timezone.utc) - last_x).total_seconds() > 3600):
                send_to_x(analysis)

        except Exception as e:
            print(f"Errore durante l'analisi: {e}")
            continue

async def main_loop():
    """Mantiene il loop attivo gestendo avvio e attesa."""
    print("🚀 Kinetix AI Automation Operational...")
    await asyncio.sleep(5) 
    
    while True:
        try:
            await process_cycle()
        except Exception as e:
            print(f"❌ Errore critico nel ciclo: {e}")
            
        sleep_time = get_dynamic_sleep_time()
        print(f"💤 Ciclo terminato. Prossimo controllo tra {sleep_time/60} minuti...")
        await asyncio.sleep(sleep_time) 

if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except (KeyboardInterrupt, SystemExit):
        print("🛑 Bot interrotto manualmente.")