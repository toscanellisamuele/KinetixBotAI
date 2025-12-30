import yfinance as yf
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib
matplotlib.use('Agg')

def generate_5day_chart(ticker, output_path="chart.png"):
    try:
        # Scarichiamo dati con frequenza oraria per una linea più fluida
        data = yf.download(ticker, period="5d", interval="60m")
        if data.empty:
            return False

        # Pulizia dati
        prices = data['Close'].values.flatten()
        dates = data.index

        # --- LO ZOOM PERFETTO ---
        p_min = prices.min()
        p_max = prices.max()
        p_range = p_max - p_min
        
        # Margine strettissimo (2%) per dare risalto al movimento
        margin = p_range * 0.02
        
        # Se il range è zero (prezzo piatto), creiamo un piccolo spazio artificiale
        if p_range == 0:
            margin = p_min * 0.01

        # Creazione grafico con DPI alto per nitidezza su mobile
        fig, ax = plt.subplots(figsize=(10, 5), dpi=120)
        fig.patch.set_facecolor('white')
        ax.set_facecolor('white')

        # --- DISEGNO DELLA LINEA (Verde Trading) ---
        ax.plot(dates, prices, color='#00C805', linewidth=2.5, antialiased=True)
        
        # Area sfumata sotto la linea
        ax.fill_between(dates, prices, p_min - margin, color='#00C805', alpha=0.08)

        # --- CONFIGURAZIONE ASSI (LO ZOOM) ---
        ax.set_ylim(p_min - margin, p_max + margin)
        
        # Rimuoviamo le cornici (spines) per un look moderno
        for spine in ['top', 'right']:
            ax.spines[spine].set_visible(False)
        ax.spines['left'].set_color('#eeeeee')
        ax.spines['bottom'].set_color('#eeeeee')

        # Formattazione Griglia
        ax.grid(True, linestyle='--', alpha=0.3, color='#cccccc')

        # Formattazione Date sull'asse X (solo i giorni)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%d %b'))
        plt.xticks(fontsize=9, color='#666666')
        plt.yticks(fontsize=9, color='#666666')

        # Titolo pulito
        plt.title(f"{ticker} - Last 5 Days Performance", fontsize=12, fontweight='bold', pad=20, color='#333333')

        # Salvataggio
        plt.savefig(output_path, bbox_inches='tight', facecolor='white')
        plt.close()
        return True
    except Exception as e:
        print(f"Errore grafico: {e}")
        return False