from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from .config import Config
import os

db = SQLAlchemy()

def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    # Ensure the instance folder exists
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # Set the database URI after instance_path is known
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')

    db.init_app(app)

    from . import models # Import models to register them with SQLAlchemy

    with app.app_context():
        db.create_all() # Create database tables for our models

    # A simple route for testing
    @app.route('/')
    def hello():
        return 'Hello, Flask Backend!'

    return app
