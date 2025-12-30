import matplotlib
# Cruciale: Forza matplotlib a non usare un'interfaccia grafica
matplotlib.use('Agg') 
import yfinance as yf
import matplotlib.pyplot as plt
import os

def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        # Scarica i dati (30m per avere dettaglio nel grafico a 5 giorni)
        data = yf.download(ticker, period="5d", interval="30m")
        
        if data.empty:
            print(f"DEBUG: Nessun dato trovato per {ticker}")
            return False

        # Configurazione estetica Dark Mode
        plt.style.use('dark_background')
        plt.figure(figsize=(10, 5))
        
        # Determina il colore in base al trend
        # Usiamo .item() per essere sicuri di estrarre il valore numerico pulito
        start_price = float(data['Close'].iloc[0].iloc[0] if isinstance(data['Close'].iloc[0], pd.Series) else data['Close'].iloc[0])
        end_price = float(data['Close'].iloc[-1].iloc[0] if isinstance(data['Close'].iloc[-1], pd.Series) else data['Close'].iloc[-1])
        color = '#00ff00' if end_price >= start_price else '#ff3333'

        plt.plot(data.index, data['Close'], color=color, linewidth=2)
        plt.fill_between(data.index, data['Close'], alpha=0.1, color=color)
        
        plt.title(f"{ticker} - 5 Day Performance", fontsize=14, color='white', pad=15)
        plt.grid(axis='y', alpha=0.1)
        
        # Pulizia estetica
        plt.gca().spines['top'].set_visible(False)
        plt.gca().spines['right'].set_visible(False)
        plt.gca().spines['left'].set_visible(False)
        # plt.axis('off') # Se preferisci vedere le date sotto, commenta questa riga o lasciala per un look "clean"

        plt.savefig(output_path, bbox_inches='tight', pad_inches=0.2, facecolor='#000000')
        plt.close()
        return True
    except Exception as e:
        print(f"Error generating chart for {ticker}: {e}")
        return False