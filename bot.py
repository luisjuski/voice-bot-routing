"""Voice bot that identifies a contract and routes the call to the right team.

Audio path: microphone -> speech to text -> language model -> text to speech -> speaker

Run with:  uv run bot.py
Then open: http://localhost:7860/client
"""

import os

from dotenv import load_dotenv
from loguru import logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.groq.llm import GroqLLMService
from pipecat.services.groq.stt import GroqSTTService
from pipecat.services.kokoro.tts import KokoroTTSService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.transports.base_transport import BaseTransport
from pipecat.workers.runner import WorkerRunner

from routing import Call

load_dotenv(override=True)

GROQ_URL = os.getenv("GROQ_BASE_URL") or "https://api.groq.com/openai/v1"

INSTRUCTIONS = """
You answer phone calls for a fictional finance company. Your job is to find out
who is calling and what they need, then transfer them to the right team.

Everything you write is spoken aloud: use short, plain sentences, no lists and
no symbols. Ask one question at a time.

1. Ask for the contract number and call identify_contract with the caller's words.
2. Ask how you can help. Decide the intent from what the caller means, not from
   single words: "I already paid that debt" is payment_already_made, not negotiate_debt.
3. Repeat the request in a few words and ask if it is right.
4. Call route_call. Set caller_confirmed to true only after the caller said yes.

Follow the "next" field when a tool returns one. When the status is "transfer",
tell the caller which team will help and say goodbye. Never invent contract data,
amounts or due dates: the team they reach will handle those.
"""


async def identify_contract(params: FunctionCallParams, spoken_number: str):
    """Look up the caller's contract.

    Args:
        spoken_number: The contract number exactly as the caller said it.
    """
    result = params.app_resources.identify(spoken_number)
    logger.info(f"identify_contract({spoken_number!r}) -> {result}")
    await params.result_callback(result)


async def route_call(params: FunctionCallParams, intent: str, caller_confirmed: bool):
    """Transfer the call to the team that handles the caller's request.

    Args:
        intent: One of negotiate_debt, payment_already_made, dispute_charge,
            cancel_contract, general_question, or unclear.
        caller_confirmed: True only if the caller said yes to your summary.
    """
    result = params.app_resources.route(intent, caller_confirmed)
    logger.info(f"route_call({intent!r}, confirmed={caller_confirmed}) -> {result}")
    await params.result_callback(result)


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments) -> None:
    api_key = os.environ["GROQ_API_KEY"]

    stt = GroqSTTService(api_key=api_key, base_url=GROQ_URL)
    llm = GroqLLMService(
        api_key=api_key,
        base_url=GROQ_URL,
        settings=GroqLLMService.Settings(
            system_instruction=INSTRUCTIONS,
            reasoning_effort="low",  # less thinking, faster answer
        ),
    )
    # Runs on this computer: no key and no usage limit
    tts = KokoroTTSService(settings=KokoroTTSService.Settings(voice="af_heart"))

    context = LLMContext(tools=[identify_contract, route_call])
    # The user side also decides when the caller started and finished speaking
    user, assistant = LLMContextAggregatorPair(context)

    pipeline = Pipeline(
        [transport.input(), stt, user, llm, tts, transport.output(), assistant]
    )

    latency = UserBotLatencyObserver()
    worker = PipelineWorker(pipeline, observers=[latency], app_resources=Call())
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    @latency.event_handler("on_latency_breakdown")
    async def on_latency_breakdown(observer, breakdown):
        for line in breakdown.turn_contribution_lines():
            logger.info(f"latency | {line}")

    @worker.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi):
        context.add_message(
            {"role": "developer", "content": "Greet the caller and ask for the contract number."}
        )
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await runner.cancel()

    await runner.run()


async def bot(runner_args: RunnerArguments):
    """Called by the Pipecat runner once per call."""
    await run_bot(await create_transport(runner_args), runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")
    main()
