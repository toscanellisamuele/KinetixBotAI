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

db = DatabaseManager()
ai = AIEngine()
tg_bot = Bot(token=TELEGRAM_TOKEN)

# Inizializzazione X (Twitter)
try:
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
    print("✅ Configurazione API X completata.")
except Exception as e:
    print(f"❌ Errore API X: {e}")

def get_dynamic_sleep_time():
    now = datetime.now(timezone.utc)
    if 8 <= now.hour <= 22:
        return 900  # 15 minuti durante l'operatività mercati
    else:
        return 1800 # 30 minuti di notte

def fetch_from_news_api():
    """Filtro ad ampio spettro: Massimizza la ricezione news senza eccedere il limite API."""
    # Abbiamo aggiunto termini come 'stocks', 'forex', 'fed' e 'nasdaq' 
    # che sono i motori principali delle news del 2 Gennaio.
    query = "(stocks OR market OR crypto OR 'price target' OR 'nasdaq' OR 'fed' OR 'investing')"
    
    # Portiamo la finestra a 12 ore. In questo modo, se il bot ha saltato qualcosa 
    # durante la notte asiatica o l'apertura europea, lo recupera ora.
    from_time = (datetime.now(timezone.utc) - timedelta(hours=12)).strftime('%Y-%m-%dT%H:%M:%S')
    
    url = (
        f"https://newsapi.org/v2/everything?q={query}&"
        f"from={from_time}&"
        f"language=en&sortBy=publishedAt&pageSize=15&apiKey={NEWS_API_KEY}"
    )
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            if articles:
                print(f"📡 NewsAPI: Recuperati {len(articles)} articoli (Finestra 12h).")
            else:
                print("📡 NewsAPI: Ancora nessuna notizia trovata con i nuovi filtri.")
            return articles if articles is not None else []
        
        print(f"⚠️ Errore API {response.status_code}: {response.text}")
        return []
    except Exception as e:
        print(f"❌ Errore di connessione: {e}")
        return []

async def send_to_telegram(analysis):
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
            print(f"❌ Errore TG: {e}")
    db.mark_as_posted(analysis['url_hash'], "tg")

def send_to_x(analysis):
    print(f"🐦 Tentativo di pubblicazione su X per ${analysis['ticker']}...")
    chart_filename = f"chart_x_{analysis['ticker']}.png"
    chart_exists = generate_5day_chart(analysis['ticker'], chart_filename)
    try:
        media_id = None
        if chart_exists:
            try:
                media = api_x.media_upload(chart_filename)
                media_id = media.media_id
            except Exception as e:
                print(f"⚠️ Errore media X: {e}")
        if media_id:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'), media_ids=[media_id])
        else:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'))
        print(f"🚀 Tweet pubblicato per ${analysis['ticker']}!")
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        if os.path.exists(chart_filename): os.remove(chart_filename)
    except Exception as e:
        print(f"❌ FALLIMENTO X: {e}")

async def process_cycle():
    print(f"--- Ciclo avviato: {datetime.now().strftime('%H:%M:%S')} ---")
    articles = fetch_from_news_api()
    for article in articles:
        title_for_hash = article['title'].strip().lower()
        url_hash = hashlib.md5(title_for_hash.encode()).hexdigest()
        
        # Saltiamo duplicati SENZA stampare nulla per tenere il log pulito
        if db.is_news_processed(url_hash):
            continue
            
        print(f"🧠 Nuova news pertinente trovata: {article['title'][:50]}...")
        try:
            full_text = f"{article['title']}. {article['description']}"
            analysis = ai.analyze_news(full_text)
            analysis['url_hash'] = url_hash
            
            db.save_news({
                "url_hash": url_hash, "ticker": analysis['ticker'], "score": analysis['score'],
                "sentiment": analysis['sentiment'], "x_tweet": analysis.get('x_tweet', ''),
                "tg_analysis": analysis.get('tg_analysis', ''), "target_zone": analysis.get('target_zone', 'N/A')
            })
            
            if analysis['ticker'] != 'NONE':
                # Pubblicazione Telegram (Score 8+)
                if analysis['score'] >= 8:
                    await send_to_telegram(analysis)
                
                # Pubblicazione X (Score 7+ ogni 30 min)
                last_x = db.get_last_x_post_time()
                if last_x.tzinfo is None: last_x = last_x.replace(tzinfo=timezone.utc)
                seconds_since_last_tweet = (datetime.now(timezone.utc) - last_x).total_seconds()
                
                if analysis['score'] == 10 or (analysis['score'] >= 7 and seconds_since_last_tweet >= 1800):
                    send_to_x(analysis)
            else:
                print(f"⏭️ Scartata dall'AI perché non pertinente.")
        except Exception as e:
            print(f"⚠️ Errore elaborazione news: {e}")

async def main_loop():
    print("🚀 Kinetix AI - LIVE REAL-TIME MODE...")
    await asyncio.sleep(2) 
    while True:
        try:
            await process_cycle()
        except Exception as e:
            print(f"❌ Errore critico nel ciclo: {e}")
        sleep_time = get_dynamic_sleep_time()
        print(f"💤 Fine ciclo. Pausa di {sleep_time/60} min.")
        await asyncio.sleep(sleep_time) 

if __name__ == "__main__":
    asyncio.run(main_loop())