# Model routing

Use one router per task and trust boundary. There is no automatic discovery
of providers, environment variables or credentials. The order explicitly
authorizes every listed adapter to receive the same input on failover.
Keep a local-only route separate from remote routes.

```python
from sonicprobe.libs.ai import Router
from sonicprobe.libs.ai_providers import DEFAULT_MAX_OUTPUT_TOKENS, provider

def make_router(config, key_reader):
    adapters = {
        item["id"]: provider(item["provider"], item["model"],
                             lambda i=item: key_reader(i["id"]),
                             max_output_tokens=item.get("max_output_tokens",
                                                        DEFAULT_MAX_OUTPUT_TOKENS))
        for item in config["models"]
    }
    return Router(adapters, config.get("order", []), timeout=10, pause=300)

# result = router.run(prompt, budget=25)
# result.source, result.attempted, result.value
```

Give each model a unique ID. Supply a callable returning the key at call time.
Use the current provider model identifier for the requested capability.
Text adapters use OpenAI Responses, Anthropic Messages and Google Gemini
generateContent (`openai`, `anthropic`, `gemini`). Set `speech=True` for a
separate OpenAI transcription or Gemini audio adapter accepting Ogg bytes.
Use a maintained Python and TLS stack for remote calls. Fixed HTTPS endpoints,
no redirects, 8 MiB audio or 8 million text characters, 1 MiB response limit.
Ogg input must start with OggS. The provider validates the media itself.

## Output budgets and failures

Set `max_output_tokens` per adapter to a positive integer, for example 8192.
The default stays at 2048 for compatibility. Choose a value supported by the
model. Reasoning can consume part of the budget before visible text appears.
The adapter sends the limit as OpenAI Responses `max_output_tokens`,
Anthropic Messages `max_tokens` or Gemini `generationConfig.maxOutputTokens`.
The separate OpenAI audio transcription endpoint has no such parameter.
The byte limit and time budget remain independent.

Catch `AIError` from `sonicprobe.libs.ai` for model and routing failures, or
import `Rejected`, `Truncated`, `Unavailable`, `InvalidAnswer` and `Exhausted`
from the same module. The old `ai_providers.Rejected` import is an alias.
Configuration and input errors still raise `ValueError`. Exceptions from
custom callbacks propagate unless explicitly classified.

A direct call raises `Truncated` when the provider reports the output limit.
The router discards the partial answer and tries the next authorized model
without pausing the first. No further candidate means `Exhausted`.
Filters, refusals and unspecified incomplete answers stop routing.

Existing adapters can implement `adapter(payload, timeout_seconds)`. Honor the
deadline, avoid mutations and raise `Unavailable` only for transient failures.
Each of up to 16 candidates is tried once. Timeout defaults to 15 seconds per
attempt, budget to 60 seconds overall. A synchronous router cannot interrupt a
custom function that ignores its timeout. Late replies are discarded.
A pause of zero disables cooldowns. Cooldowns are per instance and model ID.
`Exhausted` reports attempted IDs if no provider succeeds or time runs out.
Refusals, invalid credentials, malformed responses and application exceptions
stop the chain. The optional pure `validate` function returns a domain value
or explicitly raises `InvalidAnswer` to try another model without a cooldown.

A timeout can still incur charges. Keep permission checks, confirmation,
persistence, side effects and delivery outside model calls and validators.
Never use this router to retry an action. Provider responses are untrusted.
