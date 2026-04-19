from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import json
import os
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Database Models ---

class Form(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    schema_json = db.Column(db.Text, nullable=False) # Stores the full JSON schema of the form
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    fields = db.relationship('FormField', backref='form', lazy=True, cascade="all, delete-orphan")
    submissions = db.relationship('Submission', backref='form', lazy=True, cascade="all, delete-orphan") # New relationship

    def __repr__(self):
        return f'<Form {self.id}: {self.name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'schema': json.loads(self.schema_json) if self.schema_json else {},
            'created_at': self.created_at.isoformat()
        }

class FormField(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.Integer, db.ForeignKey('form.id'), nullable=False)
    field_name = db.Column(db.String(255), nullable=False)
    field_type = db.Column(db.String(50), nullable=False) # e.g., text, number, select
    field_options_json = db.Column(db.Text, nullable=True) # For select/radio types
    is_required = db.Column(db.Boolean, default=False)
    order = db.Column(db.Integer, default=0)

    def __repr__(self):
        return f'<FormField {self.id}: {self.field_name} for Form {self.form_id}>'

    def to_dict(self):
        options = json.loads(self.field_options_json) if self.field_options_json else None
        return {
            'id': self.id,
            'form_id': self.form_id,
            'name': self.field_name,
            'type': self.field_type,
            'options': options,
            'required': self.is_required,
            'order': self.order
        }

class Submission(db.Model): # New Model
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.Integer, db.ForeignKey('form.id'), nullable=False)
    data_json = db.Column(db.Text, nullable=False) # Stores the user's submitted data as a JSON string
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Submission {self.id} for Form {self.form_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'form_id': self.form_id,
            'data': json.loads(self.data_json) if self.data_json else {},
            'submitted_at': self.submitted_at.isoformat()
        }

# Create database tables if they don't exist
with app.app_context():
    db.create_all()

# --- API Endpoints ---

# T7: POST /upload endpoint (mocked VBA extraction, parsing, schema generation)
@app.route('/upload', methods=['POST'])
def upload_excel():
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    if file:
        # Mock file processing
        filename = file.filename
        # In a real scenario, save file, call VBA extraction, parse, generate schema
        # For now, let's simulate a successful schema generation
        mock_form_name = f"Form from {filename}"
        mock_form_description = f"Generated from uploaded Excel file: {filename}"
        mock_schema = {
            "title": mock_form_name,
            "description": mock_form_description,
            "fields": [
                {"name": "field1", "type": "text", "label": "Field One", "required": True},
                {"name": "field2", "type": "number", "label": "Field Two", "required": False}
            ]
        }

        try:
            new_form = Form(
                name=mock_form_name,
                description=mock_form_description,
                schema_json=json.dumps(mock_schema)
            )
            db.session.add(new_form)
            db.session.commit()

            # Add mock form fields based on the schema
            for field_data in mock_schema['fields']:
                new_field = FormField(
                    form_id=new_form.id,
                    field_name=field_data['name'],
                    field_type=field_data['type'],
                    is_required=field_data.get('required', False)
                )
                db.session.add(new_field)
            db.session.commit()

            return jsonify({
                "message": "File uploaded and form schema generated successfully",
                "form_id": new_form.id,
                "form_name": new_form.name,
                "schema": mock_schema
            }), 201
        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Error processing uploaded file: {e}")
            return jsonify({"error": "Failed to process file and generate form", "details": str(e)}), 500

# T8: GET /forms endpoint
@app.route('/forms', methods=['GET'])
def get_forms():
    forms = Form.query.all()
    forms_list = [{"id": form.id, "name": form.name, "description": form.description, "created_at": form.created_at.isoformat()} for form in forms]
    return jsonify(forms_list), 200

# T8: GET /form/<id> endpoint
@app.route('/form/<int:form_id>', methods=['GET'])
def get_form_by_id(form_id):
    form = Form.query.get(form_id)
    if not form:
        return jsonify({"error": f"Form with ID {form_id} not found"}), 404
    return jsonify(form.to_dict()), 200

# T9: POST /submit endpoint (New implementation)
@app.route('/submit', methods=['POST'])
def submit_form_data():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Request must be JSON"}), 400

    form_id = data.get('form_id')
    user_input_data = data.get('data') # Assuming the user's actual input is under a 'data' key

    if form_id is None:
        return jsonify({"error": "Missing 'form_id' in request"}), 400
    if user_input_data is None:
        return jsonify({"error": "Missing 'data' (user input) in request"}), 400
    if not isinstance(user_input_data, dict):
        return jsonify({"error": "'data' must be a JSON object"}), 400

    # Check if the form_id actually exists
    form = Form.query.get(form_id)
    if not form:
        return jsonify({"error": f"Form with ID {form_id} not found"}), 404

    try:
        # Store the user input data as a JSON string
        submission_data_json = json.dumps(user_input_data)

        new_submission = Submission(
            form_id=form_id,
            data_json=submission_data_json
        )
        db.session.add(new_submission)
        db.session.commit()

        return jsonify({
            "message": "Form data submitted successfully",
            "submission_id": new_submission.id,
            "form_id": new_submission.form_id,
            "submitted_at": new_submission.submitted_at.isoformat()
        }), 201

    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Error submitting form data: {e}")
        return jsonify({"error": "Failed to submit form data", "details": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
