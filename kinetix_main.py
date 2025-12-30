import os
import time
import hashlib
import requests
import tweepy
from datetime import datetime, timedelta
from telegram import Bot
from database_manager import DatabaseManager
from ai_engine import AIEngine
from chart_generator import generate_5day_chart

# --- CONFIGURATION ---
NEWS_API_KEY = os.environ.get("NEWS_API_KEY")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")

# Initialize DB and AI
db = DatabaseManager()
ai = AIEngine()
tg_bot = Bot(token=TELEGRAM_TOKEN)

# Initialize X (Twitter) API
auth = tweepy.OAuthHandler(os.environ.get("X_API_KEY"), os.environ.get("X_API_SECRET"))
auth.set_access_token(os.environ.get("X_ACCESS_TOKEN"), os.environ.get("X_ACCESS_SECRET"))
api_x = tweepy.API(auth)
client_x = tweepy.Client(
    bearer_token=os.environ.get("X_BEARER_TOKEN"),
    consumer_key=os.environ.get("X_API_KEY"),
    consumer_secret=os.environ.get("X_API_SECRET"),
    access_token=os.environ.get("X_ACCESS_TOKEN"),
    access_token_secret=os.environ.get("X_ACCESS_SECRET")
)

def get_dynamic_sleep_time():
    """Optimizes API calls: 15m during market hours, 30m at night."""
    now = datetime.utcnow()
    # Market active hours (approx. 08:00 - 22:00 UTC)
    if 8 <= now.hour <= 22:
        return 900  # 15 minutes
    else:
        return 1800 # 30 minutes

def fetch_from_news_api():
    """Fetches latest financial news from NewsAPI.org."""
    url = f"https://newsapi.org/v2/everything?q=finance+OR+stock+OR+crypto&language=en&sortBy=publishedAt&pageSize=15&apiKey={NEWS_API_KEY}"
    try:
        response = requests.get(url)
        if response.status_code == 200:
            return response.json().get('articles', [])
        print(f"NewsAPI Error: {response.status_code}")
        return []
    except Exception as e:
        print(f"Network error fetching news: {e}")
        return []

def send_to_telegram(analysis):
    """Sends detailed analysis and 5-day chart to subscribers."""
    chat_ids = db.get_watchlist_users(analysis['ticker'])
    if not chat_ids:
        print(f"No subscribers for {analysis['ticker']}. Skipping TG.")
        return

    success = generate_5day_chart(analysis['ticker'])
    if not success:
        print(f"Failed to generate chart for {analysis['ticker']}")
        return

    prefix = "🚨 EMERGENCY ALERT 🚨\n\n" if analysis['score'] == 10 else "📈 KINETIX ANALYSIS\n\n"
    message = f"{prefix}{analysis['tg_analysis']}"
    
    for cid in chat_ids:
        try:
            with open("chart.png", "rb") as photo:
                tg_bot.send_photo(chat_id=cid, photo=photo, caption=message)
        except Exception as e:
            print(f"Error sending to TG chat {cid}: {e}")
    
    db.mark_as_posted(analysis['url_hash'], "tg")

def send_to_x(analysis):
    """Posts curated short analysis and 5-day chart to X."""
    generate_5day_chart(analysis['ticker'])
    try:
        # Step 1: Upload media
        media = api_x.media_upload("chart.png")
        # Step 2: Post Tweet
        client_x.create_tweet(text=analysis['x_tweet'], media_ids=[media.media_id])
        db.update_x_limit()
        db.mark_as_posted(analysis['url_hash'], "x")
        print(f"Successfully posted {analysis['ticker']} on X.")
    except Exception as e:
        print(f"Error posting to X: {e}")

def process_cycle():
    """Main logic for filtering, analyzing and distributing news."""
    print(f"--- Cycle Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
    articles = fetch_from_news_api()
    
    for article in articles:
        # Create unique ID for the news
        url_hash = hashlib.md5(article['url'].encode()).hexdigest()
        
        if db.is_news_processed(url_hash):
            continue
            
        print(f"Processing new article: {article['title'][:50]}...")
        
        # Analyze with OpenAI
        full_text = f"{article['title']}. {article['description']}"
        try:
            analysis = ai.analyze_news(full_text)
            analysis['url_hash'] = url_hash
        except Exception as e:
            print(f"AI Analysis failed: {e}")
            continue

        # Save to Supabase
        db.save_news({
            "url_hash": url_hash,
            "ticker": analysis['ticker'],
            "score": analysis['score'],
            "sentiment": analysis['sentiment'],
            "x_tweet": analysis['x_tweet'],
            "tg_analys": analysis['tg_analysis']
        })
        
        # Handle Telegram Distribution (Score >= 8)
        if analysis['score'] >= 8:
            send_to_telegram(analysis)
            
        # Handle X Distribution (Score >= 7 + 60m rule OR Score 10)
        last_x = db.get_last_x_post_time()
        # Ensure timezone-aware comparison
        time_diff = datetime.now(last_x.tzinfo) - last_x
        
        if analysis['score'] == 10 or (analysis['score'] >= 7 and time_diff.total_seconds() > 3600):
            send_to_x(analysis)

# --- EXECUTION LOOP ---
if __name__ == "__main__":
    print("Kinetix AI Automation Started...")
    while True:
        try:
            process_cycle()
        except Exception as e:
            print(f"Critical error in main loop: {e}")
            
        sleep_time = get_dynamic_sleep_time()
        print(f"Waiting {sleep_time/60} minutes for next cycle...")
        time.sleep(sleep_time)