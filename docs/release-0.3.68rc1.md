# Sonicprobe 0.3.68rc1

This candidate introduces optional model routing for text and speech.
Applications explicitly choose a model order and provide credentials.
An empty order makes no requests. Existing services do not enable AI
automatically.

- Set `max_output_tokens` on each text adapter or Gemini audio adapter.
  The default is 2048. Reasoning models may need a higher budget.
- A provider-reported output token limit discards partial text and tries
  the next authorized model. Refusals and filtering still stop the chain.
- Import all routing exceptions from `sonicprobe.libs.ai`, including
  `AIError` and `Rejected`. The adapter import of `Rejected` remains valid.

See the [routing guide](ai-routing.md) for provider options, deadlines,
cooldowns and the data shared with each selected model.
