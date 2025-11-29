from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
import os
from typing import Optional

class CryptoManager:
    """
    Échange de clés X25519 + dérivation HKDF -> clé AES-256 (GCM).
    Fonctionne correctement entre processus distincts.
    """
    def __init__(self):
        self.private_key = x25519.X25519PrivateKey.generate()
        self.public_key_bytes = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        self.shared_key: Optional[bytes] = None

    def get_public_key(self) -> bytes:
        return self.public_key_bytes

    def derive_shared_key(self, peer_public_key_bytes: bytes) -> bool:
        try:
            # Charger la clé publique X25519
            peer_public_key = x25519.X25519PublicKey.from_public_bytes(peer_public_key_bytes)

            # Calcul du secret partagé (32 octets)
            exchange_key = self.private_key.exchange(peer_public_key)

            # Dérivation d'une clé symétrique (AES-256) avec HKDF(SHA256)
            self.shared_key = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=b'handshake data',
                backend=default_backend()
            ).derive(exchange_key)
            return True
        except Exception as e:
            print(f"[Crypto] Erreur dérivation: {e}")
            self.shared_key = None
            return False

    def encrypt_message(self, message: str) -> bytes:
        if not self.shared_key:
            raise ValueError("Clé partagée non établie")
        iv = os.urandom(12)
        cipher = Cipher(algorithms.AES(self.shared_key), modes.GCM(iv), backend=default_backend())
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(message.encode('utf-8')) + encryptor.finalize()
        tag = encryptor.tag  # 16 octets
        return iv + tag + ciphertext

    def decrypt_message(self, encrypted_data: bytes) -> str:
        if not self.shared_key:
            raise ValueError("Clé partagée non établie")
        IV_LEN = 12
        TAG_LEN = 16
        if len(encrypted_data) < IV_LEN + TAG_LEN:
            raise ValueError("Données chiffrées incomplètes")
        iv = encrypted_data[:IV_LEN]
        tag = encrypted_data[IV_LEN:IV_LEN + TAG_LEN]
        ciphertext = encrypted_data[IV_LEN + TAG_LEN:]
        cipher = Cipher(algorithms.AES(self.shared_key), modes.GCM(iv, tag), backend=default_backend())
        decryptor = cipher.decryptor()
        decrypted_bytes = decryptor.update(ciphertext) + decryptor.finalize()
        return decrypted_bytes.decode('utf-8')
