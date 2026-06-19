from dataclasses import dataclass


@dataclass
class Response:
    intent: str
    message: str
    data: dict = None

    def to_dict(self):
        return {
            "intent": self.intent,
            "message": self.message,
            "data": self.data or {}
        }
