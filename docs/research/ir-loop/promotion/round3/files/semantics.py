from typing import List

def evaluate(bound: dict) -> bool:
    val = bound.get('value', '')
    rules = bound.get('rules', [])
    for rule in rules:
        if rule == 'NotEmpty':
            if not val:
                return False
        elif rule == 'is_int':
            if not (val.isdigit() or (val.startswith('-') and val[1:].isdigit())):
                return False
        else:
            # Undefined rules fail by default to ensure total behavior
            return False
    return True