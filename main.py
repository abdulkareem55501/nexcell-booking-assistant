#!/usr/bin/env python3
import json
import os
import sys
from assistant import ClinicAssistant


def main():
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY environment variable not set")
        sys.exit(1)

    assistant = ClinicAssistant()

    print("=" * 60)
    print("Welcome to NexCell Dental Clinic Booking Assistant")
    print("=" * 60)
    print("Ask about bookings, check your appointments, or inquire about services.")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit", "q"]:
                print("Goodbye!")
                break

            response = assistant.process(user_input)

            print("\nAssistant:")
            print(json.dumps(response.model_dump(), indent=2))
            print()

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
