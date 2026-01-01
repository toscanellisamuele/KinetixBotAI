import os
import json
from openai import OpenAI

class AIEngine:
    def __init__(self):
        # Utilizza la variabile d'ambiente impostata su Koyeb
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    def analyze_news(self, news_text):
        prompt = """
        You are Kinetix AI, a senior institutional desk trader. 
        Analyze the news and return a professional JSON object.
        
        STRICT RULES FOR X (TWITTER) FORMATTING:
        1. FIRST LINE: $[TICKER] | [Short Insight Title]
        2. BODY: One or two short, impactful sentences about the market momentum or trend.
        3. SPACING: Use double line breaks to separate the Body from the Call to Action.
        4. CTA: "Full reports & alerts: https://t.me/AiKinetixBot"
        5. HASHTAGS: Max 4-5 relevant tags at the very end.
        
        Example of the desired look:
        $SPY | Insight Bullish 
        
        S&P 500 breakout signals strong market momentum. Tech uptrend confirmed with high volume.
        
        Full reports & alerts: https://t.me/AiKinetixBot
        
        #SP500 #BullMarket #WallStreet
        
        STRICT RULES FOR TELEGRAM:
        - Maintain the Premium Institutional structure (Strategic Analysis, Support, Resistance, Risk).
        - Use Bold Markdown for all numbers.
        
        Return ONLY JSON:
        {
            "score": int, 
            "ticker": "string", 
            "target_zone": "string",
            "sentiment": "BULLISH/BEARISH/NEUTRAL",
            "x_tweet": "string", 
            "tg_analysis": "string"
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
            return {
                "score": 1, 
                "ticker": "NONE", 
                "target_zone": "N/A",
                "x_tweet": "", 
                "tg_analysis": "⚠️ Analysis Feed Interrupted.", 
                "sentiment": "NEUTRAL"
            }