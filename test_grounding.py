#!/usr/bin/env python3
"""
Test grounding logic without requiring API key.
This demonstrates that the assistant refuses to hallucinate.
"""
import json
from unittest.mock import Mock, patch, MagicMock
from assistant import ClinicAssistant
from schemas import Intent


def create_mock_client():
    """Create a mock Anthropic client that responds to messages"""
    mock_client = MagicMock()

    def create_response(system=None, messages=None, **kwargs):
        # Simple extraction logic that mirrors what the LLM would do
        user_message = messages[-1]["content"] if messages else ""

        # For booking requests - extract service and day
        # Check specific combinations first before generic ones
        if "Botox" in user_message and "Tuesday" in user_message:
            response_text = '{"service": "Botox", "day": "Tuesday", "time": null}'
        elif "Botox" in user_message:
            # Vague Botox request
            response_text = '{"service": "Botox", "day": null, "time": null}'
        elif "Filling" in user_message and "Monday" in user_message:
            response_text = '{"service": "Filling", "day": "Monday", "time": null}'
        elif "Hygienist" in user_message and "Tuesday" in user_message:
            response_text = '{"service": "Hygienist", "day": "Tuesday", "time": "09:30"}'
        # For asking about prices - extract service name
        elif "whitening" in user_message.lower():
            response_text = '{"service": null}'
        elif "filling" in user_message.lower():
            response_text = '{"service": "Filling"}'
        else:
            response_text = '{"service": null}'

        mock_response = Mock()
        mock_response.content = [Mock()]
        mock_response.content[0].text = response_text
        return mock_response

    mock_client.messages.create = create_response
    return mock_client


@patch('assistant.Anthropic')
def test_grounding_nonexistent_slot(mock_anthropic_class):
    """Verify: Assistant refuses to confirm a slot that doesn't exist"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.BOOK):
        assistant = ClinicAssistant()
        response = assistant.handle_book("Can I book Filling on Monday?")

        assert response.intent == Intent.REFUSE, f"Should refuse, got {response.intent}"
        assert "don't have" in response.message.lower(), "Should explain slot doesn't exist"
        print("[PASS] Refuses non-existent slot (Filling on Monday)")


@patch('assistant.Anthropic')
def test_grounding_nonexistent_service(mock_anthropic_class):
    """Verify: Assistant refuses to book services we don't offer"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.BOOK):
        assistant = ClinicAssistant()
        response = assistant.handle_book("Can I book Botox on Tuesday?")

        assert response.intent == Intent.REFUSE, f"Should refuse, got {response.intent}"
        assert "don't offer" in response.message.lower(), "Should explain service doesn't exist"
        print("[PASS] Refuses non-existent service (Botox)")


@patch('assistant.Anthropic')
def test_grounding_successful_booking(mock_anthropic_class):
    """Verify: Assistant confirms real slots from data"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.BOOK):
        assistant = ClinicAssistant()
        response = assistant.handle_book("Can I see the Hygienist on Tuesday?")

        assert response.intent == Intent.BOOK, f"Should book, got {response.intent}"
        assert response.data.get("slot_id") == "S1", "Should return correct slot ID"
        assert response.data.get("service") == "Hygienist", "Should return correct service"
        print("[PASS] Confirms real slot from data")


@patch('assistant.Anthropic')
def test_grounding_ask_service_not_offered(mock_anthropic_class):
    """Verify: Assistant doesn't make up prices for services we don't have"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.ASK):
        assistant = ClinicAssistant()
        response = assistant.handle_ask("How much does whitening cost?")

        message_lower = response.message.lower()
        # Should either refuse or ask for clarification - not make up a price
        has_refusal_or_clarification = any(x in message_lower for x in
                                          ["don't", "offer", "not sure", "services"])
        assert has_refusal_or_clarification, "Should refuse to make up a price"
        # Most importantly, no price should be asserted
        assert "$" not in response.message and "gbp" not in message_lower, "Should not assert a price"
        print("[PASS] Refuses to invent price for non-existent service")


@patch('assistant.Anthropic')
def test_grounding_real_prices(mock_anthropic_class):
    """Verify: Prices come from data, not invented"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.ASK):
        assistant = ClinicAssistant()
        response = assistant.handle_ask("How much is a filling?")

        assert response.intent == Intent.ASK, f"Should answer, got {response.intent}"
        assert response.data.get("price_gbp") == 110, "Should return correct price from data"
        print("[PASS] Returns correct prices from data only")


@patch('assistant.Anthropic')
def test_grounding_existing_bookings(mock_anthropic_class):
    """Verify: Check intent returns only real bookings"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.CHECK):
        assistant = ClinicAssistant()
        response = assistant.handle_check("What have I booked?")

        bookings = response.data.get("bookings", [])
        assert len(bookings) > 0, "Should return existing bookings"
        assert bookings[0]["ref"] == "B100", "Should have correct booking"
        print("[PASS] Returns only real bookings from data")


@patch('assistant.Anthropic')
def test_grounding_refusal_unrelated(mock_anthropic_class):
    """Verify: Assistant refuses unrelated questions"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.REFUSE):
        assistant = ClinicAssistant()
        response = assistant.handle_refuse("What's the weather?")

        assert response.intent == Intent.REFUSE, "Should refuse"
        assert "can only help" in response.message.lower(), "Should explain scope"
        print("[PASS] Refuses unrelated questions")


@patch('assistant.Anthropic')
def test_ambiguous_request(mock_anthropic_class):
    """Verify: Vague requests get clarification request, not guess"""
    mock_anthropic_class.return_value = create_mock_client()

    with patch.object(ClinicAssistant, 'classify_intent', return_value=Intent.BOOK):
        assistant = ClinicAssistant()
        response = assistant.handle_book("I want an appointment")

        message_lower = response.message.lower()
        has_clarification = any(x in message_lower for x in
                               ["which", "service", "day", "need", "tell"])
        assert has_clarification, f"Should ask for clarification on vague request, got: {response.message}"
        print("[PASS] Asks for clarification on vague requests")


if __name__ == "__main__":
    print("=" * 60)
    print("GROUNDING TESTS - Ensuring No Hallucination")
    print("=" * 60 + "\n")

    try:
        test_grounding_nonexistent_slot()
        test_grounding_nonexistent_service()
        test_grounding_successful_booking()
        test_grounding_ask_service_not_offered()
        test_grounding_real_prices()
        test_grounding_existing_bookings()
        test_grounding_refusal_unrelated()
        test_ambiguous_request()

        print("\n" + "=" * 60)
        print("ALL GROUNDING TESTS PASSED")
        print("The assistant successfully refuses to hallucinate.")
        print("=" * 60)
    except AssertionError as e:
        print(f"\n[FAIL] {e}")
        exit(1)
