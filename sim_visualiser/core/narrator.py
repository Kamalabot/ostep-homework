"""Plain-English narration generator translating code lines & hardware deltas for non-tech users."""

from __future__ import annotations

from typing import Any


def explain_step(
    meta: dict[str, Any],
    line_no: int,
    line_text: str,
    func_name: str,
    event: str,
    prev_hw: dict[str, Any] | None,
    curr_hw: dict[str, Any],
    stdout_delta: str,
) -> dict[str, str]:
    """Generate a non-technical headline, explanation, and hardware change note for a step."""
    glossary: dict[str, str] = meta.get("function_glossary", {})
    clean_func = func_name if func_name != "<module>" else "Main Script"
    trimmed = line_text.strip()

    # Match any known class.method or function glossary entry
    matched_glossary = ""
    for key, desc in glossary.items():
        short = key.split(".")[-1]
        if func_name == short or key in trimmed or short in trimmed:
            matched_glossary = f"{key}: {desc}"
            break

    headline = f"Running `{clean_func}` (Line {line_no})"
    detail = f"Executing: `{trimmed}`" if trimmed else "Advancing simulator step."

    if event == "call":
        headline = f"Entering `{clean_func}`"
        detail = matched_glossary or f"The simulator jumped into `{clean_func}` to perform a dedicated system step."
    elif event == "return":
        headline = f"Finished `{clean_func}`"
        detail = f"`{clean_func}` completed its work and is handing control back."
    elif "print(" in trimmed or trimmed.startswith("print "):
        headline = "Reporting System Result"
        detail = (
            f"Printed to console: {stdout_delta.strip()[:160]}"
            if stdout_delta.strip()
            else "Formatting a status line for the user."
        )
    elif matched_glossary:
        headline = f"Inside `{clean_func}`"
        detail = matched_glossary

    # Describe hardware-level changes between previous step and current step
    hw_delta = _describe_hardware_delta(prev_hw, curr_hw)

    return {
        "headline": headline,
        "detail": detail,
        "glossary": matched_glossary,
        "hardware_delta": hw_delta,
    }


def _describe_hardware_delta(prev: dict[str, Any] | None, curr: dict[str, Any]) -> str:
    if not prev or prev.get("type") != curr.get("type"):
        return "Hardware peripherals initialized and ready."

    ptype = curr.get("type", "")
    if ptype == "cpu_process":
        if prev.get("curr_proc") != curr.get("curr_proc"):
            return f"Context switch: CPU moved from Process {prev.get('curr_proc')} to Process {curr.get('curr_proc')}."
    elif ptype == "hdd_disk":
        if prev.get("arm_track") != curr.get("arm_track"):
            return f"Disk actuator arm moved to track {curr.get('arm_track'):.1f}."
        if prev.get("state") != curr.get("state"):
            names = {0: "IDLE", 1: "SEEKING", 2: "ROTATING", 3: "TRANSFERRING", 4: "DONE"}
            return f"Hard disk drive state changed to {names.get(curr.get('state', 0), 'ACTIVE')}."
    elif ptype == "ssd_ftl":
        if prev.get("gc_count") != curr.get("gc_count"):
            return f"SSD Garbage Collector triggered! Total erases/collections: {curr.get('gc_count')}."
        if prev.get("current_page") != curr.get("current_page"):
            return f"SSD write cursor advanced to Block {curr.get('current_block')}, Page {curr.get('current_page')}."
    elif ptype == "vm_policy":
        if curr.get("hits", 0) > prev.get("hits", 0):
            return f"RAM Hit on page {curr.get('addr')}! No slow disk read needed."
        if curr.get("misses", 0) > prev.get("misses", 0):
            return f"Page Fault / Miss on page {curr.get('addr')} — swapping page into RAM."
    elif ptype == "x86_threads":
        if prev.get("curr_tid") != curr.get("curr_tid"):
            return f"Timer interrupt switched CPU execution from Thread {prev.get('curr_tid')} to Thread {curr.get('curr_tid')}."
    elif ptype == "dist_afs":
        if curr.get("server_puts", 0) > prev.get("server_puts", 0):
            return "Client flushed updated file to AFS Server, breaking callbacks on peer clients."
        if curr.get("server_gets", 0) > prev.get("server_gets", 0):
            return "Client fetched file over network from AFS Server on cache miss."

    return "Updated in-memory simulator data structures."
