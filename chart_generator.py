def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        data = yf.download(ticker, period="5d", interval="30m")
        if data.empty: return False

        prices = data['Close'].values.flatten()
        
        # --- CALCOLO RANGE DINAMICO (ZOOM) ---
        p_min = prices.min()
        p_max = prices.max()
        margin = (p_max - p_min) * 0.05 # 5% di margine sopra e sotto
        
        plt.figure(figsize=(10, 6))
        plt.style.use('default') # Sfondo bianco
        
        line_color = '#2ecc71' # Verde chiaro
        plt.plot(data.index, prices, color=line_color, linewidth=2.5)
        plt.fill_between(data.index, prices, color=line_color, alpha=0.1)
        
        # --- APPLICAZIONE ZOOM ---
        plt.ylim(p_min - margin, p_max + margin) # Non parte da zero!
        
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.title(f"{ticker} - 5 Day Trend", fontsize=12, fontweight='bold')
        
        # Pulizia date sull'asse X per non sovrapporle
        plt.gcf().autofmt_xdate() 
        
        plt.savefig(output_path, bbox_inches='tight', facecolor='white')
        plt.close()
        return True
    except Exception as e:
        print(f"Errore grafico: {e}")
        return False