import re

PATTERNS = [
     ('EMAIL', re.compile(r'[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+[.][A-Za-z0-9.-]+')),
    ('SSN', re.compile(r'(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])')),
    ('CARD', re.compile(r'(?<![0-9])(?:[0-9][ -]?){13,16}(?![0-9])')),
    ('PHONE', re.compile(r'(?<![0-9])(?:[+][0-9]{1,3}[ .-]?)?(?:[(][0-9]{3}[)]|[0-9]{3})[ .-]?[0-9]{3}[ .-]?[0-9]{4}(?![0-9])')),
]

def redact(text):
    for label, pattern in PATTERNS:
        text = pattern.sub(f'[{label}]', text)
    return text