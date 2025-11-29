import socket
import threading
from crypto import CryptoManager

def recv_all(sock, n):
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data


class NetworkManager:
    def __init__(self, local_port, callback):
        # NE PAS tenter de se connecter ici — connect_to_peer gère la connexion
        self.local_port = local_port
        self.callback = callback
        self.sock = None      # socket d'écoute (serveur)
        self.conn = None      # socket connecté (peer)
        self.crypto = CryptoManager()
        self.running = False
        # removed erroneous self.sock.connect call

    # --- MODE SERVEUR ---
    def start_listening(self):
        threading.Thread(target=self._listen_thread, daemon=True).start()

    def _listen_thread(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", self.local_port))
            s.listen(1)
            self.sock = s
            self.callback(f"[Network] En écoute sur {self.local_port}...")
        except Exception as e:
            self.callback(f"[Network] Erreur écoute: {e}")
            return

        try:
            conn, addr = s.accept()
            self.conn = conn
            self.callback(f"[Network] Connexion acceptée depuis {addr}")
            self._perform_handshake(conn)
            self._start_receiver(conn)
        except Exception as e:
            self.callback(f"[Network] Erreur accept: {e}")

    # --- MODE CLIENT ---
    def connect_to_peer(self, ip, port):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.connect((ip, port))
            self.conn = sock
            self.callback(f"[Network] Connecté à {ip}:{port}")
            self._perform_handshake(self.conn)
            self._start_receiver(self.conn)
            return True
        except Exception as e:
            self.callback(f"[Network] Erreur de connexion : {e}")
            self.conn = None
            return False

    # --- ÉCHANGE DE CLÉS (X25519) ---
    def _perform_handshake(self, conn):
        try:
            # Envoi de notre clé publique (longueur + bytes)
            my_pub = self.crypto.get_public_key()
            conn.sendall(len(my_pub).to_bytes(4, "big") + my_pub)

            # Lecture de la clé publique du pair
            raw_len = recv_all(conn, 4)
            if not raw_len:
                self.callback("[Network] ERREUR : clé publique non reçue")
                return

            peer_len = int.from_bytes(raw_len, "big")
            peer_pub = recv_all(conn, peer_len)
            if not peer_pub:
                self.callback("[Network] ERREUR : lecture clé publique incomplète")
                return

            # Dériver la clé partagée
            if self.crypto.derive_shared_key(peer_pub):
                self.callback("[Network] 🔐 Clé partagée établie")
            else:
                self.callback("[Network] ❌ Échec DH")
        except Exception as e:
            self.callback(f"[Network] Erreur handshake: {e}")

    # --- ENVOYER MESSAGE ---
    def send_message(self, message):
        if not self.conn:
            self.callback("[Network] ERREUR envoi : pas de connexion active")
            return False
        try:
            encrypted = self.crypto.encrypt_message(message)
            self.conn.sendall(len(encrypted).to_bytes(4, "big") + encrypted)
            return True
        except Exception as e:
            self.callback(f"[Network] ERREUR envoi : {e}")
            return False

    # --- RÉCEPTION MESSAGES ---
    def _start_receiver(self, conn):
        threading.Thread(target=self._recv_thread, args=(conn,), daemon=True).start()

    def _recv_thread(self, conn):
        try:
            while True:
                raw_len = recv_all(conn, 4)
                if not raw_len:
                    self.callback("[Network] Déconnecté")
                    break
                msg_len = int.from_bytes(raw_len, 'big')
                encrypted = recv_all(conn, msg_len)
                if not encrypted:
                    self.callback("[Network] Données incomplètes")
                    break

                try:
                    msg = self.crypto.decrypt_message(encrypted)
                    self.callback(f"[Pair] {msg}")
                except Exception as e:
                    self.callback(f"[Network] Erreur de déchiffrement: {e}")
        except Exception as e:
            self.callback(f"[Network] Receiver error: {e}")
        finally:
            try:
                if self.conn:
                    self.conn.close()
            except:
                pass
            self.conn = None

    def close_connection(self):
        try:
            if self.conn:
                self.conn.close()
        except:
            pass
        try:
            if self.sock:
                self.sock.close()
        except:
            pass
        self.conn = None
        self.sock = None
        self.callback("[Network] Connexion fermée.")
