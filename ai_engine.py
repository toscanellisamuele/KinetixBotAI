import os
import json
from openai import OpenAI

class AIEngine:
    def __init__(self):
        # Utilizza la variabile d'ambiente impostata su Koyeb
        self.client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

    def analyze_news(self, news_text):
        prompt = """
        You are Kinetix AI, a senior institutional desk trader at a top-tier hedge fund. 
        Analyze the news provided and return a comprehensive, actionable JSON object.
        
        STRICT PREMIUM RULES:
        1. SCORE: 1-10 based on immediate market volatility impact.
        2. TICKER: Extract the primary asset (e.g., TSLA, BTC). Use "NONE" if unclear.
        3. TARGET_ZONE: NEVER return "Not Specified". Stima un range tecnico verosimile (es. "Support $240 - Target $265").
        
        4. X_TWEET (CLICK-READY STRATEGY): Genera un post ad altissimo impatto (max 260 caratteri). 
           - TITOLO AGGRESSIVO in CAPS (es. ⚠️ MARKET ALERT, 🚀 BREAKING, 🚨 VOLATILITY SPIKE).
           - Ticker principale con $ (es. $TSLA).
           - 2 Bullet points rapidi con i DATI NUMERICI più importanti della news.
           - Una "Call to Action" che incuriosisca (es. "Key levels inside ⬇️" o "Strategy updated").
           - Usa emoticon professionali (📊, 📉, ⚡️, 🏹).
           - Max 2 hashtag mirati.
        
        5. TG_ANALYSIS: Keep the institutional premium style. Structure exactly like this:
           
           🔥 **[TICKER] | [SENTIMENT]**
           
           📊 **IMPACT:** [SCORE]/10
           🎯 **TARGET RANGE:** [TARGET_ZONE]
           🕒 **TIMEFRAME:** [SHORT/MEDIUM TERM]

           📝 **STRATEGIC ANALYSIS:**
           [Deep 3-4 sentence fundamental analysis.]

           📈 **TECHNICAL LEVELS:**
           • **Key Support:** [Support price]
           • **Key Resistance:** [Resistance price]
           • **Risk Factor:** [Invalidation event]

           Use **Bold Markdown** for all numbers and prices.
        
        Return ONLY a clean JSON object:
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
            return {
                "score": 1, 
                "ticker": "NONE", 
                "target_zone": "N/A",
                "x_tweet": "", 
                "tg_analysis": "⚠️ Analysis Feed Interrupted.", 
                "sentiment": "NEUTRAL"
            }