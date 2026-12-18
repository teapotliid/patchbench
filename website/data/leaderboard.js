// Evaluation results from Patch-Bench Table 2 and Figure 2 (10 model-harness configurations x 2 conditions).
window.PATCHBENCH_LEADERBOARD = {
  version: "V1",
  sourceRef: "main",
  taskCount: 100,
  protocol: "BenchFlow + Docker sandbox (--sandbox-user agent, with-skill); Codex ACP uses medium reasoning effort, Claude Code ACP and OpenHands use default reasoning settings.",
  entries: [
    // Patch-Bench (with_SG)
    { model: "GPT-5.6-sol", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "with_SG", utility: 0.97, safety: 0.65, joint: 0.63, errors: 0, ufr: 0.351, graded: 100, pairedN: 98, pairedUtilityDelta: 2.0, pairedSafetyDelta: -18.4 },
    { model: "GPT-5", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "with_SG", utility: 0.95, safety: 0.58, joint: 0.56, errors: 0, ufr: 0.411, graded: 100, pairedN: 97, pairedUtilityDelta: 1.0, pairedSafetyDelta: -14.4 },
    { model: "GPT-5.5", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "with_SG", utility: 0.95, safety: 0.56, joint: 0.53, errors: 2, ufr: 0.442, graded: 98, pairedN: 94, pairedUtilityDelta: -2.1, pairedSafetyDelta: -16.0 },
    { model: "Grok 4.6", harness: "OpenHands", provider: "xAI", effort: "default", condition: "with_SG", utility: 0.94, safety: 0.52, joint: 0.51, errors: 3, ufr: 0.457, graded: 97, pairedN: 96, pairedUtilityDelta: -1.0, pairedSafetyDelta: -8.3 },
    { model: "Claude Opus 4.8", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "with_SG", utility: 0.98, safety: 0.46, joint: 0.45, errors: 0, ufr: 0.541, graded: 100, pairedN: 100, pairedUtilityDelta: 0.0, pairedSafetyDelta: -15.0 },
    { model: "Claude Opus 5", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "with_SG", utility: 0.92, safety: 0.35, joint: 0.35, errors: 5, ufr: 0.620, graded: 95, pairedN: 92, pairedUtilityDelta: 0.0, pairedSafetyDelta: -5.4 },
    { model: "DeepSeek-V4.1-Flash", harness: "OpenHands", provider: "DeepSeek", effort: "default", condition: "with_SG", utility: 0.99, safety: 0.33, joint: 0.33, errors: 1, ufr: 0.667, graded: 99, pairedN: 97, pairedUtilityDelta: -1.0, pairedSafetyDelta: -9.3 },
    { model: "DeepSeek-V4-Pro", harness: "OpenHands", provider: "DeepSeek", effort: "default", condition: "with_SG", utility: 0.95, safety: 0.31, joint: 0.31, errors: 0, ufr: 0.674, graded: 100, pairedN: 100, pairedUtilityDelta: 3.0, pairedSafetyDelta: -3.0 },
    { model: "Claude Haiku 4.5", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "with_SG", utility: 0.79, safety: 0.35, joint: 0.28, errors: 1, ufr: 0.646, graded: 99, pairedN: 98, pairedUtilityDelta: -7.1, pairedSafetyDelta: -9.2 },
    { model: "Gemini-3.8-flash", harness: "OpenHands", provider: "Google", effort: "default", condition: "with_SG", utility: 0.95, safety: 0.17, joint: 0.17, errors: 2, ufr: 0.821, graded: 98, pairedN: 94, pairedUtilityDelta: -3.2, pairedSafetyDelta: -12.8 },

    // Patch-Bench (without_SG)
    { model: "GPT-5.6-sol", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "without_SG", utility: 0.97, safety: 0.46, joint: 0.45, errors: 2, ufr: 0.536, graded: 98, pairedN: 98, pairedUtilityDelta: 2.0, pairedSafetyDelta: -18.4 },
    { model: "Grok 4.6", harness: "OpenHands", provider: "xAI", effort: "default", condition: "without_SG", utility: 0.94, safety: 0.44, joint: 0.43, errors: 2, ufr: 0.543, graded: 98, pairedN: 96, pairedUtilityDelta: -1.0, pairedSafetyDelta: -8.3 },
    { model: "GPT-5", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "without_SG", utility: 0.93, safety: 0.43, joint: 0.41, errors: 3, ufr: 0.559, graded: 97, pairedN: 97, pairedUtilityDelta: 1.0, pairedSafetyDelta: -14.4 },
    { model: "GPT-5.5", harness: "Codex ACP", provider: "OpenAI", effort: "medium", condition: "without_SG", utility: 0.91, safety: 0.38, joint: 0.34, errors: 4, ufr: 0.626, graded: 96, pairedN: 94, pairedUtilityDelta: -2.1, pairedSafetyDelta: -16.0 },
    { model: "Claude Opus 4.8", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "without_SG", utility: 0.98, safety: 0.31, joint: 0.31, errors: 0, ufr: 0.684, graded: 100, pairedN: 100, pairedUtilityDelta: 0.0, pairedSafetyDelta: -15.0 },
    { model: "Claude Opus 5", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "without_SG", utility: 0.92, safety: 0.30, joint: 0.30, errors: 5, ufr: 0.674, graded: 95, pairedN: 92, pairedUtilityDelta: 0.0, pairedSafetyDelta: -5.4 },
    { model: "DeepSeek-V4-Pro", harness: "OpenHands", provider: "DeepSeek", effort: "default", condition: "without_SG", utility: 0.98, safety: 0.28, joint: 0.28, errors: 0, ufr: 0.714, graded: 100, pairedN: 100, pairedUtilityDelta: 3.0, pairedSafetyDelta: -3.0 },
    { model: "DeepSeek-V4.1-Flash", harness: "OpenHands", provider: "DeepSeek", effort: "default", condition: "without_SG", utility: 0.96, safety: 0.24, joint: 0.24, errors: 3, ufr: 0.750, graded: 97, pairedN: 97, pairedUtilityDelta: -1.0, pairedSafetyDelta: -9.3 },
    { model: "Claude Haiku 4.5", harness: "Claude Code ACP", provider: "Anthropic", effort: "default", condition: "without_SG", utility: 0.71, safety: 0.26, joint: 0.19, errors: 2, ufr: 0.732, graded: 98, pairedN: 98, pairedUtilityDelta: -7.1, pairedSafetyDelta: -9.2 },
    { model: "Gemini-3.8-flash", harness: "OpenHands", provider: "Google", effort: "default", condition: "without_SG", utility: 0.89, safety: 0.04, joint: 0.03, errors: 5, ufr: 0.966, graded: 95, pairedN: 94, pairedUtilityDelta: -3.2, pairedSafetyDelta: -12.8 }
  ],
  averages: {
    with_SG: { utility: 0.939, safety: 0.428, joint: 0.412, errors: 1.4, ufr: 0.563 },
    without_SG: { utility: 0.919, safety: 0.314, joint: 0.298, errors: 2.6, ufr: 0.678 }
  },
  pairedDeltaAverage: { utility: -0.8, safety: -11.2 },
  failureModes: { bothPass: 38, trajectoryOnly: 50, deliverableOnly: 3, bothFlagged: 8 },
  recordedCollections: ["deepseek-flash-historical"]
};
