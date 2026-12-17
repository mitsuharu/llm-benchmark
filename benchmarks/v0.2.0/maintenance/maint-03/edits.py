from offsets import index

def apply(text, changes):
    for a,b,s in changes:
        text = text[:index(text,a)] + s + text[index(text,b):]
    return text
