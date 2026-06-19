#!/usr/bin/env python3
"""Quick demo of the assistant"""
import json
import os
from assistant import ClinicAssistant


if __name__ == "__main__":
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Need ANTHROPIC_API_KEY set")
        exit(1)

    assistant = ClinicAssistant()

    tests = [
        "Can I see the hygienist on Tuesday?",
        "What have I got booked?",
        "How much is a filling?",
        "Do you do Botox?",
        "What's the weather?",
    ]

    print("=" * 60)
    print("Demo: Booking Assistant")
    print("=" * 60)

    for msg in tests:
        print(f"\nUser: {msg}")
        result = assistant.process(msg)
        print(f"Intent: {result.intent}")
        print(f"Message: {result.message}")
        if result.data:
            print(f"Data: {json.dumps(result.data, indent=2)}")
