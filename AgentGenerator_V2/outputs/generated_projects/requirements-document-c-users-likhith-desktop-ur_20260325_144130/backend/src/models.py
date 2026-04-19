from backend.src.database import db
import json

class Form(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    schema_json = db.Column(db.Text, nullable=False) # Storing the full JSON schema as text

    fields = db.relationship('Field', backref='form', lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f'<Form {self.name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'schema': json.loads(self.schema_json),
            'fields': [field.to_dict() for field in self.fields]
        }

class Field(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(db.Integer, db.ForeignKey('form.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    type = db.Column(db.String(50), nullable=False) # e.g., 'text', 'number', 'boolean'
    label = db.Column(db.String(255), nullable=True) # Display label for the field
    required = db.Column(db.Boolean, default=False)
    validation_pattern = db.Column(db.String(255), nullable=True) # e.g., 'numeric', 'email'
    default_value = db.Column(db.Text, nullable=True)
    properties_json = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f'<Field {self.name} (Form ID: {self.form_id})>'

    def to_dict(self):
        properties = json.loads(self.properties_json) if self.properties_json else {}
        return {
            'id': self.id,
            'form_id': self.form_id,
            'name': self.name,
            'type': self.type,
            'label': self.label,
            'required': self.required,
            'validation_pattern': self.validation_pattern,
            'default_value': self.default_value,
            **properties
        }
