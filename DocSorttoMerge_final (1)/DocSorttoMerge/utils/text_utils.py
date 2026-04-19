import re

def clean_category_name(category):
    category = re.sub(r"<.*?>", "", category)
    category = re.sub(r'[<>:"/\\|?*]', "", category)
    return category.strip()
