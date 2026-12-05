def evaluate(bound: dict) -> bool:
    val = bound.get('value', '')
    rules = bound.get('rules', [])
    for rule in rules:
        if rule == 'NotEmpty':
            if not val:
                return False
        elif rule == 'is_int':
            if not (val.isdigit()):
                return False
        else:
            return False
    return True