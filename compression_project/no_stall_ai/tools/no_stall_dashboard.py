"""Streamlit dashboard for monitoring NoStall AI in real time."""

import json
import time
from typing import Any, Optional

import requests
import streamlit as st

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
REFRESH_SECONDS = 10


def fetch_json(
    url: str,
    *,
    method: str = "get",
    payload: Optional[dict[str, Any]] = None,
    timeout: int = 5,
    allow_404: bool = False,
) -> tuple[Optional[dict], Optional[str]]:
    """Fetch JSON from an HTTP endpoint and return (data, error)."""
    try:
        if method.lower() == "post":
            response = requests.post(url, json=payload, timeout=timeout)
        else:
            response = requests.get(url, timeout=timeout)
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            if allow_404 and exc.response is not None and exc.response.status_code == 404:
                return None, None
            raise
        return response.json(), None
    except requests.RequestException as exc:
        return None, str(exc)
    except ValueError as exc:
        return None, f"Invalid JSON response: {exc}"


st.set_page_config(page_title="NoStall AI Dashboard", layout="wide")
st.title("NoStall AI Dashboard")

# Cache slots for last known-good payloads
if "nostall_stats_cache" not in st.session_state:
    st.session_state["nostall_stats_cache"] = None
if "nostall_pdca_meta_cache" not in st.session_state:
    st.session_state["nostall_pdca_meta_cache"] = None
if "nostall_pdca_state_cache" not in st.session_state:
    st.session_state["nostall_pdca_state_cache"] = None

with st.sidebar:
    base_url = st.text_input("API base URL", value=DEFAULT_BASE_URL)
    event_limit = st.slider("Recent events", min_value=5, max_value=50, value=10)
    auto_refresh = st.checkbox("Auto refresh", value=True)
    st.caption(f"Refresh interval is fixed to {REFRESH_SECONDS} seconds.")
    st.markdown("---")
    st.caption("Use the form below to run prompts through the API.")

stats_placeholder = st.empty()
pdca_placeholder = st.empty()
events_placeholder = st.empty()
run_placeholder = st.empty()
status_placeholder = st.sidebar.empty()

base = base_url.rstrip("/")
stats_url = f"{base}/stats?limit={event_limit}"
pdca_meta_url = f"{base}/pdca-state"
pdca_raw_url = f"{base}/pdca_state.json"
run_url = f"{base}/api/run"

# --- Metrics and stats ---
stats_data, stats_error = fetch_json(stats_url)
display_stats = None
stats_warn = None
if stats_error:
    stats_warn = stats_error
    display_stats = st.session_state.get("nostall_stats_cache")
else:
    display_stats = stats_data
    st.session_state["nostall_stats_cache"] = stats_data

if display_stats is None:
    if stats_error:
        stats_placeholder.error(f"Failed to fetch stats: {stats_error}")
        events_placeholder.empty()
    else:
        stats_placeholder.info("No stats available yet.")
        events_placeholder.empty()
else:
    with stats_placeholder.container():
        if stats_warn:
            st.warning(f"Using cached stats due to error: {stats_warn}")
        st.subheader("Router Metrics")
        cols = st.columns(4)
        cols[0].metric("Total Runs", display_stats.get("run_count", 0))
        cols[1].metric("Average Score", f"{display_stats.get('avg_score', 0.0):.3f}")
        cols[2].metric("Loop Rate", f"{display_stats.get('loop_rate', 0.0):.3f}")
        fail_rate = display_stats.get("fail_rate")
        cols[3].metric("Fail Rate", f"{fail_rate:.3f}" if fail_rate is not None else "-")
        uptime = display_stats.get("uptime_hours")
        compression = display_stats.get("compression_ratio")
        extra_info = []
        if uptime is not None:
            extra_info.append(f"Uptime: {uptime:.2f}h")
        if compression is not None:
            extra_info.append(f"Compression: {compression:.3f}")
        if extra_info:
            st.caption("  ".join(extra_info))
        st.caption(f"Log file: {display_stats.get('log_path', 'unknown')}")

    events = display_stats.get("recent_events", []) if isinstance(display_stats, dict) else []
    with events_placeholder.container():
        st.subheader("Recent Events")
        if stats_warn:
            st.warning("Events reflect cached data.")
        if not events:
            st.info("No events recorded yet.")
        else:
            for entry in events:
                timestamp = entry.get("timestamp", "")
                event = entry.get("event", "unknown").upper()
                data = entry.get("data")
                st.markdown(f"**{timestamp} · {event}**")
                if isinstance(data, dict) and data:
                    st.json(data)

# --- PDCA state ---
pdca_meta, pdca_meta_error = fetch_json(pdca_meta_url)
pdca_state, pdca_state_error = fetch_json(pdca_raw_url, allow_404=True)

pdca_meta_display = None
pdca_state_display = None
pdca_warn_messages = []

if pdca_meta_error:
    pdca_meta_display = st.session_state.get("nostall_pdca_meta_cache")
    pdca_warn_messages.append(f"Metadata fetch failed: {pdca_meta_error}")
else:
    pdca_meta_display = pdca_meta
    st.session_state["nostall_pdca_meta_cache"] = pdca_meta

if pdca_state_error:
    pdca_state_display = st.session_state.get("nostall_pdca_state_cache")
    pdca_warn_messages.append(f"State fetch failed: {pdca_state_error}")
else:
    pdca_state_display = pdca_state
    st.session_state["nostall_pdca_state_cache"] = pdca_state

with pdca_placeholder.container():
    st.subheader("PDCA State")
    for msg in pdca_warn_messages:
        st.warning(f"Using cached PDCA data. {msg}")

    if not pdca_meta_display or not pdca_meta_display.get("exists"):
        st.info("No PDCA state file found.")
    else:
        st.caption(f"Path: {pdca_meta_display.get('path')}")
        last_updated = pdca_meta_display.get("last_updated")
        if last_updated:
            st.caption(f"Last updated: {last_updated}")
    if pdca_state_display:
        st.json(pdca_state_display)

# --- Run prompt form ---
with run_placeholder.container():
    st.subheader("Run Prompt")
    with st.form("run_form"):
        prompt = st.text_area("Prompt", height=120, placeholder="Enter prompt to send to NoStall AI")
        metadata_raw = st.text_area("Metadata (JSON)", value="{}", height=100)
        submitted = st.form_submit_button("Send to /api/run")

    if submitted:
        if not prompt.strip():
            status_placeholder.error("Prompt cannot be empty.")
        else:
            try:
                metadata = json.loads(metadata_raw) if metadata_raw.strip() else {}
                if not isinstance(metadata, dict):
                    raise ValueError("Metadata must be a JSON object.")
            except ValueError as exc:
                status_placeholder.error(f"Invalid metadata: {exc}")
            else:
                payload = {"prompt": prompt, "metadata": metadata}
                result, run_error = fetch_json(run_url, method="post", payload=payload, timeout=10)
                if run_error:
                    status_placeholder.error(f"Run failed: {run_error}")
                else:
                    status_placeholder.success("Run completed.")
                    st.markdown("#### API Response")
                    st.json(result)

if auto_refresh:
    time.sleep(REFRESH_SECONDS)
    st.experimental_rerun()
