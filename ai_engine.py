import os
import json
from openai import OpenAI

class AIEngine:
    def __init__(self):
        # Utilizza la variabile d'ambiente impostata su Koyeb
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    def analyze_news(self, news_text):
        prompt = """
        You are Kinetix AI, a senior financial analyst. Analyze the following news and return a JSON object.
        
        STRICT RULES:
        1. Score: 1-10 based on market impact (7+ for X, 8+ for Telegram, 10 for emergency).
        2. Ticker: Extract the main stock or crypto ticker (e.g., AAPL, BTC-USD).
        3. X_Tweet: Max 240 chars. Impactful, English, include $Ticker. 
           Include: "Full analysis & charts on our Bot: https://t.me/KinetixAI_Bot"
        4. TG_Analysis: PROFESSIONAL & DETAILED analysis in English. 
           Structure: 
           - 🔹 Analysis: (Why this matters)
           - 📉 Impact: (Price target or direction)
           - 💡 Insight: (Professional take)
           Use Bold Markdown for key terms.
        
        Return ONLY JSON:
        {"score": int, "ticker": "string", "x_tweet": "string", "tg_analysis": "string", "sentiment": "bullish/bearish/neutral"}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": news_text}
                ],
                response_format={ "type": "json_object" }
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            print(f"Error in AI Engine: {e}")
            # Ritorna un oggetto di fallback per evitare crash nel main
            return {
                "score": 1, 
                "ticker": "N/A", 
                "x_tweet": "", 
                "tg_analysis": "", 
                "sentiment": "neutral"
            }