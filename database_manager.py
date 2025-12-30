import os
from supabase import create_client, Client
from datetime import datetime, timedelta, timezone

class DatabaseManager:
    def __init__(self):
        url: str = os.environ.get("SUPABASE_URL")
        key: str = os.environ.get("SUPABASE_KEY")
        if not url or not key:
            print("ERROR: SUPABASE_URL or SUPABASE_KEY not found in environment variables!")
        self.supabase: Client = create_client(url, key)

    def is_news_processed(self, url_hash: str):
        """Controlla se la notizia è già stata analizzata."""
        try:
            res = self.supabase.table("Processed_News").select("url_hash").eq("url_hash", url_hash).execute()
            return len(res.data) > 0
        except Exception as e:
            print(f"DB Error (is_news_processed): {e}")
            return False

    def get_last_x_post_time(self):
        """Ritorna il timestamp dell'ultimo post su X."""
        try:
            res = self.supabase.table("x_limits").select("last_post_at").eq("key", "default").execute()
            if res.data and res.data[0]['last_post_at']:
                # Gestione robusta del timestamp ISO
                ts = res.data[0]['last_post_at'].replace('Z', '+00:00')
                return datetime.fromisoformat(ts)
        except Exception as e:
            print(f"DB Error (get_last_x_post_time): {e}")
        
        # Default: ritorna un tempo lontano nel passato se non trova nulla
        return datetime.now(timezone.utc) - timedelta(hours=24)

    def update_x_limit(self):
        """Aggiorna il timestamp per i limiti API di X."""
        now = datetime.now(timezone.utc).isoformat()
        try:
            self.supabase.table("x_limits").upsert({
                "key": "default", 
                "last_post_at": now
            }).execute()
        except Exception as e:
            print(f"DB Error (update_x_limit): {e}")

    def save_news(self, data):
        """Salva la notizia analizzata su Supabase."""
        try:
            return self.supabase.table("Processed_News").insert(data).execute()
        except Exception as e:
            print(f"DB Error (save_news): {e}")

    def get_watchlist_users(self, ticker):
        """Recupera i chat_id che seguono un ticker specifico (TABELLA PLURALE)."""
        try:
            # CORRETTO: user_watchlists con la 's'
            res = self.supabase.table("user_watchlists").select("chat_id").eq("ticker", ticker).execute()
            return [item['chat_id'] for item in res.data]
        except Exception as e:
            print(f"DB Error (get_watchlist_users): {e}")
            return []

    def mark_as_posted(self, url_hash, platform):
        """Segna la notizia come postata."""
        column = "posted_on_x" if platform == "x" else "posted_on_tg"
        try:
            self.supabase.table("Processed_News").update({column: True}).eq("url_hash", url_hash).execute()
        except Exception as e:
            print(f"DB Error (mark_as_posted): {e}")