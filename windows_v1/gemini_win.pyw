import sys
import os
import subprocess
import json
import time
import threading
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw
import pystray
from datetime import date

# ── Puertos estándar de desarrollo web a vigilar
DEV_PORTS = {
    80: "Apache/Nginx (HTTP)",
    443: "HTTPS/SSL Server",
    3000: "React/Node/Express",
    3306: "MySQL Database",
    3333: "AdonisJS",
    4000: "Strapi/Phoenix",
    4200: "Angular",
    5000: "Flask/Dotnet",
    5173: "Vite (Frontend)",
    5432: "PostgreSQL",
    6379: "Redis",
    8000: "Django/Laravel/PHP",
    8080: "Vue/SpringBoot/Misc",
    9000: "PHP-FPM Server",
    27017: "MongoDB"
}

LIMIT_5H = 44000
LIMIT_DAY = 176000
LIMIT_MONTH = 6000000

def check_rtk_available():
    try:
        # Intenta ejecutar rtk --version para ver si existe
        subprocess.check_output("rtk --version", shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except:
        return False

class GeminiTrayApp:
    def __init__(self, root):
        self.root = root
        self.root.withdraw()
        self.popup = None
        self.rtk_available = check_rtk_available()
        
        self.data = {k: 0 for k in ['today_used', 'today_in', 'today_out', 'today_saved', 
                                   'total_used', 'total_in', 'total_out', 'total_saved', 
                                   'total_cmds']}
        self.data['savings_pct'] = 0.0
        self.active_ports = []
        
        # Iniciar hilo de datos
        threading.Thread(target=self._data_loop, daemon=True).start()
        
        # Crear icono con menu
        # En Windows pystray usa el item con default=True para el click izquierdo
        self.icon = pystray.Icon("GeminiDash", self._create_image(), "Gemini Dash")
        self.icon.menu = pystray.Menu(
            pystray.MenuItem("Abrir Dashboard", self._show_popup_safe, default=True),
            pystray.MenuItem("Salir", self._exit_app)
        )
        
        # Iniciar icono en hilo separado
        threading.Thread(target=self.icon.run, daemon=True).start()

    def _create_image(self):
        # Crear icono de estrella Gemini
        image = Image.new('RGBA', (64, 64), (255, 255, 255, 0))
        draw = ImageDraw.Draw(image)
        coords = [(32, 4), (40, 24), (60, 32), (40, 40), (32, 60), (24, 40), (4, 32), (24, 24)]
        draw.polygon(coords, fill='#4285F4')
        return image

    def _data_loop(self):
        while True:
            # 1. RTK Tokens (Solo si está disponible)
            if self.rtk_available:
                try:
                    res = subprocess.check_output("rtk gain -f json -d", 
                                               shell=True,
                                               creationflags=subprocess.CREATE_NO_WINDOW).decode()
                    raw_data = json.loads(res)
                    summary = raw_data.get('summary', {})
                    daily = raw_data.get('daily', [])
                    today_str = date.today().strftime("%Y-%m-%d")
                    today_entry = next((d for d in daily if d['date'] == today_str), None) or {}
                    
                    self.data = {
                        'today_used': today_entry.get('input_tokens', 0) + today_entry.get('output_tokens', 0),
                        'today_in': today_entry.get('input_tokens', 0),
                        'today_out': today_entry.get('output_tokens', 0),
                        'today_saved': today_entry.get('saved_tokens', 0),
                        'total_used': summary.get('total_input', 0) + summary.get('total_output', 0),
                        'total_in': summary.get('total_input', 0),
                        'total_out': summary.get('total_output', 0),
                        'total_saved': summary.get('total_saved', 0),
                        'savings_pct': summary.get('avg_savings_pct', 0),
                        'total_cmds': summary.get('total_commands', 0)
                    }
                    # Actualizar titulo del icono
                    f_today = self._fmt_tokens(self.data['today_used'])
                    self.icon.title = f"Gemini: {f_today} hoy"
                except:
                    pass

            # 2. Puertos (Siempre)
            try:
                import psutil
                temp_ports = []
                seen = set()
                for conn in psutil.net_connections(kind='inet'):
                    if conn.status == 'LISTEN' and conn.laddr.port in DEV_PORTS:
                        port = conn.laddr.port
                        if port not in seen:
                            try:
                                proc = psutil.Process(conn.pid)
                                temp_ports.append({
                                    'port': port,
                                    'proc': proc.name(),
                                    'pid': conn.pid,
                                    'desc': DEV_PORTS[port]
                                })
                                seen.add(port)
                            except: pass
                self.active_ports = sorted(temp_ports, key=lambda x: x['port'])
            except: pass

            time.sleep(10)

    def _fmt_tokens(self, n):
        if n >= 1000000: return f"{n/1000000:.1f}M"
        if n >= 1000: return f"{n/1000:.1f}k"
        return str(n)

    def _show_popup_safe(self, icon=None, item=None):
        self.root.after(0, self._show_popup)

    def _on_focus_out(self, event):
        # Pequeño retardo para verificar si el foco realmente se fue de la ventana
        # Esto previene que se cierre al hacer clic en pestañas dentro de la ventana
        self.root.after(200, self._check_close)

    def _check_close(self):
        if self.popup:
            # Obtener el widget que tiene el foco
            focused = self.popup.focus_get()
            # Si no hay nada con foco o el foco no es hijo del popup, cerrar
            if focused is None:
                self.popup.destroy()
                self.popup = None

    def _show_popup(self):
        if self.popup and self.popup.winfo_exists():
            self.popup.lift()
            self.popup.focus_force()
            return

        self.popup = tk.Toplevel(self.root)
        self.popup.title("Gemini Dash")
        self.popup.geometry("340x480")
        self.popup.configure(bg="white")
        self.popup.overrideredirect(True)
        self.popup.attributes("-topmost", True)
        
        x, y = self.root.winfo_pointerxy()
        # Ajustar posicion para que no se salga de la pantalla
        self.popup.geometry(f"+{x-170}+{y-500}")
        
        # Forzar foco al abrir
        self.popup.focus_force()
        
        # Cerrar al perder foco (con lógica mejorada para evitar cierres accidentales)
        self.popup.bind("<FocusOut>", self._on_focus_out)
        self.popup.bind("<Escape>", lambda e: self.popup.destroy())

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TNotebook", background="white", borderwidth=0)
        style.configure("TNotebook.Tab", background="#F8F9FA", padding=[15, 5], font=('Segoe UI', 9, 'bold'))
        style.map("TNotebook.Tab", background=[("selected", "white")], foreground=[("selected", "#4285F4")])

        nb = ttk.Notebook(self.popup)
        nb.pack(expand=True, fill='both', padx=10, pady=10)

        # Tab Gemini (SOLO SI RTK EXISTE)
        if self.rtk_available:
            tab_gemini = tk.Frame(nb, bg="white")
            nb.add(tab_gemini, text="GEMINI")
            self._build_gemini_ui(tab_gemini)

        # Tab Puertos
        tab_ports = tk.Frame(nb, bg="white")
        nb.add(tab_ports, text="PUERTOS")
        self._build_ports_ui(tab_ports)

        btn_close = tk.Button(self.popup, text="✕ Cerrar", command=self.popup.destroy, 
                             bg="white", fg="#AAAAAA", bd=0, font=('Segoe UI', 8))
        btn_close.pack(pady=5)

    def _build_gemini_ui(self, parent):
        d = self.data
        tk.Label(parent, text="Gemini CLI", font=('Segoe UI', 12, 'bold'), bg="white", fg="#1A1A2E").pack(anchor='w', padx=10, pady=(10,0))
        tk.Label(parent, text=f"Plan Pro · {date.today().strftime('%d/%m/%Y')}", font=('Segoe UI', 8), bg="white", fg="#888888").pack(anchor='w', padx=10)
        
        self._separator(parent)
        self._stat_row(parent, "Tokens hoy:", self._fmt_tokens(d['today_used']))
        self._stat_row(parent, "  ↳ Input:", self._fmt_tokens(d['today_in']), sub=True)
        self._stat_row(parent, "  ↳ Output:", self._fmt_tokens(d['today_out']), sub=True)
        
        win_pct = min(100, int(d['today_used'] * 100 / LIMIT_5H))
        self._progress_bar(parent, "Ventana 5h (Pro)", win_pct, f"{self._fmt_tokens(LIMIT_5H)}")
        
        self._separator(parent)
        tk.Label(parent, text="ACUMULADO TOTAL", font=('Segoe UI', 7, 'bold'), bg="white", fg="#AAAAAA").pack(anchor='w', padx=10, pady=(5,5))
        self._stat_row(parent, "Tokens totales:", self._fmt_tokens(d['total_used']))
        self._stat_row(parent, "Ahorro RTK:", f"{self._fmt_tokens(d['total_saved'])} ({d['savings_pct']:.1f}%)")
        
        month_pct = min(100, int(d['total_used'] * 100 / LIMIT_MONTH))
        self._progress_bar(parent, "Cuota mensual", month_pct, f"{self._fmt_tokens(LIMIT_MONTH)}")

    def _build_ports_ui(self, parent):
        tk.Label(parent, text="Servidores Locales", font=('Segoe UI', 12, 'bold'), bg="white", fg="#1A1A2E").pack(anchor='w', padx=10, pady=(10,0))
        
        canvas = tk.Canvas(parent, bg="white", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg="white")
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True, padx=5, pady=10)
        scrollbar.pack(side="right", fill="y")

        if not self.active_ports:
            tk.Label(scrollable_frame, text="No hay puertos de desarrollo activos", bg="white", fg="#888888", font=('Segoe UI', 9)).pack(pady=40, padx=20)
        else:
            for p in self.active_ports:
                f = tk.Frame(scrollable_frame, bg="#F8F9FA", pady=8, padx=8)
                f.pack(fill='x', pady=4, padx=5)
                tk.Label(f, text="●", fg="#4CAF50", bg="#F8F9FA").pack(side='left')
                tk.Label(f, text=str(p['port']), font=('Segoe UI', 11, 'bold'), fg="#4285F4", bg="#F8F9FA").pack(side='left', padx=5)
                info = tk.Frame(f, bg="#F8F9FA")
                info.pack(side='left', fill='x', expand=True, padx=5)
                tk.Label(info, text=f"{p['proc']} (PID: {p['pid']})", font=('Segoe UI', 9, 'bold'), bg="#F8F9FA").pack(anchor='w')
                tk.Label(info, text=p['desc'], font=('Segoe UI', 8), fg="#888888", bg="#F8F9FA").pack(anchor='w')

    def _separator(self, parent):
        tk.Frame(parent, height=1, bg="#F0F0F0").pack(fill='x', padx=10, pady=10)

    def _stat_row(self, parent, label, value, sub=False):
        row = tk.Frame(parent, bg="white")
        row.pack(fill='x', padx=10, pady=1)
        tk.Label(row, text=label, font=('Segoe UI', 8 if sub else 9), bg="white", fg="#888888" if sub else "#444444").pack(side='left')
        tk.Label(row, text=value, font=('Segoe UI', 9, 'bold'), bg="white", fg="#1A1A2E").pack(side='right')

    def _progress_bar(self, parent, label, pct, limit_str):
        row = tk.Frame(parent, bg="white")
        row.pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(row, text=label, font=('Segoe UI', 8), bg="white", fg="#666666").pack(side='left')
        tk.Label(row, text=f"{pct}% de {limit_str}", font=('Segoe UI', 8, 'bold'), bg="white", fg="#333333").pack(side='right')
        bar_bg = tk.Frame(parent, bg="#F0F0F0", height=6)
        bar_bg.pack(fill='x', padx=10, pady=(2, 8))
        color = "#4CAF50"
        if pct >= 85: color = "#FF4444"
        elif pct >= 60: color = "#FF9900"
        elif pct >= 35: color = "#FFD700"
        tk.Frame(bar_bg, bg=color, width=int(3.2 * pct), height=6).pack(side='left')

    def _exit_app(self, icon, item):
        self.icon.stop()
        self.root.quit()

if __name__ == "__main__":
    root = tk.Tk()
    app = GeminiTrayApp(root)
    root.mainloop()
