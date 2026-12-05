import re
from typing import List

def evaluate(bound: dict) -> bool:
    val = bound.get('value', '')
    rules = bound.get('rules', [])
    
    for rule in rules:
        if rule == 'is_int':
            if not (val.isdigit() or (val.startswith('-') and val[1:].isdigit())):
                return False
        elif rule.startswith('range(') and rule.endswith(')'):
            try:
                parts = rule[6:-1].split(',')
                low, high = int(parts[0]), int(parts[1])
                if not (val.isdigit() or (val.startswith('-') and val[1:].isdigit())):
                    return False
                if not (low <= int(val) <= high):
                    return False
            except ValueError:
                return False
        elif rule == 'NotEmpty':
            if len(val) == 0:
                return False
        elif rule.startswith('Regex(') and rule.endswith(')'):
            pattern = rule[7:-1]
            try:
                if not re.search(pattern, val):
                    return False
            except re.error:
                return False
        else:
            # Unknown rules fail by default for safety in this pure op
            return False
    return True