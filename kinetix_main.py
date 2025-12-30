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
# Bot asincrono per python-telegram-bot v20+
tg_bot = Bot(token=TELEGRAM_TOKEN)

# Inizializzazione X (Twitter) API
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
    """Recupera le ultime notizie finanziarie con query restrittiva."""
    # MODIFICA 1: Query ottimizzata per evitare notizie non finanziarie (sport, ecc.)
    query = "(stock+market+OR+wall+street+OR+crypto+analysis+OR+earnings+report)"
    url = (
        f"https://newsapi.org/v2/everything?q={query}&"
        f"searchIn=title,description&"
        f"language=en&sortBy=publishedAt&pageSize=15&apiKey={NEWS_API_KEY}"
    )
    try:
        response = requests.get(url)
        if response.status_code == 200:
            return response.json().get('articles', [])
        print(f"Errore NewsAPI: {response.status_code}")
        return []
    except Exception as e:
        print(f"Errore di rete news: {e}")
        return []

async def send_to_telegram(analysis):
    """Invia analisi dettagliata e grafico ai sottoscrittori (Async)."""
    chat_ids = db.get_watchlist_users(analysis['ticker'])
    if not chat_ids:
        print(f"ℹ️ Nessun iscritto per {analysis['ticker']}. Salto Telegram.")
        return

    success = generate_5day_chart(analysis['ticker'], "chart.png")
    
    prefix = "🚨 **EMERGENCY ALERT** 🚨\n\n" if analysis['score'] == 10 else "📈 **KINETIX ANALYSIS**\n\n"
    
    message = (
        f"{prefix}"
        f"📊 **Asset:** ${analysis['ticker']}\n"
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
            print(f"Errore invio TG a {cid}: {e}")
    
    db.mark_as_posted(analysis['url_hash'], "tg")

def send_to_x(analysis):
    """Posta analisi su X usando API v2 per il testo e v1.1 per i media."""
    print(f"🐦 Tentativo di post su X per {analysis['ticker']}...")
    
    # Generiamo il grafico specifico per X
    chart_exists = generate_5day_chart(analysis['ticker'], "chart_x.png")
    
    try:
        media_id = None
        # Tentativo di caricamento immagine (usa API v1.1 via tweepy.API)
        if chart_exists:
            try:
                media = api_x.media_upload("chart_x.png")
                media_id = media.media_id
                print("📸 Immagine caricata correttamente su X.")
            except Exception as e:
                print(f"⚠️ Immagine non caricata su X (API v1.1 limit): {e}")

        # Invio del Tweet (usa API v2 via tweepy.Client)
        # Se media_id è presente lo aggiunge, altrimenti manda solo testo
        if media_id:
            client_x.create_tweet(
                text=analysis.get('x_tweet', 'Market Update'), 
                media_ids=[media_id]
            )
        else:
            client_x.create_tweet(
                text=analysis.get('x_tweet', 'Market Update')
            )
            
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        print(f"✅ Tweet inviato con successo per {analysis['ticker']}!")

    except Exception as e:
        print(f"❌ Errore critico X (v2): {e}")

async def process_cycle():
    """Logica principale: filtra, analizza e distribuisce."""
    print(f"--- Ciclo avviato: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
    articles = fetch_from_news_api()
    
    for article in articles:
        url_hash = hashlib.md5(article['url'].encode()).hexdigest()
        
        if db.is_news_processed(url_hash):
            continue
            
        print(f"Elaborazione: {article['title'][:50]}...")
        
        full_text = f"{article['title']}. {article['description']}"
        try:
            analysis = ai.analyze_news(full_text)
            analysis['url_hash'] = url_hash
            
            # Filtro di sicurezza aggiuntivo se l'AI rileva 'NONE' o ticker non valido
            if analysis['ticker'] == 'NONE' or analysis['score'] < 2:
                continue

        except Exception as e:
            print(f"Analisi AI fallita: {e}")
            continue

        db.save_news({
            "url_hash": url_hash,
            "ticker": analysis['ticker'],
            "score": analysis['score'],
            "sentiment": analysis['sentiment'],
            "x_tweet": analysis['x_tweet'],
            "tg_analysis": analysis['tg_analysis'],
            "target_zone": analysis.get('target_zone', 'N/A')
        })
        
        if analysis['score'] >= 8:
            await send_to_telegram(analysis)
            
        last_x = db.get_last_x_post_time()
        if last_x.tzinfo is None:
            last_x = last_x.replace(tzinfo=timezone.utc)
        
        now = datetime.now(timezone.utc)
        time_diff = now - last_x
        
        if analysis['score'] == 10 or (analysis['score'] >= 7 and time_diff.total_seconds() > 3600):
            send_to_x(analysis)

# MODIFICA 2: Gestione corretta dell'Event Loop per evitare 'RuntimeError: Event loop is closed'
async def main_loop():
    """Mantiene il loop attivo senza chiudere l'event loop di asyncio."""
    print("🚀 Kinetix AI Automation Operational...")
    while True:
        try:
            await process_cycle()
        except Exception as e:
            print(f"❌ Errore critico nel ciclo: {e}")
            
        sleep_time = get_dynamic_sleep_time()
        print(f"💤 Prossimo ciclo tra {sleep_time/60} minuti...")
        await asyncio.sleep(sleep_time) # Pausa asincrona corretta

if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except (KeyboardInterrupt, SystemExit):
        print("🛑 Bot interrotto manualmente.")