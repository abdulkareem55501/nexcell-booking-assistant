#!/usr/bin/env python3
import json
import os
from assistant import ClinicAssistant


if __name__ == "__main__":
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: set ANTHROPIC_API_KEY first")
        exit(1)

    assistant = ClinicAssistant()

    print("Dental Clinic Booking Assistant")
    print("Type 'quit' to exit\n")

    while True:
        try:
            user_input = input("You: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit"]:
                break

            response = assistant.process(user_input)
            print("\nAssistant:")
            print(json.dumps(response.to_dict(), indent=2))
            print()

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}\n")
