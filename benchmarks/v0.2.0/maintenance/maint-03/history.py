from edits import apply

class Document:
    def __init__(self, text):
        self.text = text
        self.revision = 0

    def commit(self, expected, changes):
        if expected != self.revision:
            raise RuntimeError()
        self.text = apply(self.text, changes)
        self.revision += 1
        return self.revision
