import os
from supabase import create_client, Client
from datetime import datetime, timedelta

class DatabaseManager:
    def __init__(self):
        url: str = os.environ.get("SUPABASE_URL")
        key: str = os.environ.get("SUPABASE_KEY")
        self.supabase: Client = create_client(url, key)

    def is_news_processed(self, url_hash: str):
        """Checks if the news has already been analyzed."""
        res = self.supabase.table("Processed_News").select("url_hash").eq("url_hash", url_hash).execute()
        return len(res.data) > 0

    def get_last_x_post_time(self):
        """Returns the timestamp of the last post on X."""
        res = self.supabase.table("x_limits").select("last_post_at").eq("key", "default").execute()
        if res.data:
            return datetime.fromisoformat(res.data[0]['last_post_at'].replace('Z', '+00:00'))
        return datetime.now() - timedelta(hours=2)

    def update_x_limit(self):
        """Updates the count and timestamp for X API limits."""
        now = datetime.utcnow().isoformat()
        self.supabase.table("x_limits").upsert({
            "key": "default", 
            "last_post_at": now
        }).execute()

    def save_news(self, data):
        """Saves analyzed news into Supabase."""
        return self.supabase.table("Processed_News").insert(data).execute()

    def get_watchlist_users(self, ticker):
        """Gets all telegram chat_ids following a specific ticker."""
        res = self.supabase.table("user_watchlist").select("chat_id").eq("ticker", ticker).execute()
        return [item['chat_id'] for item in res.data]

    def mark_as_posted(self, url_hash, platform):
        """Marks news as posted on X or Telegram."""
        column = "posted_on_x" if platform == "x" else "posted_on_tg"
        self.supabase.table("Processed_News").update({column: True}).eq("url_hash", url_hash).execute()