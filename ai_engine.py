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
        
        CRITICAL RULE - SCORING SYSTEM:
        - The "score" MUST be an integer between 1 and 10 ONLY.
        - 1-3: Low impact/Daily noise.
        - 4-6: Relevant news with moderate volatility.
        - 7-9: High-impact signal/Major market move.
        - 10: Critical breaking news (e.g., Black Swan, FED pivot).
        - NEVER return values like 65, 80, or negative numbers. If the impact is high, the max is 10.
        
        STRICT RULES FOR X (TWITTER) FORMATTING:
        1. FIRST LINE: $[TICKER] | [Short Insight Title]
        2. BODY: One or two short, impactful sentences about the market momentum or trend.
        3. SPACING: Use double line breaks to separate the Body from the Call to Action.
        4. CTA: "Full reports & alerts: https://t.me/AiKinetixBot"
        5. HASHTAGS: Max 4-5 relevant tags at the very end.
        
        STRICT RULES FOR TELEGRAM:
        - Maintain the Premium Institutional structure (Strategic Analysis, Support, Resistance, Risk).
        - Use Bold Markdown for all numbers and financial levels.
        - Estimation: If specific levels aren't in the news, estimate them based on current market context.
        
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
            data = json.loads(response.choices[0].message.content)
            
            # Controllo di sicurezza aggiuntivo (Sanitization)
            if data['score'] > 10:
                data['score'] = 10
            elif data['score'] < 1:
                data['score'] = 1
                
            return data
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