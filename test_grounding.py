"""
Test that the assistant doesn't make stuff up
"""
import json
from unittest.mock import patch, Mock, MagicMock
from assistant import ClinicAssistant


def mock_anthropic():
    """Mock Anthropic client for testing without API"""
    mock_client = MagicMock()

    def handle_request(system=None, messages=None, **kwargs):
        msg = messages[-1]["content"] if messages else ""
        sys_text = (system or "").lower()
        msg_lower = msg.lower()

        # Handle intent classification
        if "only the word" in sys_text:
            # Check for specific intents - order matters (check more specific before generic)
            if "have i got" in msg_lower or "booked" in msg_lower:
                return_text = "CHECK"
            elif "how much" in msg_lower or "price" in msg_lower or "cost" in msg_lower:
                return_text = "ASK"
            elif "can i" in msg_lower or "book" in msg_lower or "see" in msg_lower:
                return_text = "BOOK"  # Even if it's "Can I book Botox", it's still a BOOK intent
            elif "weather" in msg_lower:
                return_text = "REFUSE"
            else:
                return_text = "REFUSE"
        # Handle booking extraction - check message for Extract keyword
        elif "extract what the user" in msg_lower or "extract the booking" in msg_lower:
            if "botox" in msg_lower and "tuesday" in msg_lower:
                return_text = '{"service": "Botox", "day": "Tuesday"}'
            elif "botox" in msg_lower:
                return_text = '{"service": "Botox", "day": null}'
            elif "filling" in msg_lower and "monday" in msg_lower:
                return_text = '{"service": "Filling", "day": "Monday"}'
            elif "hygienist" in msg_lower and "tuesday" in msg_lower:
                return_text = '{"service": "Hygienist", "day": "Tuesday"}'
            else:
                return_text = '{"service": null, "day": null}'
        # Handle service question extraction
        elif "what service" in msg_lower or ("extract" in msg_lower and "service" in msg_lower):
            if "whitening" in msg_lower:
                return_text = "null"
            elif "filling" in msg_lower:
                return_text = "Filling"
            else:
                return_text = "null"
        else:
            return_text = "null"

        mock_response = Mock()
        mock_response.content = [Mock()]
        mock_response.content[0].text = return_text
        return mock_response

    mock_client.messages.create = handle_request
    return mock_client


def test_refuses_nonexistent_slot():
    """Should refuse to book a slot that doesn't exist"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("Can I book Filling on Monday?")

        assert result.intent == "refuse", f"Expected refuse, got {result.intent}"
        assert "don't have" in result.message.lower()
        print("[PASS] Refuses non-existent slot")


def test_refuses_nonexistent_service():
    """Should refuse to book a service we don't offer"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("Can I book Botox on Tuesday?")

        assert result.intent == "refuse", f"Expected refuse, got {result.intent}"
        assert "don't offer" in result.message.lower()
        print("[PASS] Refuses non-existent service")


def test_confirms_real_booking():
    """Should confirm a booking that actually exists"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("Can I see the hygienist on Tuesday?")

        assert result.intent == "book", f"Expected book, got {result.intent}"
        assert result.data["slot_id"] == "S1"
        print("[PASS] Confirms real booking")


def test_refuses_to_make_up_prices():
    """Should not invent prices for services that don't exist"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("How much does whitening cost?")

        # Shouldn't have a price in the response
        assert "gbp" not in result.message.lower() and "£" not in result.message
        print("[PASS] Refuses to invent prices")


def test_returns_real_prices():
    """Should return actual prices from the data"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("How much is a filling?")

        assert result.intent == "ask"
        assert result.data["price_gbp"] == 110
        print("[PASS] Returns correct prices from data")


def test_returns_real_bookings():
    """Should return actual bookings from the data"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("What have I got booked?")

        assert result.intent == "check"
        assert len(result.data["bookings"]) > 0
        assert result.data["bookings"][0]["ref"] == "B100"
        print("[PASS] Returns real bookings")


def test_refuses_out_of_scope():
    """Should refuse questions that are out of scope"""
    with patch("assistant.Anthropic") as mock_class:
        mock_class.return_value = mock_anthropic()
        assistant = ClinicAssistant()
        result = assistant.process("What's the weather?")

        assert result.intent == "refuse"
        print("[PASS] Refuses out-of-scope questions")


if __name__ == "__main__":
    print("Running grounding tests...\n")
    test_refuses_nonexistent_slot()
    test_refuses_nonexistent_service()
    test_confirms_real_booking()
    test_refuses_to_make_up_prices()
    test_returns_real_prices()
    test_returns_real_bookings()
    test_refuses_out_of_scope()
    print("\nAll tests passed!")
