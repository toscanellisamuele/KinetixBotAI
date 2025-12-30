import os
import json
from openai import OpenAI

class AIEngine:
    def __init__(self):
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    def analyze_news(self, news_text):
        prompt = """
        You are Kinetix AI, a senior financial analyst. Analyze the following news and return a JSON object.
        Rules:
        1. Score: 1-10 based on market impact (7+ for X, 8+ for Telegram, 10 for critical/emergency).
        2. Ticker: Extract the main stock or crypto ticker (e.g., AAPL, BTC).
        3. X_Tweet: Professional, impactful, English. Use emojis. Include the ticker with $. 
           Mention: "Full analysis & charts on our Bot: https://t.me/KinetixAI_Bot"
        4. TG_Analysis: Detailed analysis in English. Explain the "Why" and the expected impact.
        
        Return ONLY JSON:
        {"score": int, "ticker": "string", "x_tweet": "string", "tg_analysis": "string", "sentiment": "bullish/bearish/neutral"}
        """
        
        response = self.client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": news_text}
            ],
            response_format={ "type": "json_object" }
        )
        return json.loads(response.choices[0].message.content)