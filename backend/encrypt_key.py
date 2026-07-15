import json
from cryptography.fernet import Fernet
import os

def encrypt_service_account():
    file_path = "credentitals/service_accont_key.json"
    env_path = ".env"
    
    # Read the JSON file
    with open(file_path, "rb") as f:
        data = f.read()

    # Generate a strong encryption key
    key = Fernet.generate_key()
    fernet = Fernet(key)
    
    # Encrypt the data
    encrypted_data = fernet.encrypt(data)

    # Append to .env
    with open(env_path, "a") as f:
        f.write("\n# Encrypted Google Workspace Service Account Key\n")
        f.write(f"ENCRYPTION_KEY=\"{key.decode()}\"\n")
        f.write(f"DWD_service_account_key=\"{encrypted_data.decode()}\"\n")
        
    print("Encryption successful.")

if __name__ == "__main__":
    encrypt_service_account()
