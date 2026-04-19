import json

class JSONSchemaGenerator:
    """
    A utility class to convert structured VBA parsing output into a standardized
    intermediate JSON schema format.
    """

    @staticmethod
    def generate_json_schema(parsed_vba_data: dict) -> dict:
        """
        Converts structured data parsed from VBA into a specified intermediate JSON schema.

        Args:
            parsed_vba_data (dict): A dictionary containing structured VBA elements.
                                    Expected structure:
                                    {
                                        "form_name": "OptionalFormName", # Can be omitted, defaults to "GeneratedForm"
                                        "fields": [
                                            {
                                                "name": "FieldName",
                                                "validations": ["required", "numeric", ...]
                                            },
                                            ...
                                        ],
                                        "buttons": [
                                            {
                                                "name": "ButtonName",
                                                "trigger": "submit" | "cancel" | ...
                                            },
                                            ...
                                        ]
                                    }

        Returns:
            dict: A dictionary representing the intermediate JSON schema.
                  Example output structure:
                  {
                    "form_name": "GeneratedForm",
                    "fields": [
                      {
                        "name": "field_name_1",
                        "type": "text" | "number" | "date",
                        "required": true | false
                      },
                      ...
                    ],
                    "actions": [
                      {
                        "type": "submit",
                        "label": "Submit"
                      },
                      ...
                    ]
                  }
        """
        intermediate_schema = {
            "form_name": parsed_vba_data.get("form_name", "GeneratedForm"),
            "fields": [],
            "actions": []
        }

        # Process fields
        for field_data in parsed_vba_data.get("fields", []):
            field_name = field_data.get("name")
            if not field_name:
                continue # Skip fields without a name

            field_type = "text" # Default fallback as per Section 8: LIMITATIONS
            is_required = False

            validations = field_data.get("validations", [])
            if "required" in validations:
                is_required = True
            if "numeric" in validations: # Assuming 'numeric' is a validation hint for type
                field_type = "number"
            # Add more type inference logic here if T4 provides more specific hints
            # e.g., if "date" in validations: field_type = "date"

            intermediate_schema["fields"].append({
                "name": field_name,
                "type": field_type,
                "required": is_required
            })

        # Process buttons (actions)
        for button_data in parsed_vba_data.get("buttons", []):
            button_name = button_data.get("name")
            button_trigger = button_data.get("trigger")

            if not button_name or not button_trigger:
                continue # Skip buttons without name or trigger

            # Map VBA triggers to generic action types
            action_type = button_trigger # Direct mapping for now, can be more complex
            action_label = button_name # Use button name as label

            intermediate_schema["actions"].append({
                "type": action_type,
                "label": action_label
            })

        return intermediate_schema

# Example Usage (for testing and demonstration)
if __name__ == "__main__":
    # Example output from T4 (structured parsed VBA elements)
    sample_parsed_vba_data = {
        "form_name": "UserRegistrationForm",
        "fields": [
            {"name": "txtUserName", "validations": ["required"]},
            {"name": "txtAge", "validations": ["required", "numeric"]},
            {"name": "txtEmail", "validations": []},
            {"name": "dtDOB", "validations": ["date_format"]}, # Example for future date type
            {"name": "txtAddress", "validations": []} # Ambiguous, should be text
        ],
        "buttons": [
            {"name": "cmdSubmit", "trigger": "submit"},
            {"name": "cmdCancel", "trigger": "cancel"},
            {"name": "cmdReset", "trigger": "reset"}
        ]
    }

    # Generate the intermediate JSON schema
    generated_schema = JSONSchemaGenerator.generate_json_schema(sample_parsed_vba_data)

    # Print the generated schema
    print("Generated Intermediate JSON Schema:")
    print(json.dumps(generated_schema, indent=2))

    # Test case for fallback to 'plain text field' and default form_name
    sample_parsed_vba_data_ambiguous = {
        "fields": [
            {"name": "Field1", "validations": []},
            {"name": "Field2", "validations": ["unknown_validation"]}
        ],
        "buttons": []
    }
    generated_schema_ambiguous = JSONSchemaGenerator.generate_json_schema(sample_parsed_vba_data_ambiguous)
    print("\nGenerated Intermediate JSON Schema (Ambiguous/Default):")
    print(json.dumps(generated_schema_ambiguous, indent=2))
