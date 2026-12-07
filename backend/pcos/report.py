"""Cited report: a grounded template (default, offline) or an LLM writer (opt-in via PCOS_REPORT_BACKEND).

Backends
- "template"  (default) deterministic, fully offline, every claim tied to a retrieved source.
- "agent-sdk" Claude Agent SDK, using the local Claude Code login. Local use only.
- "api"       Anthropic API, needs ANTHROPIC_API_KEY. Use this if the app is hosted for other people.
An LLM report with fewer than MIN_CITATIONS valid [S#] citations is replaced by the template.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import AsyncIterator

from .rules import DOMAIN_PLAIN, DOMAIN_TAG, MECH_PREF, NEXT_STEP, NEXT_STEP_PLAIN, STEP_PREF, WHY_PLAIN

MIN_CITATIONS = 3
AUDIENCES = ("clinician", "patient")


def backend_name() -> str:
    b = os.environ.get("PCOS_REPORT_BACKEND", "template").strip().lower()
    return b if b in ("template", "agent-sdk", "api") else "template"


# ------------------------------------------------------------------ template
def _pick(ctx, tag, pref):
    for pid in pref:
        for i, d in enumerate(ctx):
            if d["id"] == pid: return i
    return next((i for i, d in enumerate(ctx) if d["tag"] == tag), None)


def _cite(ctx, tag, pref=()):
    i = _pick(ctx, tag, pref)
    return f" [S{i + 1}]" if i is not None else ""


def _first_sentence(text: str) -> str:
    return text.split(". ")[0].rstrip(".") + "."


def template_report(S: dict, audience: str = "clinician") -> str:
    ctx = S["sources"]
    R = S["rotterdam"]
    tags = list(dict.fromkeys([DOMAIN_TAG[d["domain"]] for d in S["key_drivers"]] + ["differential", "metabolic"]))
    if audience == "patient":
        lead = {"high": "shows a high likelihood of PCOS", "elevated": "shows a raised likelihood of PCOS",
                "borderline": "is borderline", "low": "shows a low likelihood of PCOS"}[S["band"]]
        L = [f"## What this means",
             f"Based on the information you entered, the model {lead}. This is a screening estimate, not a diagnosis; "
             f"a doctor diagnoses PCOS by finding two of three features and ruling out other causes.{_cite(ctx, 'diagnosis', ['dx1'])}",
             "", "## What is driving it"]
        for d in S["key_drivers"]:
            tag = DOMAIN_TAG[d["domain"]]
            why = f" {WHY_PLAIN[tag]}{_cite(ctx, tag, MECH_PREF.get(tag, []))}" if tag in WHY_PLAIN else ""
            L.append(f"- **{DOMAIN_PLAIN[d['domain']]}** ({d['share']:.0%} of what raised the estimate).{why}")
        if not S["key_drivers"]:
            L.append("- Nothing you entered raised the estimate noticeably.")
        L += ["", "## Questions to bring to your doctor"]
        L += [f"- {NEXT_STEP_PLAIN[t]}{_cite(ctx, t, STEP_PREF.get(t, []))}" for t in tags if t in NEXT_STEP_PLAIN]
        L += ["", "_This tool supports a conversation with a doctor. It cannot diagnose or rule out PCOS._"]
        return "\n".join(L)

    L = ["## Risk summary",
         f"Model-estimated PCOS risk is **{S['band_label'].lower()}** (probability {S['probability']:.0%}, screening threshold "
         f"{S['threshold']:.2f}, {S['tier_label'].lower()} model). Diagnosis still requires two of three Rotterdam features with "
         f"mimics excluded.{_cite(ctx, 'diagnosis', ['dx1'])}",
         f"Rotterdam-style proxy: hyperandrogenism {'yes' if R['hyperandrogenism'] else 'no'}, ovulatory dysfunction "
         f"{'yes' if R['ovulatory_dysfunction'] else 'no'}, polycystic morphology "
         f"{('yes' if R['pcom'] else 'no') if R['pcom_assessed'] else 'not assessed'} → {R['criteria_met']}/3"
         f"{', phenotype ' + R['phenotype'] if R['phenotype'] else ''}.{_cite(ctx, 'phenotype', ['ph1'])}",
         "", "## Root-cause analysis"]
    for d in S["key_drivers"]:
        fs = [f"{f['feature']} = {f['value']}" for f in S["top_features"] if f["domain"] == d["domain"] and f["contribution"] > 0][:3]
        tag = DOMAIN_TAG[d["domain"]]; i = _pick(ctx, tag, MECH_PREF.get(tag, []))
        mech = f" {_first_sentence(ctx[i]['text'])} [S{i + 1}]" if i is not None else ""
        L.append(f"- **{d['domain']}** ({d['share']:.0%} of risk-raising signal){': ' + ', '.join(fs) if fs else ''}.{mech}")
    if not S["key_drivers"]:
        L.append("- No domain raised the estimate materially.")
    L += ["", "## Recommended next assessments"]
    L += [f"- {NEXT_STEP[t]}{_cite(ctx, t, STEP_PREF.get(t, []))}" for t in tags if t in NEXT_STEP]
    L += ["", "_Decision support only. Drivers are model attributions (SHAP), not established causes._"]
    return "\n".join(L)


# ------------------------------------------------------------------ LLM prompts
SYSTEM = {
    "clinician": ("You are a careful clinical decision-support writer for PCOS screening. You explain a machine-learning risk estimate "
                  "and its drivers to a clinician. Rules: (1) Use ONLY the patient summary and the numbered sources. (2) End every factual "
                  "sentence with its source number in square brackets, e.g. 'Hyperinsulinaemia increases ovarian androgen production [S2].' "
                  "(3) Never state that the patient has PCOS or meets the Rotterdam criteria; say the model estimates a risk. (4) Do not invent "
                  "values. Do not give drug names or doses. (5) Under 300 words. Use markdown: '## ' headings and '- ' bullets only."),
    "patient": ("You explain a PCOS screening result to the person who entered their own information. Write warmly and plainly, at a "
                "reading age of about 12, in the second person. Rules: (1) Use ONLY the summary and the numbered sources. (2) End every "
                "factual sentence with its source number in square brackets, e.g. '... [S2].' (3) Never say they have or do not have PCOS; "
                "say this is a screening estimate and a doctor makes the diagnosis. (4) No drug names or doses. No model jargon such as SHAP, "
                "AUC or threshold. (5) Under 250 words. Use markdown: '## ' headings and '- ' bullets only."),
}
SECTIONS = {
    "clinician": "Write these sections: ## Risk summary, ## Root-cause analysis (top driver domains, the patient values behind each, and "
                 "the physiological mechanism), ## Recommended next assessments, ## Lifestyle (only if relevant). End with a one-line caveat in italics.",
    "patient": "Write these sections: ## What this means, ## What is driving it, ## Questions to bring to your doctor. End with a one-line "
               "reminder in italics that this is not a diagnosis.",
}


def build_prompt(S: dict, audience: str) -> str:
    src = "\n".join(f"[S{i + 1}] {d['title']}: {d['text']}" for i, d in enumerate(S["sources"]))
    summ = {k: S[k] for k in ("probability", "band", "tier_label", "rotterdam", "phenotype", "similar_pcos", "imputed")}
    summ["threshold"] = S["threshold"]
    summ["driver_domains"] = [{"domain": d["domain"], "share": round(d["share"], 2)} for d in S["key_drivers"]]
    summ["top_features"] = [{k: f[k] for k in ("feature", "value", "domain", "contribution")} for f in S["top_features"][:8]]
    summ["flags"] = [f["text"] for f in S["flags"]]
    return f"PATIENT SUMMARY (JSON):\n{json.dumps(summ, default=str)}\n\nSOURCES:\n{src}\n\n{SECTIONS[audience]}"


def valid_citations(text: str, n_ctx: int) -> int:
    return sum(1 <= int(c) <= n_ctx for c in re.findall(r"\[S(\d+)\]", text))


async def _agent_sdk_stream(system: str, prompt: str) -> AsyncIterator[str]:
    from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, StreamEvent, TextBlock, query

    opts = ClaudeAgentOptions(system_prompt=system, tools=[], allowed_tools=[], setting_sources=[], strict_mcp_config=True,
                              max_turns=1, include_partial_messages=True, model=os.environ.get("PCOS_REPORT_MODEL") or None)
    streamed = False
    async for msg in query(prompt=prompt, options=opts):
        if isinstance(msg, StreamEvent):
            ev = msg.event
            if ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                streamed = True
                yield ev["delta"]["text"]
        elif isinstance(msg, AssistantMessage) and not streamed:
            for block in msg.content:
                if isinstance(block, TextBlock): yield block.text


async def _api_stream(system: str, prompt: str) -> AsyncIterator[str]:
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic()
    async with client.messages.stream(model=os.environ.get("PCOS_REPORT_MODEL") or "claude-opus-5-5", max_tokens=4000,
                                      system=system, messages=[{"role": "user", "content": prompt}],
                                      output_config={"effort": "low"}) as stream:
        async for text in stream.text_stream:
            yield text


async def stream_report(S: dict, audience: str) -> AsyncIterator[dict]:
    """Yields {"type": "delta"|"replace"|"done", ...} events."""
    backend = backend_name()
    if backend == "template":
        yield {"type": "replace", "text": template_report(S, audience)}
        yield {"type": "done", "generator": "template"}
        return
    gen = _agent_sdk_stream if backend == "agent-sdk" else _api_stream
    body, reason = "", None
    try:
        async for chunk in gen(SYSTEM[audience], build_prompt(S, audience)):
            body += chunk
            yield {"type": "delta", "text": chunk}
    except Exception as e:  # any backend failure falls back to the grounded template
        reason = f"{backend} failed: {type(e).__name__}"
    if reason is None and valid_citations(body, len(S["sources"])) < MIN_CITATIONS:
        reason = "too few citations"
    if reason:
        yield {"type": "replace", "text": template_report(S, audience)}
        yield {"type": "done", "generator": "template", "fallback_reason": reason}
    else:
        yield {"type": "done", "generator": backend}
