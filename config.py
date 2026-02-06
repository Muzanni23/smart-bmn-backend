import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-smart-bmn-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///smart_bmn.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ML_SERVICE_URL = os.environ.get('ML_SERVICE_URL') or 'http://localhost:5001'
    # Go up one level to project root, then into frontend/static/uploads
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'frontend', 'static', 'uploads')
    ML_MODEL_PATH = os.path.join(os.getcwd(), 'ml', 'saved_models')
    
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)
    
    if not os.path.exists(ML_MODEL_PATH):
        os.makedirs(ML_MODEL_PATH)
