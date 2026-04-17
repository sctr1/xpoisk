import os
import hashlib
from dotenv import load_dotenv

load_dotenv()

class Config:
    PASSWORD_HASH = os.environ.get("PASSWORD_HASH")
    
    #пути к файлам
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DB_PATH = os.path.join(BASE_DIR, "db.db")
    IMAGES_DIR = os.path.join(BASE_DIR, "images")
    
    #создаем папку для изображений
    os.makedirs(IMAGES_DIR, exist_ok=True)
    
    @classmethod
    def verify_password(cls, password):
        #проверяет пароль против хэша
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        return password_hash == cls.PASSWORD_HASH
    
    @classmethod
    def generate_password_hash(cls, password):
        #генерит хэш пароля (для первой настройки)
        return hashlib.sha256(password.encode()).hexdigest()