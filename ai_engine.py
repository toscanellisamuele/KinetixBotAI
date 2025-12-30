import os
import json
from openai import OpenAI

class AIEngine:
    def __init__(self):
        # Utilizza la variabile d'ambiente impostata su Koyeb
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    def analyze_news(self, news_text):
        prompt = """
        You are Kinetix AI, a senior institutional desk trader. Analyze the news and return a JSON object.
        
        STRICT PREMIUM RULES:
        1. Score: 1-10 based on market volatility impact.
        2. Ticker: Extract main stock or crypto (e.g., NVDA, BTC-USD).
        3. Target_Zone: Extract numerical targets, percentages or key levels (e.g. "$125.50", "+4.2%").
        4. X_Tweet: Max 240 chars. Direct, impactful, include $Ticker.
        
        5. TG_Analysis: Use an INSTITUTIONAL PREMIUM style. No long sentences. 
           Structure it exactly like this:
           🔥 **[TICKER] | [SENTIMENT]**
           
           📊 **IMPACT:** [SCORE]/10
           🎯 **TARGET:** [TARGET_ZONE]
           🕒 **TIMEFRAME:** [SHORT/MEDIUM TERM]

           ⚡️ **KEY DATA:**
           • [Core numerical fact from news]
           • [Direct market implication]
           • [Key Support or Resistance level]

           Use Bold Markdown for all numbers and key financial terms. Professional trading floor jargon only.
        
        Return ONLY JSON:
        {
            "score": int, 
            "ticker": "string", 
            "target_zone": "string",
            "x_tweet": "string", 
            "tg_analysis": "string", 
            "sentiment": "BULLISH/BEARISH/NEUTRAL"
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
                "tg_analysis": "⚠️ Analysis Feed Interrupted.", 
                "sentiment": "NEUTRAL"
            }