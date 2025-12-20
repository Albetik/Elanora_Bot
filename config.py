import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'supersecret-key-for-friendcrafthub'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///site.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'zip', 'jar', 'rar', 'mcworld', 'mcpack'}
    ADMIN_EMAIL = 'albetik@example.com'