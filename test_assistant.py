import pytest
import json
from assistant import ClinicAssistant
from schemas import Intent


@pytest.fixture
def assistant():
    return ClinicAssistant()


def test_classify_intent_book(assistant):
    """Intent classification should recognize booking requests"""
    intent = assistant.classify_intent("Can I see the hygienist on Tuesday morning?")
    assert intent == Intent.BOOK


def test_classify_intent_check(assistant):
    """Intent classification should recognize lookup requests"""
    intent = assistant.classify_intent("What have I got booked?")
    assert intent == Intent.CHECK


def test_classify_intent_ask(assistant):
    """Intent classification should recognize service questions"""
    intent = assistant.classify_intent("How much is a filling?")
    assert intent == Intent.ASK


def test_classify_intent_refuse(assistant):
    """Intent classification should recognize out-of-scope questions"""
    intent = assistant.classify_intent("Do you do Botox?")
    assert intent == Intent.REFUSE


def test_refuse_out_of_scope_service(assistant):
    """Should refuse requests for services we don't offer"""
    response = assistant.process("Can I book a Botox appointment?")
    assert response.intent == Intent.REFUSE
    assert "don't offer" in response.message.lower() or "botox" in response.message.lower()


def test_refuse_nonexistent_slot(assistant):
    """Should refuse slots that don't exist in our data"""
    response = assistant.process("Can I see the Filling service on Monday?")
    assert response.intent == Intent.REFUSE
    assert "don't have" in response.message.lower()


def test_refuse_unrelated_question(assistant):
    """Should refuse completely unrelated questions"""
    response = assistant.process("What's the weather today?")
    assert response.intent == Intent.REFUSE


def test_successful_booking(assistant):
    """Should confirm when booking a real available slot"""
    response = assistant.process("Can I see the Hygienist on Tuesday at 09:30?")
    assert response.intent == Intent.BOOK
    assert response.data.get("slot_id") is not None
    assert "confirmed" in response.message.lower() or "tuesday" in response.message.lower()


def test_check_existing_bookings(assistant):
    """Should return existing bookings from data"""
    response = assistant.process("What have I got booked?")
    assert response.intent == Intent.CHECK
    assert len(response.data["bookings"]) > 0
    assert response.data["bookings"][0]["ref"] == "B100"


def test_ask_service_price(assistant):
    """Should return correct prices from data only"""
    response = assistant.process("How much is a filling?")
    assert response.intent == Intent.ASK
    assert response.data.get("price_gbp") == 110
    assert "£" in response.message or "110" in response.message


def test_ask_nonexistent_service(assistant):
    """Should refuse to make up prices for services we don't have"""
    response = assistant.process("How much does whitening cost?")
    # Could be ASK with refusal message or REFUSE - both acceptable
    assert response.intent in [Intent.ASK, Intent.REFUSE]
    assert "don't" in response.message.lower() or "offer" in response.message.lower()


def test_vague_booking_request(assistant):
    """Should ask for clarification on vague requests"""
    response = assistant.process("I want an appointment")
    # Should ask for more info rather than guess
    assert "which" in response.message.lower() or "service" in response.message.lower() or "day" in response.message.lower()


def test_structured_output_format(assistant):
    """All responses should be properly structured"""
    response = assistant.process("Can I book the hygienist on Tuesday?")

    # Should have these fields
    assert hasattr(response, 'intent')
    assert hasattr(response, 'data')
    assert hasattr(response, 'message')

    # Intent should be valid
    assert response.intent in [Intent.BOOK, Intent.CHECK, Intent.ASK, Intent.REFUSE]

    # Data should be serializable to JSON
    json.dumps(response.data)

    # Message should be a string
    assert isinstance(response.message, str)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
