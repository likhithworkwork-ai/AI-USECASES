import re

def parse_vba_logic(vba_text: str) -> list:
    """
    Parses raw VBA text to identify form elements, validations, and actions
    according to strict rules.

    Args:
        vba_text: A string containing the raw VBA code.

    Returns:
        A list of dictionaries, where each dictionary represents an identified
        form element or action.
    """
    parsed_elements = {} # Use a dict to store fields by name for easier updates
    actions = []

    # Regex patterns for general field access (to discover fields)
    # These patterns capture the field name.
    field_access_patterns = [
        re.compile(r"Me\.([a-zA-Z0-9_]+)\.(?:Value|Text|Caption)", re.IGNORECASE),
        re.compile(r"Range\(\"([a-zA-Z0-9_]+)\"\)", re.IGNORECASE),
        # Add other common control access patterns if necessary, e.g., Sheet1.TextBox1.Value
        # For now, sticking to Me. and Range() as primary "Named Fields" indicators.
    ]

    # Button Trigger pattern
    button_trigger_pattern = re.compile(r"Private Sub ([a-zA-Z0-9_]+)_Click\(\)", re.IGNORECASE)

    # Helper regex component to identify a field within a validation statement.
    # This handles both Me.FieldName.Property and Range("FieldName")
    # Group 1: FieldName from Me.FieldName or direct control name
    # Group 2: FieldName from Range("FieldName")
    field_identifier_in_validation = r"(?:Me\.)?([a-zA-Z0-9_]+)(?:\.(?:Value|Text|Caption))?|Range\(\"([a-zA-Z0-9_]+)\"\)"

    # Validation Patterns - Required
    required_patterns = [
        re.compile(rf"If\s+(?:{field_identifier_in_validation})\s*=\s*\"\"\s+Then", re.IGNORECASE),
        re.compile(rf"If\s+IsEmpty\(\s*(?:{field_identifier_in_validation})\s*\)\s+Then", re.IGNORECASE),
        re.compile(rf"If\s+Len\(\s*(?:{field_identifier_in_validation})\s*\)\s*=\s*0\s+Then", re.IGNORECASE),
        re.compile(rf"If\s+Trim\(\s*(?:{field_identifier_in_validation})\s*\)\s*=\s*\"\"\s+Then", re.IGNORECASE),
    ]

    # Validation Patterns - Numeric
    numeric_patterns = [
        re.compile(rf"If\s+Not\s+IsNumeric\(\s*(?:{field_identifier_in_validation})\s*\)\s+Then", re.IGNORECASE),
        re.compile(rf"If\s+(?:{field_identifier_in_validation})\s*(?:>|<|=|>=|<=|<>)\s*(?:\d+(\.\d*)?)\s+Then", re.IGNORECASE),
    ]

    # Helper to add/update field information in the parsed_elements dictionary
    def add_or_update_field(field_name: str, validation_type: str = None):
        if field_name not in parsed_elements:
            parsed_elements[field_name] = {
                "type": "field",
                "name": field_name,
                "validations": {
                    "required": False,
                    "numeric": False
                },
                "access": "read_write" # Default access, can be refined if more detailed analysis is required
            }
        if validation_type:
            parsed_elements[field_name]["validations"][validation_type] = True

    # Helper to extract field name from a regex match object that uses field_identifier_in_validation
    def get_field_name_from_validation_match(match_obj: re.Match) -> str | None:
        # The field_identifier_in_validation has two capturing groups for the field name.
        # Group 1 is for (?:Me.)?([a-zA-Z0-9_]+)(?:.Value|Text|Caption)?
        # Group 2 is for Range("([a-zA-Z0-9_]+)")
        if match_obj.group(1):
            return match_obj.group(1)
        elif match_obj.group(2):
            return match_obj.group(2)
        return None # Should not happen if the regex matched correctly

    # Process VBA code line by line
    for line in vba_text.splitlines():
        stripped_line = line.strip()

        # 1. Identify Button Triggers
        match_button = button_trigger_pattern.search(stripped_line)
        if match_button:
            button_name = match_button.group(1)
            actions.append({
                "type": "action",
                "name": "submit", # As per success criteria: "identifies 'Button_Click' or similar as a 'submit' action."
                "trigger": f"{button_name}_Click"
            })
            # Continue to next line, as this line is a sub declaration and not a field access/validation
            continue

        # 2. Identify Field Access and Named Fields (initial discovery and ensuring they are added)
        for pattern in field_access_patterns:
            match_field = pattern.search(stripped_line)
            if match_field:
                field_name = match_field.group(1) # These patterns have only one capturing group for the field name
                add_or_update_field(field_name)

        # 3. Identify Validation Patterns and update field properties
        # Check for required validations
        for pattern in required_patterns:
            match_required = pattern.search(stripped_line)
            if match_required:
                field_name = get_field_name_from_validation_match(match_required)
                if field_name:
                    add_or_update_field(field_name, "required")

        # Check for numeric validations
        for pattern in numeric_patterns:
            match_numeric = pattern.search(stripped_line)
            if match_numeric:
                field_name = get_field_name_from_validation_match(match_numeric)
                if field_name:
                    add_or_update_field(field_name, "numeric")

    # Convert the dictionary of fields to a list and combine with actions
    result = list(parsed_elements.values()) + actions
    return result
