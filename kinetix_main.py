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
    print(f"❌ Errore inizializzazione API X: {e}")

def fetch_from_news_api():
    """Recupera notizie con query ampia nelle ultime 24 ore."""
    query = "stock market OR wall street OR crypto analysis OR btc OR earnings"
    from_time = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%S')
    
    url = (
        f"https://newsapi.org/v2/everything?q={query}&"
        f"from={from_time}&"
        f"language=en&sortBy=relevancy&pageSize=25&apiKey={NEWS_API_KEY}"
    )
    try:
        response = requests.get(url)
        if response.status_code == 200:
            articles = response.json().get('articles', [])
            print(f"📡 API News: Ricevuti {len(articles)} articoli.")
            return articles
        return []
    except Exception as e:
        print(f"❌ Errore API News: {e}")
        return []

async def send_to_telegram(analysis):
    """Invia a Telegram."""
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
    """Posta su X con log di debug obbligatori."""
    print(f"🐦 Tentativo di pubblicazione su X per ${analysis['ticker']}...")
    chart_filename = f"chart_x_{analysis['ticker']}.png"
    chart_exists = generate_5day_chart(analysis['ticker'], chart_filename)
    
    try:
        media_id = None
        if chart_exists:
            try:
                print(f"📸 Caricamento immagine per X...")
                media = api_x.media_upload(chart_filename)
                media_id = media.media_id
                print(f"✅ Media ID ottenuto: {media_id}")
            except Exception as e:
                print(f"⚠️ Errore caricamento media X: {e}")

        # Invio Tweet
        print(f"📝 Invio tweet finale...")
        if media_id:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'), media_ids=[media_id])
        else:
            client_x.create_tweet(text=analysis.get('x_tweet', 'Market Update'))
            
        print(f"🚀 Tweet pubblicato con successo per ${analysis['ticker']}!")
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        if os.path.exists(chart_filename): os.remove(chart_filename)
        
    except Exception as e:
        print(f"❌ FALLIMENTO TOTALE X: {e}")

async def process_cycle():
    """Ciclo di elaborazione con salvataggio garantito."""
    print(f"--- Ciclo avviato: {datetime.now().strftime('%H:%M:%S')} ---")
    articles = fetch_from_news_api()
    
    for article in articles:
        title_for_hash = article['title'].strip().lower()
        url_hash = hashlib.md5(title_for_hash.encode()).hexdigest()
        
        if db.is_news_processed(url_hash):
            continue
            
        print(f"🧠 Analisi AI: {article['title'][:50]}...")
        
        try:
            full_text = f"{article['title']}. {article['description']}"
            analysis = ai.analyze_news(full_text)
            analysis['url_hash'] = url_hash
            
            # Salvataggio Supabase (per controllo manuale)
            db.save_news({
                "url_hash": url_hash, "ticker": analysis['ticker'], "score": analysis['score'],
                "sentiment": analysis['sentiment'], "x_tweet": analysis.get('x_tweet', ''),
                "tg_analysis": analysis.get('tg_analysis', ''), "target_zone": analysis.get('target_zone', 'N/A')
            })

            # PUBBLICAZIONE
            # --- LOGICA DI PUBBLICAZIONE OTTIMIZZATA ---
            if analysis['ticker'] != 'NONE':
                
                # 1. TELEGRAM (Soglia alta: 8+)
                if analysis['score'] >= 8:
                    await send_to_telegram(analysis)
                
                # 2. X (Twitter) - La tua nuova logica: Score 7+ ogni 30/60 min
                last_x = db.get_last_x_post_time()
                if last_x.tzinfo is None: last_x = last_x.replace(tzinfo=timezone.utc)
                
                seconds_since_last_tweet = (datetime.now(timezone.utc) - last_x).total_seconds()
                
                # Pubblica se: è un'emergenza (10) OPPURE (score >= 7 E sono passati almeno 30 min)
                if analysis['score'] == 10:
                    print(f"🚨 EMERGENCY: Pubblicazione immediata su X per ${analysis['ticker']}")
                    send_to_x(analysis)
                elif analysis['score'] >= 7 and seconds_since_last_tweet >= 1800:
                    print(f"🐦 News di qualità ({analysis['score']}/10). Invio a X dopo {int(seconds_since_last_tweet/60)} min dall'ultimo post.")
                    send_to_x(analysis)
                else:
                    if analysis['score'] >= 7:
                        print(f"⏳ News valida ({analysis['score']}), ma X è in cooldown. Mancano {int((1800 - seconds_since_last_tweet)/60)} min.")

async def main_loop():
    print("🚀 Kinetix AI - X & TG INTEGRATED MODE...")
    await asyncio.sleep(2) 
    while True:
        await process_cycle()
        print(f"💤 Fine ciclo. Pausa di 15 min.")
        await asyncio.sleep(900) 

if __name__ == "__main__":
    asyncio.run(main_loop())