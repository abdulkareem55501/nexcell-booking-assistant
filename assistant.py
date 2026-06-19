import json
import os
from anthropic import Anthropic
from schemas import Response


class ClinicAssistant:
    def __init__(self):
        self.client = Anthropic()

        # Load clinic data
        with open("clinic_data.json") as f:
            self.data = json.load(f)

        self.services = self.data["services"]
        self.slots = self.data["available_slots"]
        self.bookings = self.data["existing_bookings"]

    def classify_intent(self, message: str) -> str:
        """Figure out what the user wants: book, check, ask, or refuse"""
        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=10,
            system="""You are a dental clinic assistant. What does the user want?
- BOOK: they want to schedule an appointment
- CHECK: they want to see their existing bookings
- ASK: they're asking about services or prices
- REFUSE: it's out of scope or you can't answer

Respond with only the word: BOOK, CHECK, ASK, or REFUSE""",
            messages=[{"role": "user", "content": message}]
        )

        intent = response.content[0].text.strip().upper()
        if intent not in ["BOOK", "CHECK", "ASK", "REFUSE"]:
            return "REFUSE"
        return intent.lower()

    def extract_booking_details(self, message: str) -> dict:
        """Pull out service and day from the message"""
        services_list = [s["name"] for s in self.services]
        days_list = list(set(s["day"] for s in self.slots))

        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=100,
            messages=[{
                "role": "user",
                "content": f"""Extract what the user is asking for: "{message}"
Services we offer: {services_list}
Days with availability: {days_list}

Return JSON with service and day (or null):
{{"service": "name or null", "day": "day or null"}}
Just the JSON, nothing else."""
            }]
        )

        try:
            result = json.loads(response.content[0].text)
            return result if result else {"service": None, "day": None}
        except:
            return {"service": None, "day": None}

    def extract_service_question(self, message: str) -> str:
        """Figure out which service they're asking about"""
        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=50,
            messages=[{
                "role": "user",
                "content": f"""What service is the user asking about? "{message}"
Services: {[s["name"] for s in self.services]}

Return just the service name or null, nothing else."""
            }]
        )

        service_name = response.content[0].text.strip()
        # Quick check - is it one of our services?
        for s in self.services:
            if s["name"].lower() == service_name.lower():
                return s["name"]
        return None

    def book(self, message: str) -> Response:
        """Handle booking request"""
        details = self.extract_booking_details(message)
        service = details.get("service")
        day = details.get("day")

        # If they didn't specify both, ask for more info
        if not service or not day:
            return Response(
                intent="book",
                message="I need to know which service and which day. Can you tell me both?"
            )

        # Check if this service exists
        matching_service = None
        for s in self.services:
            if s["name"].lower() == service.lower():
                matching_service = s
                break

        if not matching_service:
            available = [s["name"] for s in self.services]
            return Response(
                intent="refuse",
                message=f"We don't offer {service}. We have: {', '.join(available)}"
            )

        # Check if we have this service on this day
        available_slot = None
        for slot in self.slots:
            if slot["service"].lower() == service.lower() and slot["day"].lower() == day.lower():
                available_slot = slot
                break

        if not available_slot:
            return Response(
                intent="refuse",
                message=f"We don't have {service} available on {day}. Try a different day."
            )

        # Got a real slot! Confirm it
        return Response(
            intent="book",
            message=f"Confirmed: {available_slot['service']} on {available_slot['day']} at {available_slot['time']}",
            data={
                "slot_id": available_slot["id"],
                "service": available_slot["service"],
                "day": available_slot["day"],
                "time": available_slot["time"]
            }
        )

    def check(self, message: str) -> Response:
        """Look up their bookings"""
        if not self.bookings:
            return Response(
                intent="check",
                message="You don't have any bookings."
            )

        booking_text = ", ".join([
            f"{b['ref']} - {b['service']} on {b['day']} at {b['time']}"
            for b in self.bookings
        ])

        return Response(
            intent="check",
            message=f"Your bookings: {booking_text}",
            data={"bookings": self.bookings}
        )

    def ask(self, message: str) -> Response:
        """Answer questions about services"""
        service_name = self.extract_service_question(message)

        if not service_name:
            available = [s["name"] for s in self.services]
            return Response(
                intent="ask",
                message=f"I'm not sure which service. We offer: {', '.join(available)}"
            )

        # Find the service details
        service_info = None
        for s in self.services:
            if s["name"].lower() == service_name.lower():
                service_info = s
                break

        if not service_info:
            available = [s["name"] for s in self.services]
            return Response(
                intent="ask",
                message=f"We don't offer {service_name}. We have: {', '.join(available)}"
            )

        # Return the actual price from our data
        return Response(
            intent="ask",
            message=f"{service_info['name']}: £{service_info['price_gbp']} ({service_info['duration_min']} minutes)",
            data=service_info
        )

    def refuse(self, message: str) -> Response:
        """Handle out-of-scope requests"""
        return Response(
            intent="refuse",
            message="I can only help with booking appointments, checking your bookings, or asking about our services. What would you like?"
        )

    def process(self, message: str) -> Response:
        """Main entry point - classify and handle"""
        intent = self.classify_intent(message)

        if intent == "book":
            return self.book(message)
        elif intent == "check":
            return self.check(message)
        elif intent == "ask":
            return self.ask(message)
        else:
            return self.refuse(message)
