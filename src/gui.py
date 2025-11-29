import sys
import os
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading

# S'assurer que src est dans sys.path, peu importe le cwd
HERE = os.path.dirname(__file__)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from network import NetworkManager  # import local depuis src/

class ChatGUI:
    def __init__(self, master: tk.Tk, local_port: int):
        self.master = master
        self.master.title("P2P Encrypted Chat - Manus")
        self.master.geometry("600x550")
        self.master.protocol("WM_DELETE_WINDOW", self.on_closing)

        style = ttk.Style()
        style.theme_use("clam")

        self.network_manager: NetworkManager = NetworkManager(local_port, self.update_chat_area)

        self.peer_ip_var = tk.StringVar(value="127.0.0.1")
        self.peer_port_var = tk.StringVar(value="50001")
        self.local_port_var = tk.StringVar(value=str(local_port))
        self.is_connected = False

        self._create_widgets()
        self._layout_widgets()

        # Démarrer l'écoute
        self.network_manager.start_listening()

    def _create_widgets(self):
        self.conn_frame = ttk.Frame(self.master, padding="10 10 10 10")
        ttk.Label(self.conn_frame, text="Port Local:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.local_port_entry = ttk.Entry(self.conn_frame, textvariable=self.local_port_var, width=8)
        self.local_port_entry.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ttk.Label(self.conn_frame, text="IP Pair:").grid(row=0, column=2, padx=5, pady=5, sticky="w")
        self.peer_ip_entry = ttk.Entry(self.conn_frame, textvariable=self.peer_ip_var, width=15)
        self.peer_ip_entry.grid(row=0, column=3, padx=5, pady=5, sticky="w")

        ttk.Label(self.conn_frame, text="Port Pair:").grid(row=0, column=4, padx=5, pady=5, sticky="w")
        self.peer_port_entry = ttk.Entry(self.conn_frame, textvariable=self.peer_port_var, width=8)
        self.peer_port_entry.grid(row=0, column=5, padx=5, pady=5, sticky="w")

        self.connect_button = ttk.Button(self.conn_frame, text="Connecter", command=self.connect_peer)
        self.connect_button.grid(row=0, column=6, padx=10, pady=5, sticky="e")

        self.chat_area = scrolledtext.ScrolledText(self.master, wrap=tk.WORD, state='disabled', height=20, font=('Arial', 10))

        self.send_frame = ttk.Frame(self.master, padding="10 10 10 10")
        self.message_entry = ttk.Entry(self.send_frame, width=60, font=('Arial', 11))
        self.message_entry.bind("<Return>", lambda event: self.send_message())
        self.send_button = ttk.Button(self.send_frame, text="Envoyer", command=self.send_message, state=tk.DISABLED)

    def _layout_widgets(self):
        self.conn_frame.pack(fill='x')
        self.chat_area.pack(padx=10, pady=5, fill='both', expand=True)
        self.send_frame.pack(fill='x')
        self.message_entry.pack(side=tk.LEFT, fill='x', expand=True, padx=5)
        self.send_button.pack(side=tk.RIGHT, padx=5)

    def update_chat_area(self, message: str):
        # Toujours exécuter append dans thread principal
        self.master.after(0, self._append_message, message)

    def _append_message(self, message: str):
        self.chat_area.config(state='normal')
        tag = "system"
        if message.startswith("[Moi]"):
            tag = "me"
        elif message.startswith("[Pair]"):
            tag = "peer"
        self.chat_area.insert(tk.END, message + "\n", tag)
        self.chat_area.tag_config("system", foreground="blue")
        self.chat_area.tag_config("me", foreground="green", font=('Arial', 10, 'bold'))
        self.chat_area.tag_config("peer", foreground="purple")
        self.chat_area.config(state='disabled')
        self.chat_area.see(tk.END)

        # Mettre à jour l'état du bouton d'envoi selon connexion réelle
        if self.network_manager.conn is not None and not self.is_connected:
            self.is_connected = True
            self.send_button.config(state=tk.NORMAL)
            self.connect_button.config(text="Déconnecter", command=self.disconnect_peer)
        elif self.network_manager.conn is None and self.is_connected:
            self.is_connected = False
            self.send_button.config(state=tk.DISABLED)
            self.connect_button.config(text="Connecter", command=self.connect_peer)

    def connect_peer(self):
        ip = self.peer_ip_var.get()
        try:
            port = int(self.peer_port_var.get())
        except ValueError:
            messagebox.showerror("Erreur", "Le port doit être un nombre entier.")
            return
        threading.Thread(target=self._connect_thread, args=(ip, port), daemon=True).start()

    def _connect_thread(self, ip, port):
        ok = self.network_manager.connect_to_peer(ip, port)
        if not ok:
            self.update_chat_area("[Network] Échec de la connexion")

    def disconnect_peer(self):
        self.network_manager.close_connection()
        self.connect_button.config(text="Connecter", command=self.connect_peer)
        self.send_button.config(state=tk.DISABLED)
        self.is_connected = False

    def send_message(self):
        message = self.message_entry.get().strip()
        if not message:
            return
        # Afficher localement puis envoyer
        if self.network_manager.send_message(message):
            self._append_message(f"[Moi] {message}")
            self.message_entry.delete(0, tk.END)
        else:
            messagebox.showerror("Erreur d'envoi", "Impossible d'envoyer le message. Non connecté ou erreur réseau.")

    def on_closing(self):
        if messagebox.askokcancel("Quitter", "Voulez-vous vraiment quitter l'application ?"):
            self.network_manager.close_connection()
            self.master.destroy()

if __name__ == '__main__':
    DEFAULT_PORT = 50000
    root = tk.Tk()
    app = ChatGUI(root, DEFAULT_PORT)
    root.mainloop()
