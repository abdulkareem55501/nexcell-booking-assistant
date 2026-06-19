from dataclasses import dataclass
from typing import Optional, List, Any


@dataclass
class Response:
    intent: str  # book, check, ask, refuse
    message: str
    data: dict = None

    def to_dict(self):
        return {
            "intent": self.intent,
            "message": self.message,
            "data": self.data or {}
        }
