import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'a_very_secret_key_for_dev'
    # SQLALCHEMY_DATABASE_URI will be set dynamically in create_app
    SQLALCHEMY_TRACK_MODIFICATIONS = False
