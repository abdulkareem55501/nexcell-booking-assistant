# NexCell Dental Clinic Booking Assistant

A grounded, structured-output conversational assistant that prioritizes **not making things up** over feature richness.

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set environment variable:**
   ```bash
   export ANTHROPIC_API_KEY="your-key-here"  # macOS/Linux
   # or
   set ANTHROPIC_API_KEY=your-key-here       # Windows
   ```

3. **Run:**
   ```bash
   python main.py
   ```

4. **Run tests:**
   ```bash
   pytest test_assistant.py -v
   ```

---

## Design & Reasoning

### 1. Intent Classification

**Approach:** LLM classification constrained to exactly 4 categories.

**Why this design:**
- The LLM understands semantic nuance (vague phrasing, implied intent) better than rigid rules
- Constraining output to `{BOOK, CHECK, ASK, REFUSE}` prevents the model from inventing new categories
- We validate strictly: only these 4 intents are accepted; anything else falls through

**Code safety:**
```python
intent_map = {
    "BOOK": Intent.BOOK,
    "CHECK": Intent.CHECK,
    "ASK": Intent.ASK,
    "REFUSE": Intent.REFUSE
}
return intent_map.get(classification, Intent.REFUSE)  # Default to refuse
```

The fallback is `REFUSE`, not fabrication. Better to ask than guess wrong.

---

### 2. Structured Output

**Enforcement:** Pydantic schemas + JSON serialization.

Every response is wrapped in `AssistantResponse`:
```python
class AssistantResponse(BaseModel):
    intent: Intent          # Enforced enum
    data: dict             # Structured payload
    message: str           # Human message
```

Specific intent responses (BookingResponse, CheckResponse, AskResponse, RefuseResponse) validate shape at type level. Pydantic validates on instantiation — if we construct one with wrong types, it fails loudly.

All output is JSON, never free-text blobs. This forces discipline: we can't accidentally drift into narrative.

---

### 3. Grounding: No Hallucination

The core safeguard — every claim is verified against clinic_data.json.

**Pattern: Lookup-before-assert**

#### Book Intent
```python
# Only confirm if slot actually exists in our data
matching_slots = [
    slot for slot in self.clinic_data["available_slots"]
    if slot["service"].lower() == service_key 
    and slot["day"].lower() == day_key
]

if not matching_slots:
    return AssistantResponse(
        intent=Intent.REFUSE,
        message=f"We don't have {service} on {day}"
    )
```

Slots are confirmed only if they exist in `available_slots`. We never assert "Tuesday morning Filling available" when the data says "Thursday 14:00 Filling only".

#### Ask Intent
```python
matching = [s for s in self.clinic_data["services"]
            if s["name"].lower() == service_key]

if not matching:
    return AssistantResponse(
        intent=Intent.ASK,
        message=f"We don't offer {service_name}"
    )
```

Prices come directly from the data. If a service isn't in `clinic_data.json`, we refuse — we don't estimate or guess.

#### Check Intent
```python
bookings = self.clinic_data["existing_bookings"]
# Return exactly what's on file, nothing else
```

No fabricated history. We return the raw data.

---

### 4. Graceful Refusal

Out-of-scope or unanswerable → honest response, not invention.

**When we refuse:**
- User asks for a service not in our list ("Botox")
- User asks for a slot that doesn't exist ("Monday Filling" when only Thursday exists)
- User asks something completely unrelated ("weather", "stock prices")
- User's request is too vague to match against our data

**Message pattern:**
```
"We don't offer {what they asked for}. Our services are: {what we actually have}"
```

Clear, honest, and redirects to what we *can* help with. No "sorry I can't help" — we tell them what *we can* do.

---

### 5. Command-Line Interface

Simple loop: read input → classify → handle → output JSON → repeat.

```bash
You: Can I see the hygienist on Tuesday?
Assistant:
{
  "intent": "book",
  "data": {
    "slot_id": "S1",
    "service": "Hygienist",
    "day": "Tuesday",
    "time": "09:30",
    "booking_ref": "B101"
  },
  "message": "Confirmed: Hygienist on Tuesday at 09:30"
}
```

---

## What Still Breaks or Is Unhandled

**Ambiguity in requests:** "Can I see someone on Tuesday?" doesn't specify *which* service. We ask for clarification, but the LLM might misinterpret the extracted service name.

- *Risk:* "I want a check-up" → LLM extracts "Checkup" or "CheckUp" instead of "Check-up" (exact match fails)
- *Mitigation:* Case-insensitive matching helps, but fuzzy matching would be better (future: edit distance)

**Time handling:** We accept "Tuesday morning" but extract it as just "Tuesday". Time resolution is slot-based, not granular.

- *Risk:* User says "Tuesday 2pm" but we only have "Tuesday 09:30" → we confirm the 09:30 (wrong one!)
- *Mitigation:* This is a partial match — ideally we'd reject if a specific time is requested but doesn't exist

**Relative dates:** "Can I book next Thursday?" — our data has day names, not dates. We ignore "next".

- *Risk:* User books "Thursday Filling" not knowing if that's this week or next
- *Mitigation:* Would need date context in clinic_data

**Existing bookings lookup:** We have one hard-coded booking (B100). Real system needs user identification (phone, email, name). We look up everyone's bookings.

- *Risk:* Privacy — anyone can see anyone's bookings
- *Mitigation:* In production, add authentication; match by name/phone/email

**Multiple matching slots:** If two "Hygienist Tuesday" slots exist, we pick the first. No choice offered.

- *Mitigation:* For production, offer multiple options or ask the user to specify

---

## If You Had a Week

### Priority 1: Proper grounding
- **Fuzzy service name matching:** Use `difflib.get_close_matches()` for "Check up" → "Check-up"
- **Date/time handling:** Parse dates properly; reject if user specifies time that doesn't exist
- **Booking system:** Add user identification so we can:
  - Verify the person making the booking
  - Look up only *their* existing bookings
  - Prevent double-booking same user

### Priority 2: Handling ambiguity
- **Clarifying questions:** When "Tuesday" is ambiguous (2+ slots), ask which time
- **Service confirmation:** Extract and confirm service before confirming slot
- **Context memory:** Keep conversation history so "the Monday one" refers back to previous message

### Priority 3: Better refusal
- **Spell-check:** Did they misspell "Filling"? ("Filla", "Fill-in")? Suggest the right one
- **Partial data:** "Do you have anything Wednesday?" — list all Wednesday slots
- **Scope boundaries:** More nuanced refusal — don't just say "out of scope", guide them

### Priority 4: Testing & observability
- **Property-based tests:** Generate random clinic data; assert booking/refusal logic holds
- **Logging:** Track why we refused each request (service not found, slot not found, unrelated)
- **Metrics:** Refusal rate, average clarifying questions per booking

### Priority 5: Productionizing
- **Structured logging:** JSON logs with user_input, intent, action, grounding_status
- **Monitoring:** Alert on high refusal rate (maybe data is stale?)
- **Versioning:** Pydantic schema versioning so old clients still work
- **Rate limiting:** Prevent spam bookings
- **Audit trail:** Who booked what, when, from which message

---

## Key Design Principle

**Grounding > Features.** We'd rather refuse 10 valid requests than confirm 1 invalid one.

Every response is grounded to clinic_data.json. If the data doesn't support it, we say so. If the user's request is ambiguous, we ask. If they ask for something we don't offer, we tell them exactly what we do offer.

This is the entire score.
