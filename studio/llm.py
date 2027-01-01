"""Claude calls: one for web research, one for structured answers."""
import base64
import threading

import anthropic
import pydantic

MODEL, FAST = "claude-opus-5-6", "claude-haiku-5-5"    # FAST reads and answers comments, where speed matters more than depth
PRICE = {MODEL: (4, 20), FAST: (.1, .5)}    # dollars per million tokens in and out
BETA = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}


class AgentError(RuntimeError):
    pass


class LLM:
    def __init__(self, client=None):
        self.client = client or anthropic.Anthropic()
        self.spent, self._lock = 0.0, threading.Lock()

    def _count(self, usage, model=MODEL):
        """Approximate spend at list price, plus $0.01 per search."""
        n = lambda o, k: getattr(o, k, 0) or 0
        into, out = PRICE[model]
        cost = (n(usage, "input_tokens") * into + n(usage, "cache_creation_input_tokens") * into * 1.25
                + n(usage, "cache_read_input_tokens") * into * .05 + n(usage, "output_tokens") * out) / 1e6
        with self._lock:
            self.spent += cost + n(getattr(usage, "server_tool_use", None), "web_search_requests") * .01

    def ask(self, system, prompt, schema, images=(), effort="medium", model=MODEL):
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.b64encode(i).decode()}}
            for i in images
        ] + [{"type": "text", "text": prompt}]
        for attempt in range(2):
            try:
                r = self.client.beta.messages.parse(
                    model=model, max_tokens=16000, system=system,
                    output_config={"effort": effort}, output_format=schema,
                    messages=[{"role": "user", "content": content}], **(BETA if model == MODEL else {}))    # the fast model has no fallback
            except pydantic.ValidationError:
                continue
            self._count(r.usage, model)
            if r.stop_reason == "end_turn" and r.parsed_output is not None:
                return r.parsed_output
            if r.stop_reason == "refusal":
                raise AgentError("the model declined this request")
        raise AgentError("no valid answer after two tries")

    def research(self, system, prompt, searches=8):
        """Return (notes, urls actually returned by web search)."""
        messages = [{"role": "user", "content": prompt}]
        urls, texts, container = [], [], None
        for _ in range(6):
            extra = {"container": container} if container else {}
            r = self.client.beta.messages.create(
                model=MODEL, max_tokens=16000, system=system, messages=messages,
                output_config={"effort": "medium"},
                tools=[{"type": "web_search_20260318", "name": "web_search", "max_uses": searches}],
                **BETA, **extra)
            self._count(r.usage)
            for b in r.content:
                if b.type == "text":
                    texts.append(b.text)
                elif b.type == "web_search_tool_result" and isinstance(b.content, list):
                    urls += [x.url for x in b.content]
            if r.stop_reason != "pause_turn":
                break
            container = r.container.id if getattr(r, "container", None) else container
            messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason != "end_turn":
            raise AgentError(f"research stopped early: {r.stop_reason}")
        return "\n".join(texts), list(dict.fromkeys(urls))
