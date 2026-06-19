import json
from anthropic import Anthropic
from schemas import Response


class ClinicAssistant:
    """
    Dental clinic booking assistant. Handles 4 intents: Book, Check, Ask, Refuse.
    All responses grounded in clinic_data.json - never makes things up.
    """

    def __init__(self):
        self.client = Anthropic()
        with open("clinic_data.json") as f:
            self.data = json.load(f)
        self.services = self.data["services"]
        self.slots = self.data["available_slots"]
        self.bookings = self.data["existing_bookings"]

    def classify_intent(self, message):
        """
        Use Claude to classify message into one of 4 intents.
        Constrained to: book, check, ask, refuse.
        Defaults to refuse if anything unexpected.
        """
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

    def extract_booking_details(self, message):
        """Extract service and day from user message using Claude."""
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

    def extract_service_question(self, message):
        """Extract which service the user is asking about."""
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
        for s in self.services:
            if s["name"].lower() == service_name.lower():
                return s["name"]
        return None

    def book(self, message):
        """
        Handle booking requests.
        Extracts service and day, checks if slot exists in data, confirms only if real.
        """
        details = self.extract_booking_details(message)
        service = details.get("service")
        day = details.get("day")

        if not service or not day:
            return Response(
                intent="book",
                message="I need to know which service and which day. Can you tell me both?"
            )

        # Check if the requested service actually exists in our data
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

        # Check if the slot actually exists in available_slots
        # This is the core grounding: only confirm if it's in the data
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

    def check(self, message):
        """Look up existing bookings from the data file."""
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

    def ask(self, message):
        """
        Answer questions about services.
        Only returns prices and info from clinic_data.json.
        """
        service_name = self.extract_service_question(message)

        if not service_name:
            available = [s["name"] for s in self.services]
            return Response(
                intent="ask",
                message=f"I'm not sure which service. We offer: {', '.join(available)}"
            )

        # Look up the service in our data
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

        # Return the actual price from the data, never guessed
        return Response(
            intent="ask",
            message=f"{service_info['name']}: £{service_info['price_gbp']} ({service_info['duration_min']} minutes)",
            data=service_info
        )

    def refuse(self, message):
        """Gracefully refuse out-of-scope or unanswerable requests."""
        return Response(
            intent="refuse",
            message="I can only help with booking appointments, checking your bookings, or asking about our services. What would you like?"
        )

    def process(self, message):
        """Main entry point. Classify intent and route to appropriate handler."""
        intent = self.classify_intent(message)

        if intent == "book":
            return self.book(message)
        elif intent == "check":
            return self.check(message)
        elif intent == "ask":
            return self.ask(message)
        else:
            return self.refuse(message)
