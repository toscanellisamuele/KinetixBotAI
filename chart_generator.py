import matplotlib
# Cruciale: Forza matplotlib a non usare un'interfaccia grafica
matplotlib.use('Agg') 
import yfinance as yf
import matplotlib.pyplot as plt
import os

def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        data = yf.download(ticker, period="5d", interval="30m")
        if data.empty: return False

        plt.style.use('dark_background')
        plt.figure(figsize=(10, 5))
        
        # FIX: Estrazione sicura dei prezzi
        close_prices = data['Close'].values.flatten()
        start_price = close_prices[0]
        end_price = close_prices[-1]
        
        color = '#00ff00' if end_price >= start_price else '#ff3333'
        plt.plot(data.index, close_prices, color=color, linewidth=2)
        plt.fill_between(data.index, close_prices, alpha=0.1, color=color)
        
        plt.axis('off')
        plt.savefig(output_path, bbox_inches='tight', pad_inches=0.1)
        plt.close()
        return True
    except Exception as e:
        print(f"Error generating chart: {e}")
        return False