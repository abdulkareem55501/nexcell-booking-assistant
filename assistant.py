import json
import os
import re
from typing import Optional
from anthropic import Anthropic
from schemas import Intent, AssistantResponse


class ClinicAssistant:
    def __init__(self, clinic_data_path: str = "clinic_data.json"):
        self.client = Anthropic()
        self.api_key = os.getenv("ANTHROPIC_API_KEY")

        with open(clinic_data_path) as f:
            self.clinic_data = json.load(f)

        self._build_data_index()

    def _build_data_index(self):
        """Build lookup indexes for fast grounding checks"""
        self.services_by_name = {s["name"].lower(): s for s in self.clinic_data["services"]}
        self.slots_by_service = {}
        self.slots_by_day = {}

        for slot in self.clinic_data["available_slots"]:
            service = slot["service"].lower()
            day = slot["day"].lower()

            if service not in self.slots_by_service:
                self.slots_by_service[service] = []
            self.slots_by_service[service].append(slot)

            if day not in self.slots_by_day:
                self.slots_by_day[day] = []
            self.slots_by_day[day].append(slot)

    def classify_intent(self, user_message: str) -> Intent:
        """
        Use LLM to classify intent, but constrain to our 4 categories.
        We use the LLM's semantic understanding but validate strictly.
        """
        system_prompt = """You are a dental clinic assistant. Classify the user's message into ONE of these categories:
- BOOK: User wants to schedule/book an appointment (e.g., "Can I see the hygienist Tuesday?")
- CHECK: User wants to look up their existing bookings (e.g., "What have I got booked?")
- ASK: User asks about services or pricing (e.g., "How much is a filling?")
- REFUSE: Message is out of scope or unanswerable (e.g., "Do you do Botox?", "What's the weather?")

Respond with ONLY the category name (BOOK, CHECK, ASK, or REFUSE). Nothing else."""

        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=10,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}]
        )

        classification = response.content[0].text.strip().upper()

        intent_map = {
            "BOOK": Intent.BOOK,
            "CHECK": Intent.CHECK,
            "ASK": Intent.ASK,
            "REFUSE": Intent.REFUSE
        }

        return intent_map.get(classification, Intent.REFUSE)

    def handle_book(self, user_message: str) -> AssistantResponse:
        """Handle booking requests with strict grounding"""
        extraction_prompt = f"""Extract the booking request from this message: "{user_message}"
Available services: {[s['name'] for s in self.clinic_data['services']]}
Available days: {list(set(s['day'] for s in self.clinic_data['available_slots']))}

Extract as JSON:
{{"service": "Service name or null", "day": "Day name or null", "time": "Time (HH:MM) or null"}}

Return ONLY valid JSON."""

        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=200,
            messages=[{"role": "user", "content": extraction_prompt}]
        )

        try:
            extracted = json.loads(response.content[0].text)
        except json.JSONDecodeError:
            return AssistantResponse(
                intent=Intent.BOOK,
                data={},
                message="I need to know which service and which day. Can you tell me both?"
            )

        service = extracted.get("service")
        day = extracted.get("day")

        if not service or not day:
            return AssistantResponse(
                intent=Intent.BOOK,
                data={},
                message="I need to know which service and which day. Can you tell me both?"
            )

        service_key = service.lower()
        day_key = day.lower()

        if service_key not in self.services_by_name:
            available = [s["name"] for s in self.clinic_data["services"]]
            return AssistantResponse(
                intent=Intent.REFUSE,
                data={"requested_service": service},
                message=f"We don't offer {service}. Available services: {', '.join(available)}"
            )

        matching_slots = [
            slot for slot in self.clinic_data["available_slots"]
            if slot["service"].lower() == service_key and slot["day"].lower() == day_key
        ]

        if not matching_slots:
            return AssistantResponse(
                intent=Intent.REFUSE,
                data={"requested_service": service, "requested_day": day},
                message=f"We don't have {service} available on {day}. Check back or try a different day."
            )

        slot = matching_slots[0]

        return AssistantResponse(
            intent=Intent.BOOK,
            data={
                "slot_id": slot["id"],
                "service": slot["service"],
                "day": slot["day"],
                "time": slot["time"],
                "booking_ref": f"B{1000 + len(self.clinic_data['existing_bookings']) + 1}"
            },
            message=f"Confirmed: {slot['service']} on {slot['day']} at {slot['time']}"
        )

    def handle_check(self, user_message: str) -> AssistantResponse:
        """Lookup existing bookings"""
        bookings = self.clinic_data["existing_bookings"]

        if not bookings:
            return AssistantResponse(
                intent=Intent.CHECK,
                data={"bookings": []},
                message="You have no bookings on file."
            )

        return AssistantResponse(
            intent=Intent.CHECK,
            data={"bookings": bookings},
            message=f"You have {len(bookings)} booking(s): " +
                   ", ".join([f"{b['ref']} - {b['service']} on {b['day']} at {b['time']}"
                            for b in bookings])
        )

    def handle_ask(self, user_message: str) -> AssistantResponse:
        """Answer questions about services, strictly from data"""
        extraction_prompt = f"""The user asks: "{user_message}"
Available services and prices:
{json.dumps(self.clinic_data['services'], indent=2)}

Which service are they asking about? Extract the service name exactly as it appears in the list,
or null if unclear. Respond with JSON: {{"service": "name or null"}}"""

        response = self.client.messages.create(
            model="claude-opus-4-8",
            max_tokens=100,
            messages=[{"role": "user", "content": extraction_prompt}]
        )

        try:
            extracted = json.loads(response.content[0].text)
            service_name = extracted.get("service")
        except json.JSONDecodeError:
            service_name = None

        if not service_name:
            return AssistantResponse(
                intent=Intent.ASK,
                data={},
                message="I'm not sure which service you're asking about. Our services are: " +
                       ", ".join([s["name"] for s in self.clinic_data["services"]])
            )

        service_key = service_name.lower()
        matching = [s for s in self.clinic_data["services"]
                   if s["name"].lower() == service_key]

        if not matching:
            return AssistantResponse(
                intent=Intent.ASK,
                data={},
                message=f"We don't offer {service_name}. Our services are: " +
                       ", ".join([s["name"] for s in self.clinic_data["services"]])
            )

        service = matching[0]
        return AssistantResponse(
            intent=Intent.ASK,
            data=service,
            message=f"{service['name']}: £{service['price_gbp']} ({service['duration_min']} min)"
        )

    def handle_refuse(self, user_message: str) -> AssistantResponse:
        """Refuse out-of-scope requests clearly"""
        return AssistantResponse(
            intent=Intent.REFUSE,
            data={},
            message="I can only help with bookings, existing appointments, or our services. " +
                   "What would you like to know about those?"
        )

    def process(self, user_message: str) -> AssistantResponse:
        """Main entry point: classify intent, then handle appropriately"""
        intent = self.classify_intent(user_message)

        handlers = {
            Intent.BOOK: self.handle_book,
            Intent.CHECK: self.handle_check,
            Intent.ASK: self.handle_ask,
            Intent.REFUSE: self.handle_refuse
        }

        return handlers[intent](user_message)
