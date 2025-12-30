import yfinance as yf
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')

def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        # Usiamo un intervallo più stretto per vedere meglio i movimenti
        data = yf.download(ticker, period="5d", interval="60m")
        if data.empty:
            return False

        prices = data['Close'].values.flatten()
        dates = data.index

        # --- LO ZOOM CHE VOLEVI ---
        p_min = prices.min()
        p_max = prices.max()
        # Calcoliamo un margine del 2% invece del 5% per essere ancora più "vicini"
        margin = (p_max - p_min) * 0.02 
        
        plt.figure(figsize=(12, 6), dpi=100)
        plt.style.use('default')
        
        # Linea e area sottostante
        plt.plot(dates, prices, color='#00ff41', linewidth=2, label="Price") # Verde Matrix/Trading
        plt.fill_between(dates, prices, color='#00ff41', alpha=0.05)
        
        # --- APPLICAZIONE LIMITI ASSE Y (NO ZERO) ---
        plt.ylim(p_min - margin, p_max + margin)
        
        # Estetica
        plt.grid(True, which='both', linestyle='--', alpha=0.2, color='gray')
        plt.title(f"{ticker} - Real-Time 5-Day Trend", color='black', fontsize=14, fontweight='bold')
        plt.gca().set_facecolor('white')
        
        # Formattazione date
        plt.gcf().autofmt_xdate()
        
        plt.savefig(output_path, bbox_inches='tight', facecolor='white')
        plt.close()
        return True
    except Exception as e:
        print(f"Errore grafico: {e}")
        return False