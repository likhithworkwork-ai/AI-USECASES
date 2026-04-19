import os
from backend.src.app import create_app

# Set FLASK_APP environment variable for 'flask run' command
os.environ['FLASK_APP'] = 'backend.src.app'

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
