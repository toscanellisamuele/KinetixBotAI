import yfinance as yf
import matplotlib.pyplot as plt
import os

def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        # Scarica i dati degli ultimi 5 giorni con intervallo 30min o 1h
        data = yf.download(ticker, period="5d", interval="30m")
        
        if data.empty:
            return False

        # Configurazione estetica Dark Mode (Kinetix Style)
        plt.style.use('dark_background')
        plt.figure(figsize=(10, 5))
        
        # Determina il colore in base al trend (Verde se sale, Rosso se scende)
        start_price = data['Close'].iloc[0]
        end_price = data['Close'].iloc[-1]
        color = '#00ff00' if end_price >= start_price else '#ff3333'

        plt.plot(data.index, data['Close'], color=color, linewidth=2)
        plt.fill_between(data.index, data['Close'], alpha=0.1, color=color)
        
        plt.title(f"{ticker} - Last 5 Days Performance", fontsize=14, color='white')
        plt.grid(axis='y', alpha=0.2)
        plt.axis('off') # Rende il grafico più pulito ed elegante per i social

        plt.savefig(output_path, bbox_inches='tight', pad_inches=0.1)
        plt.close()
        return True
    except Exception as e:
        print(f"Error generating chart for {ticker}: {e}")
        return False