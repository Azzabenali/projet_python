
import tkinter as tk
from src.gui import ChatGUI 

DEFAULT_PORT = 50000

if __name__ == '__main__':
    print(f"Démarrage de l'application P2P Encrypted Chat sur le port local {DEFAULT_PORT}...")
    
    # Initialisation de l'interface graphique
    root = tk.Tk()
    app = ChatGUI(root, DEFAULT_PORT)
    
    # Lancement de la boucle principale de Tkinter
    root.mainloop()
    
    print("Application fermée.")
