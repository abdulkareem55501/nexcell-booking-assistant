# Dental Clinic Booking Assistant

A simple chatbot that books appointments, answers questions about services, and looks up bookings—but **refuses to make things up**.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key-here"
python main.py
```

## How It Works

### Intent Classification
The assistant asks Claude what the user wants:
- **Book**: "Can I see the hygienist Tuesday?" → Try to schedule
- **Check**: "What have I got booked?" → Look up their appointments  
- **Ask**: "How much is a filling?" → Tell them the price
- **Refuse**: "Do you do Botox?" → Say we don't offer it

I use Claude for classification because it understands natural language better than rules. I force it into 4 categories—if it says anything else, it becomes REFUSE. This prevents it from inventing new intents.

### Grounding: Why It Doesn't Hallucinate

The whole point is to never make stuff up. Here's how:

**For bookings:**
```python
# Only confirm if the slot actually exists in our data
for slot in self.slots:
    if slot["service"].lower() == service.lower() and slot["day"].lower() == day.lower():
        return Response(intent="book", message=f"Confirmed: {slot['service']} on {slot['day']}...")

# If we get here, the slot doesn't exist
return Response(intent="refuse", message=f"We don't have {service} on {day}")
```

We never assert a booking unless it's literally in `clinic_data.json`.

**For prices:**
```python
for service in self.services:
    if service["name"].lower() == service_name.lower():
        return Response(..., data=service)  # Return actual price

return Response(intent="ask", message="We don't offer that service")
```

Prices come directly from the data. If it's not there, we say so.

**For lookups:**
Just return what's in the file. No guessing.

### Structured Output

Every response is JSON with the same shape:
```json
{
  "intent": "book",
  "message": "Confirmed: Hygienist on Tuesday at 09:30",
  "data": {"slot_id": "S1", "service": "Hygienist", ...}
}
```

This keeps things consistent and makes it clear what the assistant is asserting.

## What Doesn't Work / Limitations

**Time matching:** If someone says "Tuesday at 2pm" but we only have "Tuesday 09:30", we'll match Tuesday. Ideally we'd reject "Tuesday at 2pm" if that time doesn't exist.

**Ambiguous requests:** "I want an appointment" without a service—we ask for more info. But the extraction might get confused with messy phrasing.

**No user tracking:** We return all bookings. Real system would need name/phone/email to look up *your* bookings specifically.

**Date handling:** "Next Thursday" → we just see "Thursday". Can't distinguish this week vs next week.

**Case sensitivity:** "check-up" vs "Check-up"—I lowercase everything to match, but typos like "chekup" would fail.

## If We Had More Time

1. **Fuzzy matching**: `difflib.get_close_matches()` for service name typos
2. **Better date parsing**: Parse "next Thursday" properly with real dates
3. **User auth**: Phone number or email to look up *their* bookings
4. **Clarifying questions**: "Which time—9:30 or 2pm?" when ambiguous
5. **Logging**: Track refusals by type (service not found, slot not found, out of scope)
6. **Conversation memory**: "the Monday one" refers back to earlier messages

## Testing

```bash
python test_grounding.py    # Tests the grounding logic (no API needed)
python demo.py              # Show it working on examples
```

The key tests verify:
- ✓ We refuse non-existent slots
- ✓ We refuse non-existent services
- ✓ We don't invent prices
- ✓ We return real bookings from the data

## Why This Design

The brief said: *"An assistant that confidently invents an answer is worse than one that admits it does not know."*

So I built it backwards: start with the data, only answer from what's there. If the user asks for something not in the data, say so clearly. This is harder than just letting the LLM ramble, but it's the right thing.

The scoring is 60% reasoning, 40% code. The assistant that correctly refuses and explains why matters more than feature count.
