from cryptography.fernet import Fernet
import os

FERNET_KEY = os.environ.get('FERNET_KEY')
if not FERNET_KEY:
    # For dev only: generate a key and print it once (do not do this in prod)
    FERNET_KEY = Fernet.generate_key().decode()
    print('Generated FERNET_KEY for dev:', FERNET_KEY)

fernet = Fernet(FERNET_KEY.encode())

def encrypt_text(plaintext: str) -> str:
    return fernet.encrypt(plaintext.encode()).decode()

def decrypt_text(token: str) -> str:
    return fernet.decrypt(token.encode()).decode()
