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
        3. Target_Zone: Extract or estimate a numerical price level/target (e.g. "$155.00", "+5%", "Support at $2400").
        4. X_Tweet: Max 240 chars. Include $Ticker and: "Analysis & charts on Bot: https://t.me/AiKinetixBot"
        5. TG_Analysis: PROFESSIONAL, NUMERICAL & CONCISE (Max 300 chars).
           Structure: 
           - 🔹 Analysis: (One sentence on why it matters)
           - 🎯 Target: (The numerical target found)
           - 💡 Insight: (One professional take)
           Use Bold Markdown for key terms and numbers.
        
        Return ONLY JSON:
        {
            "score": int, 
            "ticker": "string", 
            "target_zone": "string",
            "x_tweet": "string", 
            "tg_analysis": "string", 
            "sentiment": "bullish/bearish/neutral"
        }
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
            # Fallback per evitare crash
            return {
                "score": 1, 
                "ticker": "N/A", 
                "target_zone": "N/A",
                "x_tweet": "", 
                "tg_analysis": "Analysis unavailable.", 
                "sentiment": "neutral"
            }