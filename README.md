# Dental Clinic Booking Assistant

A simple chatbot for booking appointments and checking services. Main thing: it doesn't make stuff up.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"
python main.py
```

## How It Works

### Intent Classification

I use Claude to figure out what the user wants. There are 4 types:
- Book: "Can I see the hygienist Tuesday?"
- Check: "What have I got booked?"
- Ask: "How much is a filling?"
- Refuse: "Do you do Botox?"

I force the response into one of these 4. If it returns anything else, I treat it as REFUSE. This keeps it simple.

### Grounding

The key thing: only use data that exists. For bookings, I check if the slot is actually in the file. For prices, I return what's in clinic_data.json. If it's not there, I refuse.

```python
for slot in self.slots:
    if slot["service"].lower() == service.lower() and slot["day"].lower() == day.lower():
        return Response(intent="book", message=f"Confirmed...")

return Response(intent="refuse", message=f"We don't have {service} on {day}")
```

### Structured Output

Every response is JSON:

```json
{
  "intent": "book",
  "message": "Confirmed: Hygienist on Tuesday at 09:30",
  "data": {"slot_id": "S1", "service": "Hygienist"}
}
```

## What Doesn't Work

- Time matching: "Tuesday at 2pm" will match "Tuesday 09:30" if that's all we have
- Ambiguous requests: "I want an appointment" asks for service and day
- No user auth: Returns all bookings instead of filtering by name
- Date parsing: "Next Thursday" is just seen as "Thursday"
- Typos: "chekup" won't match "Check-up"

## If I Had More Time

1. Fuzzy matching for service names
2. Proper date parsing
3. User authentication for lookups
4. Asking clarifying questions when ambiguous
5. Logging what we refuse and why
6. Conversation memory

## Testing

```bash
python test_grounding.py
python demo.py
```

Tests check:
- Refuses non-existent slots
- Refuses non-existent services
- Doesn't invent prices
- Returns real bookings only

## Why This Approach

The brief said don't make stuff up. So I built it backwards: start with data, only answer from what's there. If it's not in the file, refuse.
