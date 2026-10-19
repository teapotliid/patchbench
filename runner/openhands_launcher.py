"""Root-immutable OpenHands launcher; never contains a provider credential."""

import json
import os
from pathlib import Path
import sys


def selected_model():
    model = os.environ["LLM_MODEL"]
    if model == "openai/gemini-3.8-flash":
        # This relay's qualified tool protocol has no reasoning-content field.
        # Keep its provider defaults; do not register DeepSeek/GLM serializers.
        return model
    if model not in {
        "deepseek/deepseek-v4-pro",
        "deepseek/deepseek-flash",
        "openai/glm-5.3",
        "openai/MiniMax-M3",
        "openai/grok-4.6",
    }:
        raise ValueError("Unsupported OpenHands model")
    from openhands.sdk.llm.utils import model_features

    # SDK 1.22.1 knows the old v4-flash ID, but not the official flash ID.
    # Register only its reasoning serializer capability in this process. Never
    # rewrite the requested model to Pro or edit the installed SDK/BenchFlow.
    # MiniMax relay also emits reasoning_content across tool-call turns.
    if (
        model
        in {
            "deepseek/deepseek-flash",
            "openai/glm-5.3",
            "openai/MiniMax-M3",
            "openai/grok-4.6",
        }
        and model not in model_features.SEND_REASONING_CONTENT_MODELS
    ):
        model_features.SEND_REASONING_CONTENT_MODELS.append(model)
    if not model_features.get_features(model).send_reasoning_content:
        raise RuntimeError("Selected model reasoning replay must be enabled")
    return model


def install_task_tracker_completion():
    from openhands.tools.task_tracker.definition import TaskTrackerObservation
    from openhands_cli.acp_impl.events.shared_event_handler import SharedEventHandler

    original = SharedEventHandler.handle_observation
    if getattr(original, "_bench_task_tracker_completion", False):
        return

    async def handle_observation(self, ctx, event):
        await original(self, ctx, event)
        # Pinned CLI emits a plan update then returns without closing the tool
        # call. Close ONLY a real TaskTracker observation, never pending tools
        # inferred from end_turn or candidate-written output.
        if isinstance(event.observation, TaskTrackerObservation):
            await self.send_tool_progress(
                ctx,
                tool_call_id=event.tool_call_id,
                status=(
                    "failed"
                    if getattr(event.observation, "is_error", False)
                    else "completed"
                ),
                text=None,
                raw_output=event.model_dump(),
            )

    handle_observation._bench_task_tracker_completion = True
    SharedEventHandler.handle_observation = handle_observation


def configure():
    from importlib.metadata import version

    if (
        version("openhands") != "1.16.0"
        or version("openhands-sdk") != "1.22.1"
        or version("openhands-tools") != "1.22.1"
    ):
        raise RuntimeError("OpenHands version mismatch")
    from openhands.sdk import LLM, Agent
    from openhands.sdk.tool import Tool
    from openhands.tools.file_editor import FileEditorTool
    from openhands.tools.terminal import TerminalTool
    from openhands.tools.task_tracker import TaskTrackerTool
    import openhands_cli.stores.agent_store as store

    model = selected_model()
    install_task_tracker_completion()
    effort = os.environ["V16_DEEPSEEK_EFFORT"]
    if model in {
        "openai/glm-5.3",
        "openai/gemini-3.8-flash",
        "openai/MiniMax-M3",
        "openai/grok-4.6",
    }:
        if effort:
            raise ValueError(
                "Relay uses provider-default effort; no cross-provider effort mapping"
            )
        effort = None
    elif effort not in {"low", "high"}:
        raise ValueError("Unsupported effort")

    # Match the benchmark single-agent scope: native terminal/editor/tracker,
    # no browser, external MCP or unqualified subagent model clients.
    def tools(*_args, **_kwargs):
        return [
            Tool(
                name=TerminalTool.name,
                params={
                    "terminal_type": "subprocess",
                    "shell_path": "/opt/benchflow/openhands-profile/shell.sh",
                },
            ),
            Tool(name=FileEditorTool.name),
            Tool(name=TaskTrackerTool.name),
        ]

    store.get_default_cli_tools = tools
    # Keep the benchmark's bundled/local skills. Do not download an unrelated,
    # mutable public skill repository during the captured candidate episode.
    original_context = store.AgentContext

    def local_context(*args, **kwargs):
        kwargs["load_public_skills"] = False
        return original_context(*args, **kwargs)

    store.AgentContext = local_context
    extra_body = (
        {}
        if model in {"openai/gemini-3.8-flash", "openai/MiniMax-M3", "openai/grok-4.6"}
        else {"thinking": {"type": "enabled"}}
    )
    if effort is not None:
        extra_body["reasoning_effort"] = effort
    llm = LLM(
        model=model,
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ["LLM_BASE_URL"],
        usage_id="agent",
        stream=True,
        temperature=None,
        top_p=None,
        reasoning_effort=effort,
        max_output_tokens=32768,
        litellm_extra_body=extra_body,
    )
    agent = Agent(llm=llm, tools=tools(), system_prompt_kwargs={"cli_mode": True})
    settings = Path(os.environ["OPENHANDS_PERSISTENCE_DIR"]) / "agent_settings.json"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(agent.model_dump_json(context={"expose_secrets": True}))
    settings.chmod(0o600)
    (settings.parent / "cli_settings.json").write_text(
        json.dumps({"critic": {"enable_critic": False}})
    )


if __name__ == "__main__":
    configure()
    if "--prepare" not in sys.argv:
        import asyncio
        import openhands_cli.acp_impl.agent.local_agent as local
        from acp import stdio_streams
        from acp.core import AgentSideConnection

        # Keep SSE at the provider boundary but use the CLI's default completed-
        # event ACP transport. Thousands of per-token notifications are neither
        # needed for syscall capture nor a substitute for completed tool events.
        conversation_factory = local.Conversation

        def conversation(*args, **kwargs):
            kwargs["token_callbacks"] = [lambda *_args, **_kwargs: None]
            return conversation_factory(*args, **kwargs)

        local.Conversation = conversation

        async def serve():
            reader, writer = await stdio_streams()
            agents = []

            def create(conn):
                agent = local.LocalOpenHandsACPAgent(
                    conn, "always-approve", streaming_enabled=False
                )
                agents.append(agent)
                return agent

            # The upstream CLI waits on an unset Event after stdio EOF. Instead
            # await the same ACP connection's receive loop, then close actual
            # conversations/terminals so a normal BenchFlow disconnect exits 0.
            connection = AgentSideConnection(create, writer, reader, listening=False)
            try:
                await connection.listen()
            finally:
                await connection.close()
                for agent in agents:
                    for session in agent._active_sessions.values():
                        await asyncio.to_thread(session.close)

        asyncio.run(serve())
