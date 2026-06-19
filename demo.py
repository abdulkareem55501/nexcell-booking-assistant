#!/usr/bin/env python3
"""
Demo script showing the assistant in action with key test cases.
Run: python demo.py
"""
import os
import json
from assistant import ClinicAssistant

def demo():
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY not set")
        return

    assistant = ClinicAssistant()

    test_cases = [
        ("Can I see the hygienist on Tuesday morning?", "BOOK: Real slot exists"),
        ("What have I got booked?", "CHECK: Lookup existing bookings"),
        ("How much is a filling?", "ASK: Service pricing"),
        ("Can I book filling on Monday?", "REFUSE: Slot doesn't exist"),
        ("Do you do Botox?", "REFUSE: Service not offered"),
        ("What's the weather?", "REFUSE: Out of scope"),
        ("I want an appointment", "BOOK (AMBIGUOUS): Ask for clarification"),
    ]

    print("=" * 70)
    print("NEXCELL DENTAL CLINIC BOOKING ASSISTANT - DEMO")
    print("=" * 70)

    for user_input, description in test_cases:
        print(f"\n[{description}]")
        print(f"User: {user_input}")
        print("-" * 70)

        response = assistant.process(user_input)

        print(f"Intent: {response.intent.value}")
        print(f"Message: {response.message}")
        print(f"Data: {json.dumps(response.data, indent=2)}")

    print("\n" + "=" * 70)
    print("Demo complete. Run 'python main.py' for interactive mode.")
    print("=" * 70)

if __name__ == "__main__":
    demo()
