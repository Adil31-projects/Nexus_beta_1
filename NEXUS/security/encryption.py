"""Authenticated encryption helpers using the cryptography package."""
class EncryptionService:
    def __init__(self, fernet):
        self._fernet = fernet
    def encrypt(self, value: bytes) -> bytes: return self._fernet.encrypt(value)
    def decrypt(self, value: bytes) -> bytes: return self._fernet.decrypt(value)
