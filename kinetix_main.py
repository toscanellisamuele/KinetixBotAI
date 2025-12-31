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
    """Versione di emergenza per forzare il recupero di QUALSIASI news finanziaria."""
    # Riduciamo la query all'osso per massimizzare le probabilità
    query = "finance OR stocks OR crypto OR market"
    
    # Estendiamo a 48 ore per essere sicuri di prendere le ultime notizie caricate
    from_time = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime('%Y-%m-%dT%H:%M:%S')
    
    url = (
        f"https://newsapi.org/v2/everything?q={query}&"
        f"from={from_time}&"
        f"language=en&sortBy=publishedAt&pageSize=100&apiKey={NEWS_API_KEY}"
    )
    try:
        response = requests.get(url)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            print(f"📡 API CALL: Ricevuti {len(articles)} articoli (Finestra 48h).")
            return articles
        print(f"❌ ERRORE API ({response.status_code}): {response.text}")
        return []
    except Exception as e:
        print(f"❌ ERRORE RETE: {e}")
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
            print(f"Errore TG per {cid}: {e}")
    db.mark_as_posted(analysis['url_hash'], "tg")

def send_to_x(analysis):
    """Posta analisi su X."""
    chart_filename = f"chart_x_{analysis['ticker']}.png"
    chart_exists = generate_5day_chart(analysis['ticker'], chart_filename)
    try:
        media_id = None
        if chart_exists:
            try:
                media = api_x.media_upload(chart_filename)
                media_id = media.media_id
            except Exception as e:
                print(f"⚠️ Media upload X fallito: {e}")

        if media_id:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'), media_ids=[media_id])
        else:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'))
            
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        if os.path.exists(chart_filename): os.remove(chart_filename)
    except Exception as e:
        print(f"❌ Errore critico X: {e}")

async def process_cycle():
    """Ciclo con log obbligatori e salvataggio garantito su Supabase."""
    print(f"--- Ciclo avviato: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
    articles = fetch_from_news_api()
    
    if not articles:
        print("ℹ️ Nessun articolo nel feed NewsAPI.")
        return

    for article in articles:
        title_for_hash = article['title'].strip().lower()
        url_hash = hashlib.md5(title_for_hash.encode()).hexdigest()
        
        if db.is_news_processed(url_hash):
            continue
            
        print(f"🔍 Analisi AI per: {article['title'][:60]}...")
        
        try:
            full_text = f"{article['title']}. {article['description']}"
            analysis = ai.analyze_news(full_text)
            analysis['url_hash'] = url_hash
            
            # SALVATAGGIO OBBLIGATORIO: Questo popolerà Supabase anche se l'AI scarta la news
            db.save_news({
                "url_hash": url_hash, 
                "ticker": analysis['ticker'], 
                "score": analysis['score'],
                "sentiment": analysis['sentiment'], 
                "x_tweet": analysis.get('x_tweet', ''),
                "tg_analysis": analysis.get('tg_analysis', ''), 
                "target_zone": analysis.get('target_zone', 'N/A')
            })

            # Filtro per l'invio (non per il salvataggio)
            if analysis['ticker'] == 'NONE' or analysis['score'] < 3:
                print(f"🗑️ Scartata: Ticker={analysis['ticker']}, Score={analysis['score']}")
                continue

            print(f"🔥 VALIDA: {analysis['ticker']} (Score: {analysis['score']})")
            
            if analysis['score'] >= 8:
                await send_to_telegram(analysis)
                
            last_x = db.get_last_x_post_time()
            if last_x.tzinfo is None: last_x = last_x.replace(tzinfo=timezone.utc)
            
            if analysis['score'] == 10 or (analysis['score'] >= 7 and (datetime.now(timezone.utc) - last_x).total_seconds() > 3600):
                send_to_x(analysis)

        except Exception as e:
            print(f"❌ Errore analisi per questa news: {e}")

async def main_loop():
    print("🚀 Kinetix AI - DEEP DEBUG MODE OPERATIONAL...")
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
        print("🛑 Bot interrotto.")