# Voice bot: contract lookup and call routing

[![tests](https://github.com/luisjuski/voice-bot-routing/actions/workflows/tests.yml/badge.svg)](https://github.com/luisjuski/voice-bot-routing/actions/workflows/tests.yml)

A voice bot that answers a call, identifies the customer's contract, works out what the
customer needs and announces the right team for the transfer. Built with Python and
[Pipecat](https://github.com/pipecat-ai/pipecat). All companies, customers and contracts
are fictional.





https://github.com/user-attachments/assets/46a5b859-4fbb-4764-854a-5abea369fb34




```mermaid
flowchart LR
    A[Caller] -->|WebRTC audio| B[Whisper<br/>speech to text]
    B --> C[LLM<br/>understands the request]
    C -->|tool calls| D[routing.py<br/>contracts and rules]
    D --> C
    C --> E[Kokoro<br/>text to speech]
    E -->|WebRTC audio| A
```

## The problem

In a voice bot, a small recognition error can become a wrong transfer. This project
handles that in three places:

| Risk | What the bot does |
|---|---|
| The same number is said in many ways | Reads "1001", "one zero zero one" and "one double oh one" as the same contract |
| The intent is misread | Repeats the request and transfers only after the caller confirms |
| The bot gets stuck | Sends the call to a person after two failed attempts |

## Design choice

The language model understands the caller. Plain Python decides where the call goes.
The model can ask for a transfer, but `routing.py` refuses it when the contract is
missing or the caller has not confirmed. The rules are predictable and can be tested
without audio, a network or an API key.

## Example

```
Bot:    Can you tell me your contract number?
Caller: One zero zero one.
Bot:    Thank you, Anna. How can I help?
Caller: I already paid that debt.
Bot:    You already made the payment, is that right?
Caller: Yes.
Bot:    Our payments team will help you. Goodbye.
```

The wording changes from call to call because a language model writes it.

## Run it

You need [uv](https://docs.astral.sh/uv/) and a free [Groq key](https://console.groq.com/keys).

1. Copy `.env.example` to `.env` and add the key.
2. Run `uv run bot.py`.
3. Open http://localhost:7860/client, connect, and allow the microphone.

The first call downloads the voice model (about 350 MB). Try contract 1001, 1002 or 1003.

Run the tests with `uv run pytest`. During a call, the console shows how long each step
of the answer took, in the lines that start with `latency`.

## Files

| File | Content |
|---|---|
| `bot.py` | Audio pipeline, instructions for the model and the two tools it can call |
| `routing.py` | Contract lookup and routing rules |
| `tests/` | Tests for the rules |

## Limitations

- The transfer is only announced; no real call is moved yet.
- A contract number alone does not prove who is calling. A real system needs an identity check.
- Audio goes through a browser, not a phone line.

## Next steps

- [ ] Answer real SIP calls through Asterisk and transfer them to an extension
- [ ] Test intent recognition with recorded phrases
- [ ] Tune interruptions and end-of-speech detection
- [ ] Measure response time with several calls at once

## Author

Luis Henrique Juski, VoIP engineer and tech lead · [LinkedIn](https://www.linkedin.com/in/lhjuski)

Released under the [MIT license](LICENSE).
