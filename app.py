"""Bilingual Streamlit interface for the Hongmen Banquet AI Game Master."""

from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from game_state import ROLES
from monitoring import log_query, record_feedback, rows
from rag import answer_question, get_eligible_docs, load_documents


ROOT = Path(__file__).resolve().parent
HERO_PATH = ROOT / "assets" / "hongmen-banquet-hero.png"
ACT_TRIPTYCH_PATH = ROOT / "assets" / "hongmen-act-triptych.png"
SEAL_ICON_PATH = ROOT / "assets" / "hongmen-seal.svg"
SCENE_ART_PATHS = {
    1: ROOT / "assets" / "act-night-warning.svg",
    2: ROOT / "assets" / "act-banquet.svg",
    3: ROOT / "assets" / "act-sword-dance.svg",
}

st.set_page_config(
    page_title="Hongmen Banquet AI",
    page_icon=str(SEAL_ICON_PATH),
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(
    """
    <style>
    :root {
        --ink: #261d18;
        --paper: #f5edda;
        --paper-deep: #e7d8bb;
        --cinnabar: #86493d;
        --bronze: #967344;
        --jade: #53736a;
    }
    .stApp {
        background:
            radial-gradient(circle at 75% 5%, rgba(156,47,38,.08), transparent 25rem),
            linear-gradient(135deg, #f8f2e5 0%, #efe2c8 100%);
        color: var(--ink);
    }
    .block-container {max-width: 1220px; padding-top: 1.25rem; padding-bottom: 4rem;}
    h1, h2, h3, h4 {font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #38261c;}
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #201b18 0%, #33261f 100%);
        border-right: 1px solid #725538;
    }
    [data-testid="stSidebar"] * {color: #f2e5ca;}
    [data-testid="stSidebar"] div[data-baseweb="select"] > div {
        background: #f3e6cc !important; border-color: #b99b72 !important;
    }
    [data-testid="stSidebar"] div[data-baseweb="select"] * {color: #2b211c !important; opacity: 1 !important;}
    [data-testid="stSidebar"] div[data-baseweb="select"] svg {fill: #5f4637 !important;}
    div[data-baseweb="popover"] [role="listbox"] {background: #fff8e9 !important; border: 1px solid #b99b72 !important;}
    div[data-baseweb="popover"] [role="option"] {background: #fff8e9 !important; color: #2b211c !important;}
    div[data-baseweb="popover"] [role="option"] * {color: inherit !important;}
    div[data-baseweb="popover"] [role="option"]:hover {background: #ead9b8 !important; color: #2b211c !important;}
    div[data-baseweb="popover"] [role="option"][aria-selected="true"] {background: #86493d !important; color: #fff7e7 !important;}
    [data-testid="stSidebar"] [role="slider"] {background-color: #c34a3d;}
    [data-testid="stSidebar"] [data-testid="stAlert"] {background: #eadcc0 !important; border: 1px solid #b99b72 !important;}
    [data-testid="stSidebar"] [data-testid="stAlert"] * {color: #34271f !important; opacity: 1 !important;}
    [data-testid="stImage"] img {
        border: 1px solid rgba(99,67,36,.45);
        border-radius: 3px;
        box-shadow: 0 14px 35px rgba(48,32,22,.22);
        animation: ink-reveal .8s ease-out both;
    }
    .hero-kicker {
        margin-top: 1rem; color: var(--cinnabar); font-size: .78rem;
        font-weight: 800; letter-spacing: .18em; text-transform: uppercase;
    }
    .hero-subtitle {font-family: Georgia, "Noto Serif SC", serif; font-size: 1.05rem; color: #655043;}
    .era-rule {height: 1px; background: linear-gradient(90deg, var(--cinnabar), var(--bronze), transparent); margin: .8rem 0 1.3rem;}
    .paper-card, .role-card, .scene-card {
        background: rgba(255,251,241,.76); border: 1px solid rgba(126,89,45,.28);
        border-radius: 4px; box-shadow: 0 5px 18px rgba(65,42,25,.07);
    }
    .paper-card {padding: 1rem 1.1rem; min-height: 152px;}
    .paper-card .eyebrow, .role-card .eyebrow {
        color: var(--cinnabar); font-size: .72rem; font-weight: 800;
        letter-spacing: .12em; text-transform: uppercase;
    }
    .paper-card h4 {margin: .25rem 0 .55rem; font-size: 1.05rem;}
    .paper-card p {margin: 0; color: #5b4a3f; line-height: 1.55; font-size: .92rem;}
    .role-card {padding: 1.15rem 1.25rem; border-top: 4px solid var(--cinnabar); margin: .7rem 0 1rem; animation: ink-rise .55s ease-out both;}
    .role-card h3 {margin: .2rem 0 .15rem;}
    .role-card p {margin: .4rem 0 0; color: #5b4a3f;}
    .role-goal {color: #6f3d2c !important; font-weight: 650;}
    .scene-card {display: grid; grid-template-columns: minmax(0, 1fr) minmax(150px, 215px); align-items: center; gap: 1rem; min-height: 154px; padding: 1rem 1.2rem; border-left: 5px solid var(--cinnabar); margin-bottom: 1rem; animation: ink-rise .5s ease-out both; position: relative; overflow: hidden; isolation: isolate;}
    .scene-card:after {content: ""; position: absolute; z-index: -1; right: -3rem; bottom: -5rem; width: 14rem; height: 14rem; border-radius: 50%; background: radial-gradient(circle, rgba(38,29,24,.1), transparent 68%); animation: wash-breathe 6s ease-in-out infinite;}
    .scene-copy {position: relative; z-index: 2;}
    .scene-card b {font-family: Georgia, "Noto Serif SC", serif; color: #793028;}
    .scene-card p {margin: .35rem 0 0; line-height: 1.6;}
    .scene-sigil {position: relative; z-index: 1; color: var(--ink); filter: drop-shadow(0 6px 7px rgba(48,32,22,.12));}
    .scene-sigil svg {display: block; width: 100%; height: auto; max-height: 132px; overflow: visible; animation: sigil-float 5s ease-in-out infinite;}
    .scene-sigil .draw-line {stroke-dasharray: 420; stroke-dashoffset: 420; animation: draw-ink 1.55s cubic-bezier(.4,0,.2,1) forwards;}
    .scene-sigil .line-two {animation-delay: .12s;}
    .scene-sigil .line-three {animation-delay: .25s;}
    .scene-sigil .line-four {animation-delay: .38s;}
    .act-art-night .moon-wash, .act-art-banquet .lamp-glow {transform-box: fill-box; transform-origin: center; animation: lantern-breathe 3.8s ease-in-out infinite;}
    .act-art-night .mist-one {animation: mist-drift 8s ease-in-out infinite alternate;}
    .act-art-night .mist-two {animation: mist-drift 10s ease-in-out infinite alternate-reverse;}
    .act-art-night .banner {animation: draw-ink 1.55s .25s cubic-bezier(.4,0,.2,1) forwards, banner-stir 4s 1.7s ease-in-out infinite; transform-origin: 46px 48px;}
    .act-art-night .ember, .act-art-banquet .signal, .act-art-sword .spark {animation: signal-pulse 2.1s ease-in-out infinite;}
    .act-art-night .ember-two, .act-art-banquet .signal-two, .act-art-sword .spark-two {animation-delay: .7s;}
    .act-art-banquet .flame {transform-box: fill-box; transform-origin: center bottom; animation: flame-flicker 1.7s ease-in-out infinite alternate;}
    .act-art-banquet .flame-inner {animation-delay: .3s;}
    .act-art-sword .ribbon-front {stroke-dasharray: 10 7; animation: ribbon-flow 3.4s linear infinite;}
    .act-art-sword .ribbon-back {animation: ribbon-drift 4.2s ease-in-out infinite alternate;}
    .act-art-sword .sword {transform-box: fill-box; transform-origin: 18% 82%; animation: sword-gleam 4.4s ease-in-out infinite;}
    .act-node {text-align: center; padding: .7rem .3rem; border-top: 2px solid #b99154; color: #655043;}
    .unlock-note {display: flex; align-items: center; gap: .7rem; margin: .15rem 0 1rem; padding: .7rem .85rem; border: 1px solid rgba(150,115,68,.45); background: rgba(245,237,218,.74); color: #5c493b;}
    .unlock-note span {display: inline-flex; align-items: center; justify-content: center; flex: 0 0 2rem; width: 2rem; height: 2rem; border: 1px solid #967344; color: #7b2d25; font-family: "STKaiti", "KaiTi", serif; transform: rotate(-3deg);}
    .unlock-note small {display: block; line-height: 1.45;}
    .act-node.active {border-top: 5px solid var(--cinnabar); color: #70281f; font-weight: 750;}
    .status-ribbon {padding: .6rem .75rem; border: 1px solid rgba(83,115,106,.35); background: rgba(83,115,106,.09); border-radius: 4px;}
    div[data-testid="stTabs"] [role="tablist"] {gap: .42rem; border-bottom: 1px solid rgba(126,89,45,.3);}
    div[data-testid="stTabs"] button[role="tab"] {font-family: Georgia, "Noto Serif SC", serif; font-weight: 700; color: #3b2c24 !important; background: #e7d6b7 !important; border: 1px solid #c7ad82 !important; border-radius: 3px 3px 0 0; padding: .52rem .78rem;}
    div[data-testid="stTabs"] button[role="tab"] * {color: inherit !important;}
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {color: #fff8e9 !important; background: #7b493e !important; border-color: #6d3d34 !important;}
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {background-color: #5f2f28 !important;}
    div[data-testid="stTabs"] button[role="tab"]::before {display: inline-flex; align-items: center; justify-content: center; width: 1.45rem; height: 1.45rem; margin-right: .38rem; border: 1px solid currentColor; font-family: "STKaiti", "KaiTi", serif; font-size: .86rem; line-height: 1; transform: rotate(-2deg);}
    div[data-testid="stTabs"] button[role="tab"]:nth-child(1)::before {content: "席";}
    div[data-testid="stTabs"] button[role="tab"]:nth-child(2)::before {content: "鉴";}
    div[data-testid="stTabs"] button[role="tab"]:nth-child(3)::before {content: "录";}
    div[data-testid="stTabs"] button[role="tab"]:nth-child(4)::before {content: "理";}
    div[data-testid="stForm"] {background: rgba(255,251,241,.65); border: 1px solid rgba(126,89,45,.22); padding: 1rem;}
    .stButton > button, .stFormSubmitButton > button {border-radius: 2px; transition: transform .18s ease, box-shadow .18s ease, background-color .18s ease; border-color: #b89b71 !important; background: #f4e7ce !important; color: #36271f !important; opacity: 1 !important;}
    .stButton > button *, .stFormSubmitButton > button * {color: inherit !important; opacity: 1 !important;}
    .stButton > button:hover, .stFormSubmitButton > button:hover {transform: translateY(-2px); box-shadow: 0 7px 16px rgba(69,42,24,.16); border-color: var(--cinnabar);}
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
        background: #7b493e !important; border-color: #65372f !important; color: #fff8e9 !important;
    }
    .stButton > button:disabled {background: #dfd2ba !important; border-color: #c7b494 !important; color: #746759 !important; opacity: 1 !important;}
    h1::before {content: "宴"; display: inline-flex; align-items: center; justify-content: center; width: 2.65rem; height: 2.65rem; margin-right: .7rem; vertical-align: .12em; color: #fff6e4; background: #86493d; border: 2px solid #5f2f28; box-shadow: inset 0 0 0 2px rgba(255,246,228,.42); font-family: "STKaiti", "KaiTi", serif; font-size: 1.65rem; line-height: 1; transform: rotate(-2deg);}
    .small-note {opacity: .72; font-size: .86rem;}
    .seal-icon {display: inline-flex; align-items: center; justify-content: center; width: 2.3rem; height: 2.3rem; border: 2px solid var(--cinnabar); color: var(--cinnabar); font-family: "STKaiti", "KaiTi", serif; font-size: 1.25rem; transform: rotate(-2deg); margin-right: .65rem; box-shadow: inset 0 0 0 2px rgba(156,47,38,.12);}
    .action-card {min-height: 112px; padding: .85rem; border-top: 1px solid rgba(126,89,45,.4); border-bottom: 1px solid rgba(126,89,45,.25); background: linear-gradient(90deg, rgba(255,251,241,.62), rgba(255,251,241,.2));}
    .action-card strong {font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #4b3023;}
    .action-card p {font-size: .84rem; color: #6c5749; margin: .45rem 0 0;}
    .outcome-card {padding: 1rem 1.15rem; margin: .8rem 0; border-left: 4px solid var(--jade); background: linear-gradient(90deg, rgba(83,115,106,.14), rgba(255,251,241,.28)); animation: ink-rise .45s ease-out both;}
    .stat-note {font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #5f4432; text-align: center;}
    .mode-guide {margin: .6rem 0 .2rem; padding: .8rem .9rem; border-left: 3px solid #b99154; background: rgba(255,251,241,.09); font-size: .83rem; line-height: 1.55;}
    .mode-guide strong {color: #f1d9ad !important;}
    .mode-guide .shared {display: block; margin-top: .45rem; padding-top: .4rem; border-top: 1px solid rgba(241,217,173,.25); opacity: .9;}
    .act-transition {display: flex; align-items: center; gap: .85rem; margin: .7rem 0 1rem; padding: .85rem 1rem; overflow: hidden; border-top: 1px solid rgba(156,47,38,.5); border-bottom: 1px solid rgba(156,47,38,.28); background: linear-gradient(90deg, rgba(156,47,38,.14), rgba(255,251,241,.72), transparent); animation: curtain-enter .62s cubic-bezier(.2,.8,.2,1) both;}
    .act-transition .transition-seal {display: inline-flex; align-items: center; justify-content: center; flex: 0 0 2.65rem; width: 2.65rem; height: 2.65rem; border: 2px solid var(--cinnabar); color: var(--cinnabar); font-family: "STKaiti", "KaiTi", serif; font-size: 1.35rem; box-shadow: inset 0 0 0 2px rgba(156,47,38,.12); transform: rotate(-3deg);}
    .act-transition strong {display: block; font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #5b271f; font-size: 1.05rem;}
    .act-transition small {color: #725f50;}
    .flow-steps {display: grid; grid-template-columns: repeat(3, 1fr); margin: .8rem 0 1.2rem; border: 1px solid rgba(126,89,45,.28); background: rgba(255,251,241,.52);}
    .flow-step {display: flex; align-items: center; gap: .55rem; min-height: 3.4rem; padding: .65rem .8rem; border-right: 1px solid rgba(126,89,45,.22); color: #877466;}
    .flow-step:last-child {border-right: 0;}
    .flow-step .step-number {display: inline-flex; align-items: center; justify-content: center; width: 1.65rem; height: 1.65rem; border: 1px solid currentColor; border-radius: 50%; font-size: .78rem; flex: 0 0 1.65rem;}
    .flow-step.active {color: #7b2d25; background: linear-gradient(90deg, rgba(156,47,38,.12), transparent); font-weight: 750;}
    .flow-step.active .step-number {animation: seal-breathe 2.5s ease-in-out infinite;}
    .flow-step.complete {color: var(--jade);}
    .flow-step.locked {opacity: .46;}
    .resolution-card {display: flex; align-items: center; gap: .8rem; margin: .8rem 0 1rem; padding: .9rem 1rem; border: 1px solid rgba(83,115,106,.4); background: linear-gradient(90deg, rgba(83,115,106,.14), rgba(255,251,241,.5)); animation: ink-rise .42s ease-out both;}
    .resolution-card span {display: inline-flex; align-items: center; justify-content: center; flex: 0 0 2.2rem; width: 2.2rem; height: 2.2rem; border: 2px solid var(--jade); color: var(--jade); font-family: "STKaiti", "KaiTi", serif; font-size: 1.2rem; transform: rotate(-3deg);}
    .resolution-card strong {display: block; color: #3f5d54; font-family: "STKaiti", "KaiTi", serif;}
    .resolution-card small {display: block; margin-top: .18rem; color: #67584b;}
    .gm-mode-kicker {margin: .2rem 0 .5rem; color: #8a4b32; font-size: .74rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase;}
    .guided-panel {animation: ink-rise .42s ease-out both;}
    .state-chips {display: flex; flex-wrap: wrap; gap: .5rem; margin: .55rem 0 .9rem;}
    .state-chips span {padding: .28rem .65rem; border: 1px solid rgba(126,89,45,.3); border-radius: 999px; background: rgba(255,251,241,.58); color: #675345; font-size: .82rem;}
    .chosen-summary {padding: .8rem 1rem; margin: .45rem 0 1rem; border-left: 4px solid var(--jade); background: rgba(83,115,106,.09);}
    .chosen-summary strong {font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #3f5d54;}
    .chosen-summary p {margin: .35rem 0 0; color: #665548;}
    .action-row {display: flex; align-items: center; gap: .65rem; min-height: 3.5rem;}
    .action-row .seal-icon {flex: 0 0 2.3rem;}
    .action-row p {margin: .15rem 0 0; color: #6c5749; font-size: .86rem;}
    .risk-tag {display: inline-block; margin-top: .35rem; padding: .12rem .48rem; border: 1px solid rgba(126,89,45,.34); border-radius: 999px; color: #765c47; font-size: .72rem; letter-spacing: .03em;}
    .risk-tag.high {border-color: rgba(156,47,38,.55); color: var(--cinnabar);}
    .branch-card {position: relative; isolation: isolate; overflow: hidden; padding: 1rem 1.1rem; margin: .8rem 0 1rem; border: 1px solid rgba(126,89,45,.32); border-left: 5px solid var(--bronze); background: linear-gradient(105deg, rgba(155,113,53,.14), rgba(255,251,241,.64)); animation: ink-rise .48s ease-out both;}
    .branch-card:after {content: ""; position: absolute; z-index: -1; right: -4rem; top: 50%; width: 13rem; height: 13rem; border-radius: 50%; background: radial-gradient(circle, rgba(150,115,68,.13), transparent 67%); transform: translateY(-50%) scale(.4); animation: branch-ink 1.1s .18s ease-out both;}
    .branch-card.diverged {border-left-color: var(--cinnabar); background: linear-gradient(105deg, rgba(156,47,38,.14), rgba(255,251,241,.64));}
    .branch-card .branch-kicker, .ending-card .branch-kicker {color: #8a4b32; font-size: .72rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase;}
    .branch-card strong {display: block; margin: .22rem 0; font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif; color: #4c3025; font-size: 1.08rem;}
    .branch-card p {margin: .3rem 0 0; color: #5e4e43; line-height: 1.55;}
    .branch-note {font-size: .78rem !important; opacity: .74;}
    .feedback-question {display: flex; align-items: center; gap: .72rem; margin: 1.15rem 0 .55rem; padding: .72rem .82rem; border-top: 1px solid rgba(126,89,45,.3); border-bottom: 1px solid rgba(126,89,45,.2); background: linear-gradient(90deg, rgba(255,251,241,.68), transparent);}
    .feedback-question > span {display: inline-flex; align-items: center; justify-content: center; flex: 0 0 2rem; width: 2rem; height: 2rem; border: 1px solid var(--cinnabar); color: var(--cinnabar); font-family: "STKaiti", "KaiTi", serif; font-size: 1.05rem; transform: rotate(-2deg);}
    .feedback-question strong {display: block; color: #493329; font-family: "STKaiti", "KaiTi", "Noto Serif SC", Georgia, serif;}
    .feedback-question small {display: block; margin-top: .08rem; color: #786659; line-height: 1.35;}
    .ending-card {padding: 1.25rem 1.35rem; margin: 1rem 0; border: 2px solid rgba(156,47,38,.5); background: radial-gradient(circle at 90% 15%, rgba(156,47,38,.13), transparent 11rem), rgba(255,251,241,.72); box-shadow: 0 10px 28px rgba(69,42,24,.12); animation: ink-reveal .65s ease-out both;}
    .ending-card h3 {margin: .25rem 0 .55rem; color: #762c24;}
    @keyframes ink-reveal {from {opacity: 0; filter: blur(5px); transform: scale(.992);} to {opacity: 1; filter: blur(0); transform: scale(1);}}
    @keyframes ink-rise {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: translateY(0);}}
    @keyframes curtain-enter {0% {opacity: 0; transform: translateX(-18px); filter: blur(3px);} 70% {opacity: 1; transform: translateX(3px); filter: blur(0);} 100% {opacity: 1; transform: translateX(0); filter: blur(0);}}
    @keyframes draw-ink {to {stroke-dashoffset: 0;}}
    @keyframes sigil-float {0%,100% {transform: translateY(0);} 50% {transform: translateY(-3px);}}
    @keyframes wash-breathe {0%,100% {opacity: .62; transform: scale(.92);} 50% {opacity: 1; transform: scale(1.05);}}
    @keyframes lantern-breathe {0%,100% {opacity: .64; transform: scale(.9);} 50% {opacity: 1; transform: scale(1.12);}}
    @keyframes mist-drift {from {transform: translateX(-5px); opacity: .14;} to {transform: translateX(7px); opacity: .28;}}
    @keyframes banner-stir {0%,100% {transform: skewY(0deg);} 50% {transform: skewY(-2deg);}}
    @keyframes signal-pulse {0%,100% {opacity: .28; transform: scale(.75);} 50% {opacity: 1; transform: scale(1.15);}}
    @keyframes flame-flicker {from {transform: rotate(-2deg) scale(.92,1);} to {transform: rotate(3deg) scale(1.06,1.12);}}
    @keyframes ribbon-flow {to {stroke-dashoffset: -34;}}
    @keyframes ribbon-drift {from {transform: translateY(-1px);} to {transform: translateY(4px);}}
    @keyframes sword-gleam {0%,84%,100% {filter: drop-shadow(0 0 0 rgba(219,199,151,0));} 90% {filter: drop-shadow(0 0 6px rgba(219,199,151,.95));}}
    @keyframes seal-breathe {0%,100% {box-shadow: 0 0 0 0 rgba(134,73,61,0);} 50% {box-shadow: 0 0 0 5px rgba(134,73,61,.13);}}
    @keyframes branch-ink {from {opacity: 0; transform: translateY(-50%) scale(.35);} to {opacity: 1; transform: translateY(-50%) scale(1);}}
    @media (max-width: 700px) {
        .scene-card {grid-template-columns: minmax(0, 1fr) 120px; gap: .55rem; padding-right: .75rem;}
        .scene-sigil svg {max-height: 105px;}
    }
    @media (prefers-reduced-motion: reduce) {* {animation: none !important; transition: none !important;}}
    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)


COPY = {
    "en": {
        "title": "Hongmen Banquet AI Game Master",
        "kicker": "206 BCE · A historical role-playing mystery",
        "subtitle": "Enter a banquet where every courtesy may conceal a threat—and your character never knows the whole story.",
        "language": "Language / 语言",
        "game_state": "Set your story",
        "player_role": "Player role",
        "current_act": "Current act",
        "advanced": "Advanced AI settings",
        "retrieval": "Retrieval method",
        "retrieval_help": "This changes how the system finds clues, not the game rules. The recommended option handles both exact names and conversational questions.",
        "provider": "Answer provider",
        "prompt_style": "Narrator style",
        "style_help": "Immersive uses an atmospheric voice and up to three evidence items. Brief gives a direct answer with up to two evidence items.",
        "provider_offline": "Offline demo (no key)",
        "provider_openai": "OpenAI narration (API key required)",
        "language_ready": "English interface ready.",
        "api_key": "OpenAI API key",
        "api_key_help": "For local use: kept only in this Streamlit session, passed directly to OpenAI, and never written to .env or monitoring.",
        "persist_key": "Keep the key after refresh",
        "persist_key_help": "UI-entered keys are session-only for safety. On your own computer, add OPENAI_API_KEY to the ignored .env file. On Streamlit Cloud, use the app's Secrets settings. Never commit a real key.",
        "api_key_ready": "Session key received. The connection will be verified when you ask the Game Master.",
        "env_key_ready": "An environment API key was found. The connection will be verified on the next answer.",
        "sdk_missing": "The OpenAI Python SDK is missing from this runtime. Install the project requirements and restart the app; until then, answers will use offline narration.",
        "offline_note": "Offline mode is ready now. It uses a deterministic narrator and sends no player text externally.",
        "missing_key": "No OPENAI_API_KEY was found. The app will safely fall back to offline narration.",
        "provider_live": "OpenAI connected successfully · {model}",
        "provider_fallback": "OpenAI could not answer, so this response used offline narration. Check the SDK, API key, network, billing, and model access.",
        "provider_offline_result": "Offline narration · no external model call",
        "provider_error_detail": "Developer detail: {error}",
        "retry_ai": "Retry with the current AI settings",
        "knowledge": "Story facts available to your role",
        "knowledge_unit": "permitted facts",
        "knowledge_note": "This is not a score. Other facts belong to different roles or future acts.",
        "diagnostics": "Show developer diagnostics",
        "diagnostics_help": "Reveal internal document IDs, retrieval scores, latency, and source IDs.",
        "tab_play": "Play",
        "tab_compare": "Compare roles",
        "tab_monitor": "Monitoring",
        "tab_about": "How it works",
        "start_here": "New to the Hongmen Banquet? Start here",
        "setting": "THE SETTING",
        "setting_title": "Two armies, one uneasy feast",
        "setting_body": "After the Qin dynasty falls, Liu Bang reaches the capital first. Xiang Yu arrives with the stronger army and summons him to Hongmen.",
        "stakes": "THE STAKES",
        "stakes_title": "Courtesy is political theater",
        "stakes_body": "The banquet appears diplomatic, but alliances, gestures, warnings, and performances may decide who survives the new order.",
        "how": "HOW TO PLAY",
        "how_title": "Ask from your role's viewpoint",
        "how_body": "Choose a character and act, then question the Game Master. Advance acts to reveal events; compare roles to expose information asymmetry.",
        "choose_act": "Choose the current chapter",
        "choose_act_help": "The highlighted chapter is active. You can move backward at any time without losing access to the interface.",
        "unlock_note": "To unlock the next chapter, finish the current chapter in Play: choose one action and ask the Game Master. Compare Roles does not advance the story.",
        "chapter_art_caption": "One night, one banquet, three turns of the blade",
        "story_map": "Illustrated story map",
        "workflow_title": "Example playthrough: Zhang Liang",
        "workflow_text": """
1. **Act 1 — Investigate the warning.** Ask why Xiang Bo came at night and what danger Liu Bang faces.
2. **Separate fact from suspicion.** Follow up with “What can I confirm, and what is still uncertain?”
3. **Enter Act 2 — Read the banquet.** Investigate Fan Zeng's signals and Xiang Zhuang's sword dance.
4. **Enter Act 3 — Find an intervention.** Ask who can help, how Liu Bang might leave, and which action is least dangerous.
5. **Compare roles.** Ask the same sword-dance question as Zhang Liang and Fan Zeng to see what the adviser knows privately.

There is no hidden correct wording: click an investigation lead or write your own question in ordinary language.
""",
        "act": "Act",
        "you_are": "You are",
        "your_goal": "Your immediate goal",
        "your_move": "Make your move",
        "move_help": "Choose one response. After you commit, this section collapses and your investigation opens.",
        "step_action": "Choose an action",
        "step_investigate": "Investigate",
        "step_resolve": "Resolve the act",
        "chosen_move": "Your committed action",
        "session_options": "Past choices and session options",
        "continue_story": "Continue to Act {act} →",
        "finale": "You have reached the end of this playable chapter. Compare roles to uncover the information you were never allowed to see.",
        "branch_heading": "Timeline consequence",
        "branch_note": "This is the counterfactual world created by your choice. The evidence section remains sourced from history.",
        "ending_heading": "Your ending",
        "room_tension": "Room tension",
        "influence": "Your influence",
        "decision_made": "Consequence",
        "action_log": "Your decision trail",
        "reset_game": "Reset decisions",
        "try_asking": "Choose a lead to investigate",
        "try_help": "Click a lead, edit the question if you want, then ask the Game Master.",
        "recommended_lead": "The Game Master has prepared one question for this moment. You can edit it before asking.",
        "other_leads": "Other investigation directions",
        "ask_gm": "Ask the Game Master",
        "ask": "Ask",
        "gm": "Game Master",
        "guard": "spoiler guard activated",
        "evidence": "Why the Game Master said this",
        "clue": "Evidence",
        "score_help": "Developer detail: the retrieval relevance score ranges from 0 to 1; higher means a closer match to the question.",
        "mode": "Narration mode",
        "previous_act": "Previous: Act",
        "next_act": "Enter Act",
        "act_navigation": "Move when you are ready; later acts unlock later events.",
        "act_transition_detail": "The room reacts as the story moves into a new moment.",
        "useful": "Was the answer useful?",
        "feedback_yes": "ACCEPT & RESOLVE",
        "feedback_no": "REVISE QUESTION",
        "feedback_yes_help": "Accept this counsel, resolve the act, and unlock the next chapter.",
        "feedback_no_help": "Set this answer aside and reopen the investigation question.",
        "feedback_hint": "Accept resolves the act; Revise reopens the question. Your choice also updates local evaluation feedback.",
        "saved": "Counsel accepted. This act is resolved.",
        "revision_ready": "The previous answer was set aside. Edit the question or choose another lead.",
        "accepted_title": "Counsel accepted · act resolved",
        "accepted_body": "The investigation has folded away. Review it if needed, or continue the story.",
        "review_accepted": "Review the accepted counsel",
        "know": "What you currently know",
        "compare_title": "The core demo: one question, two different worlds of knowledge",
        "compare_body": "Private information stays with its owner. Compare two characters to see the permission boundary in action.",
        "compare_question": "Question for both roles",
        "compare_examples": "Choose a shared question",
        "compare_help": "Both characters receive exactly this question, but each answer uses only that character's permitted knowledge.",
        "left_role": "Left role",
        "right_role": "Right role",
        "compare": "Compare answers",
        "retrieved": "Retrieved",
        "sources_used": "permitted evidence items used",
        "monitor_title": "Local monitoring and feedback dashboard",
        "monitor_empty": "Ask a question in Play to populate this dashboard.",
        "queries": "Queries",
        "latency": "Avg latency",
        "positive": "Positive feedback",
        "blocks": "Spoiler blocks",
        "charts": ["1. Query volume by day", "2. Average latency by day", "3. Role usage", "4. Act usage", "5. Retrieval method usage", "6. Feedback distribution"],
        "about_title": "What is AI here—and do I need an API key?",
        "about_text": """
**You can run and grade the complete project without an API key.** Offline mode uses the real permission filter, retrieval pipeline, citations, spoiler guard, interface, evaluation, and monitoring. Its final narration is deterministic rather than generated by an LLM.

Choose **OpenAI narration** for a true generative Game Master. That path sends only the already-permitted evidence to the configured model. Enter a session key in Advanced AI settings, or set `OPENAI_API_KEY` in your local `.env`. If the SDK, key, network, billing, or model access is unavailable, the app labels the response and falls back safely.

The primary safety control happens **before retrieval**: every document has allowed roles and story timing. Forbidden documents cannot be ranked or placed in the model prompt. A post-generation leak-term guard provides a second boundary.
""",
        "setup": "Local OpenAI setup",
    },
    "zh": {
        "title": "鸿门宴 AI 剧本主持人",
        "kicker": "公元前 206 年 · 历史角色推理",
        "subtitle": "走进一场暗藏杀机的宴会——每句客套都可能另有含义，而你的角色永远看不到全局。",
        "language": "Language / 语言",
        "game_state": "设定你的故事",
        "player_role": "玩家角色",
        "current_act": "当前幕",
        "advanced": "高级 AI 设置",
        "retrieval": "检索方式",
        "retrieval_help": "它只决定系统如何寻找线索，不会改变游戏规则。推荐选项既能识别人名原词，也能理解比较口语的问题。",
        "provider": "回答方式",
        "prompt_style": "主持风格",
        "style_help": "沉浸式叙事会使用更有氛围的主持人口吻和最多三条证据；简洁情报会用最多两条证据直接回答。",
        "provider_offline": "离线演示（无需密钥）",
        "provider_openai": "OpenAI 生成（需要 API 密钥）",
        "language_ready": "中文界面已更新。",
        "api_key": "OpenAI API 密钥",
        "api_key_help": "仅供本地使用：密钥只保留在当前 Streamlit 会话中，直接传给 OpenAI，不会写入 .env 或监控记录。",
        "persist_key": "刷新后仍保留密钥",
        "persist_key_help": "为了安全，UI 中输入的密钥只属于当前会话。在自己的电脑上，请把 OPENAI_API_KEY 写入已被忽略的 .env；部署到 Streamlit Cloud 时，请使用应用的 Secrets 设置。不要把真实密钥提交到 Git。",
        "api_key_ready": "已收到本次会话密钥；系统会在你下次向主持人提问时验证连接。",
        "env_key_ready": "已找到环境变量中的 API 密钥；系统会在下一次回答时验证连接。",
        "sdk_missing": "当前运行环境缺少 OpenAI Python SDK。请安装项目依赖并重启；在此之前，回答会使用离线主持。",
        "offline_note": "离线模式可以直接使用：它采用可复现的规则主持，不会把玩家文字发送到外部。",
        "missing_key": "未找到 OPENAI_API_KEY；应用会安全地切换到离线主持。",
        "provider_live": "OpenAI 已成功连接 · {model}",
        "provider_fallback": "OpenAI 本次没有成功回答，因此这条内容使用了离线主持。请检查 SDK、API 密钥、网络、余额和模型权限。",
        "provider_offline_result": "离线主持 · 未调用外部模型",
        "provider_error_detail": "开发者信息：{error}",
        "retry_ai": "使用当前 AI 设置重试",
        "knowledge": "你的角色当前可用的剧情信息",
        "knowledge_unit": "条允许使用的资料",
        "knowledge_note": "这不是分数。其余资料属于其他角色，或要到后面的剧情才会开放。",
        "diagnostics": "显示开发者诊断信息",
        "diagnostics_help": "显示内部文档编号、检索分数、响应时间和来源编号。",
        "tab_play": "入席",
        "tab_compare": "角色对比",
        "tab_monitor": "运行监控",
        "tab_about": "原理与设置",
        "start_here": "不了解鸿门宴？从这里开始",
        "setting": "历史背景",
        "setting_title": "两支军队，一场危宴",
        "setting_body": "秦朝覆灭后，刘邦率先进入关中；兵力更强的项羽随后到来，并召刘邦赴鸿门相见。",
        "stakes": "局势",
        "stakes_title": "礼仪也是政治表演",
        "stakes_body": "表面是和谈宴饮，实际每次结盟、举杯、暗示和表演，都可能决定谁能在新的天下中生存。",
        "how": "玩法",
        "how_title": "站在角色视角提问",
        "how_body": "选择角色和剧情幕数，向主持人提问。推进剧情可以解锁新事件；对比角色能看见彼此的信息差。",
        "choose_act": "选择当前剧情",
        "choose_act_help": "高亮的是当前幕。你可以随时返回前面的剧情，不会丢失游戏入口。",
        "unlock_note": "解锁下一幕：请在“入席”完成当前幕——先选择一个行动，再向主持人提问。“角色对比”不会推进主剧情。",
        "chapter_art_caption": "一夜、一宴，三次局势转折",
        "story_map": "水墨剧情图",
        "workflow_title": "示例流程：张良怎么玩",
        "workflow_text": """
1. **第一幕——调查示警。** 询问项伯为何深夜来访，以及刘邦面临什么危险。
2. **区分事实与怀疑。** 继续问：“哪些事情已经确定，哪些仍然只是推测？”
3. **进入第二幕——观察宴会。** 调查范增的暗示和项庄舞剑的真实危险。
4. **进入第三幕——寻找干预机会。** 询问谁能帮忙、刘邦如何离开，以及哪种行动风险最低。
5. **对比角色。** 用同一个舞剑问题对比张良和范增，看看范增掌握了哪些私密计划。

没有必须使用的标准问题：你可以点击调查方向，也可以直接用自己的话提问。
""",
        "act": "第",
        "you_are": "你的角色",
        "your_goal": "当前目标",
        "your_move": "采取行动",
        "move_help": "只选择一个应对方式。确认后，本节会自动收起，并打开下一步调查。",
        "step_action": "选择行动",
        "step_investigate": "调查局势",
        "step_resolve": "完成本幕",
        "chosen_move": "你已经采取的行动",
        "session_options": "过往选择与本局设置",
        "continue_story": "继续进入第 {act} 幕 →",
        "finale": "你已经完成这段可玩剧情。现在可以对比角色，查看自己始终无权知道的另一面。",
        "branch_heading": "时间线后果",
        "branch_note": "这是你的选择创造出的架空时间线；证据区仍然只引用真实历史资料。",
        "ending_heading": "你的结局",
        "room_tension": "席间紧张度",
        "influence": "你的影响力",
        "decision_made": "行动后果",
        "action_log": "你的行动轨迹",
        "reset_game": "重新开始决策",
        "try_asking": "选择一条调查方向",
        "try_help": "点击一个方向，也可以修改问题，然后向剧本主持人提问。",
        "recommended_lead": "主持人已经为当前局势准备了一个问题；提问前仍可修改。",
        "other_leads": "其他调查方向",
        "ask_gm": "向主持人提问",
        "ask": "提问",
        "gm": "剧本主持人",
        "guard": "已启动防剧透保护",
        "evidence": "主持人为什么这样说",
        "clue": "证据",
        "score_help": "开发者信息：检索相关度分数在 0 到 1 之间，越高表示与问题越相关；它不是玩家得分。",
        "mode": "主持模式",
        "previous_act": "返回第",
        "next_act": "进入第",
        "act_navigation": "准备好后再推进；后面的幕会解锁后续事件。",
        "act_transition_detail": "局势流转，席间众人也随之作出反应。",
        "useful": "这个回答有帮助吗？",
        "feedback_yes": "采纳建议并完成本幕",
        "feedback_no": "修改问题重新调查",
        "feedback_yes_help": "采纳这条建议、完成本幕，并解锁下一段剧情。",
        "feedback_no_help": "暂不采用这条回答，重新打开问题输入。",
        "feedback_hint": "采纳会完成本幕；修改会重新打开问题。你的选择也会记录到本地评估数据中。",
        "saved": "建议已采纳，本幕已经完成。",
        "revision_ready": "上一条回答已暂时放下。你可以修改问题，或选择另一个调查方向。",
        "accepted_title": "建议已采纳 · 本幕完成",
        "accepted_body": "调查内容已经自动收起；需要时可以重新展开查看，或者直接继续剧情。",
        "review_accepted": "查看已采纳的建议",
        "know": "你目前知道什么",
        "compare_title": "核心演示：同一个问题，两套不同的角色情报",
        "compare_body": "私密信息只属于知情角色。对比两人的回答，就能看到权限边界如何工作。",
        "compare_question": "向两个角色提出的问题",
        "compare_examples": "选择一个共同问题",
        "compare_help": "两个角色会收到完全相同的问题，但回答只能使用各自获准知道的情报。",
        "left_role": "左侧角色",
        "right_role": "右侧角色",
        "compare": "对比回答",
        "retrieved": "检索证据",
        "sources_used": "条角色可见证据被使用",
        "monitor_title": "本地监控与反馈面板",
        "monitor_empty": "先在“入席”页提问，监控数据就会出现在这里。",
        "queries": "提问次数",
        "latency": "平均延迟",
        "positive": "好评率",
        "blocks": "防剧透拦截",
        "charts": ["1. 每日提问量", "2. 每日平均延迟", "3. 角色使用情况", "4. 幕数使用情况", "5. 检索方式使用情况", "6. 反馈分布"],
        "about_title": "这里哪里用了 AI？需要 API 密钥吗？",
        "about_text": """
**无需 API 密钥，也可以完整运行和验收这个项目。** 离线模式会真实执行权限过滤、RAG 检索、引用、防剧透、界面、评估和监控；只是最后的叙述由可复现的规则生成，而不是大语言模型。

选择 **OpenAI 生成** 才会使用真正的生成式 AI 主持人。系统只把已经通过权限过滤的证据发送给模型。你可以在“高级 AI 设置”输入本次会话密钥，或在本地 `.env` 配置 `OPENAI_API_KEY`。SDK、密钥、网络、余额或模型权限不可用时，应用会明确标注并安全回退。

主要安全边界位于**检索之前**：每份资料都标注可见角色和剧情时间。禁止内容无法参与排名，也不会进入模型提示词；生成后的敏感词检查提供第二层保护。
""",
        "setup": "本地 OpenAI 配置",
    },
}

ROLE_INFO = {
    "Liu Bang": {
        "zh_name": "刘邦", "mark": "劉", "en_title": "The Pragmatic Survivor", "zh_title": "务实的求生者",
        "en_body": "You entered the pass first, but Xiang Yu commands the larger army. Read the room, preserve your allies, and leave without provoking open war.",
        "zh_body": "你率先入关，但项羽兵力远胜于你。你必须读懂席间信号、保全盟友，并避免引发正面战争。",
        "en_goal": "Survive the meeting and return to your camp.", "zh_goal": "平安离席，返回己方营地。",
    },
    "Xiang Yu": {
        "zh_name": "项羽", "mark": "項", "en_title": "The Overwhelming Commander", "zh_title": "威震诸侯的统帅",
        "en_body": "Your army dominates the field, yet advisers and guests pull you toward different choices. Decide whom to trust and what victory should look like.",
        "zh_body": "你的军队占据绝对优势，但谋臣和宾客正把你拉向不同选择。你必须判断该信谁，以及胜利究竟意味着什么。",
        "en_goal": "Resolve the threat without losing authority.", "zh_goal": "处理眼前威胁，同时不损害威望。",
    },
    "Zhang Liang": {
        "zh_name": "张良", "mark": "良", "en_title": "The Quiet Strategist", "zh_title": "冷静的谋士",
        "en_body": "You connect warnings, alliances, and subtle movements before others do. Protect Liu Bang by turning fragments of information into timely action.",
        "zh_body": "你比旁人更快串联警告、盟约与细微动作。你要把零散情报变成及时行动，保护刘邦。",
        "en_goal": "Recognize danger early and create an escape route.", "zh_goal": "尽早识破危险，并创造脱身机会。",
    },
    "Fan Zeng": {
        "zh_name": "范增", "mark": "增", "en_title": "The Ruthless Adviser", "zh_title": "决断的谋臣",
        "en_body": "You see Liu Bang as the strategic danger others underestimate. Influence Xiang Yu, watch for hesitation, and keep control of your own plan.",
        "zh_body": "你认为刘邦是众人低估的战略威胁。你要影响项羽、留意他的迟疑，并掌控自己的计划。",
        "en_goal": "Make Xiang Yu act before the opportunity closes.", "zh_goal": "在机会消失前促使项羽行动。",
    },
}

ACT_LABELS = {
    "en": {1: "Night Warning", 2: "The Banquet", 3: "Sword Dance"},
    "zh": {1: "夜半示警", 2: "宴会交锋", 3: "项庄舞剑"},
}

METHOD_LABELS = {
    "en": {
        "bm25": "Fast exact-word search (BM25)",
        "tfidf": "Phrase-pattern search (TF-IDF)",
        "hybrid": "Balanced hybrid search",
        "hybrid_rerank": "Recommended · hybrid + story-aware reranking",
        "hybrid_rerank_rewrite": "Hybrid + reranking + query expansion",
    },
    "zh": {
        "bm25": "快速原词匹配（BM25）",
        "tfidf": "词语组合搜索（TF-IDF）",
        "hybrid": "混合搜索",
        "hybrid_rerank": "推荐 · 混合搜索＋剧情重排",
        "hybrid_rerank_rewrite": "混合搜索＋重排＋问题扩展",
    },
}

METHOD_DESCRIPTIONS = {
    "en": {
        "bm25": "Best when the question contains exact character names or clue words.",
        "tfidf": "Compares important word and phrase patterns across the permitted story facts.",
        "hybrid": "Combines exact-word and phrase-pattern scores for broader coverage.",
        "hybrid_rerank": "Hybrid search, then boosts clues whose titles, names, and entities fit the question.",
        "hybrid_rerank_rewrite": "Also expands casual phrases such as “get out” or “sword dance” before searching.",
    },
    "zh": {
        "bm25": "适合问题中直接出现人物名、地点名或线索原词的情况。",
        "tfidf": "比较问题与角色可见资料中的重要词语和词组组合。",
        "hybrid": "综合原词匹配与词语组合分数，覆盖面更广。",
        "hybrid_rerank": "先混合搜索，再根据标题、人物和关键实体重新排序。",
        "hybrid_rerank_rewrite": "搜索前还会扩展“脱身”“舞剑”等口语表达，更适合自由提问。",
    },
}

STYLE_LABELS = {
    "en": {"immersive": "Immersive storyteller", "concise": "Brief clue report"},
    "zh": {"immersive": "沉浸式叙事", "concise": "简洁情报"},
}

STYLE_DESCRIPTIONS = {
    "en": {
        "immersive": "Atmospheric Game Master voice · facts separated from suspicion · up to 3 evidence items.",
        "concise": "Direct answer · under 100 words · up to 2 evidence items.",
    },
    "zh": {
        "immersive": "更有氛围的主持人口吻 · 区分事实与怀疑 · 最多使用3条证据。",
        "concise": "直接给出情报 · 控制在较短篇幅 · 最多使用2条证据。",
    },
}

PROVIDER_GUIDE = {
    "en": {
        "offline": "<strong>Offline:</strong> real clue retrieval, role permissions, citations, and spoiler protection; the final wording follows a deterministic template, so it is fast, private, and repeatable.",
        "openai": "<strong>OpenAI:</strong> uses the same permitted clues plus your current alternate-timeline state, then an LLM composes a more natural and flexible answer. It needs a key and network access, may cost money, and wording can vary.",
        "shared": "Both modes use the same historical corpus and permission boundary. OpenAI does not unlock hidden evidence.",
    },
    "zh": {
        "offline": "<strong>离线：</strong>真实执行线索检索、角色权限、证据引用和剧透保护；最后的文字由固定规则组织，因此快速、私密、结果稳定。",
        "openai": "<strong>OpenAI：</strong>先使用同一批获准线索和玩家当前创造的架空时间线，再让大模型组织成更自然、更灵活的回答；需要密钥和网络，可能产生费用，而且措辞会有变化。",
        "shared": "两种模式使用相同的历史资料和权限边界；OpenAI 不会解锁角色本来不该看到的秘密。",
    },
}

ACTIONS = {
    1: [
        {
            "id": "verify_warning", "seal_en": "I", "seal_zh": "察",
            "label_en": "Investigate the warning discreetly", "label_zh": "暗中核实警告",
            "detail_en": "Test the messenger's claim before alarming the camp.", "detail_zh": "先核对来人的说法，再决定是否惊动营中众人。",
            "outcome_en": "You compare the warning against what you already know. The camp stays calm, and your judgment carries more weight.",
            "outcome_zh": "你把警告与已有情报逐一对照。营中没有立刻骚动，而你的判断更受重视。",
            "tension": -5, "influence": 8, "risk": "low",
        },
        {
            "id": "alert_ally", "seal_en": "II", "seal_zh": "报",
            "label_en": "Alert your closest ally now", "label_zh": "立即通知最亲近的盟友",
            "detail_en": "Trade secrecy for speed and preparedness.", "detail_zh": "牺牲部分隐秘性，换取更快的准备时间。",
            "outcome_en": "Your warning moves quickly through trusted hands. Your side is better prepared, but nervous movement becomes visible.",
            "outcome_zh": "警告迅速传到可信之人手中。己方有了准备，但营中的紧张动静也更容易被察觉。",
            "tension": 8, "influence": 6, "risk": "medium",
        },
        {
            "id": "hold_watch", "seal_en": "III", "seal_zh": "静",
            "label_en": "Keep watch and reveal nothing", "label_zh": "保持观察，暂不表态",
            "detail_en": "Protect your intentions while risking lost time.", "detail_zh": "隐藏自己的意图，但可能错过准备时机。",
            "outcome_en": "No one can read your intentions. The night remains quiet, but your allies receive no direction from you.",
            "outcome_zh": "无人看出你的打算。夜色依旧平静，但盟友也没有从你这里得到明确指引。",
            "tension": -2, "influence": -3, "risk": "high",
        },
    ],
    2: [
        {
            "id": "send_signal", "seal_en": "I", "seal_zh": "示",
            "label_en": "Send a discreet signal across the table", "label_zh": "隔席传递暗示",
            "detail_en": "Coordinate without openly challenging the host.", "detail_zh": "在不公开冒犯主人的情况下协调行动。",
            "outcome_en": "Your intended ally catches the signal. The public ritual continues, but your side is no longer reacting blindly.",
            "outcome_zh": "你想提醒的人看懂了暗示。宴会礼数仍在继续，但己方已不再毫无准备。",
            "tension": -4, "influence": 6, "risk": "low",
        },
        {
            "id": "seek_ally", "seal_en": "II", "seal_zh": "盟",
            "label_en": "Move closer to a potential ally", "label_zh": "靠近一位可能的盟友",
            "detail_en": "Build a human shield of obligation and trust.", "detail_zh": "借人情、承诺和信任建立一道保护。",
            "outcome_en": "A quiet exchange creates a possible line of protection. Others notice the movement, but your influence in the room grows.",
            "outcome_zh": "一次低声交谈形成了潜在的保护关系。旁人注意到你的移动，但你在席间的影响力也随之增加。",
            "tension": 2, "influence": 9, "risk": "medium",
        },
        {
            "id": "public_challenge", "seal_en": "III", "seal_zh": "问",
            "label_en": "Challenge the suspicious gesture aloud", "label_zh": "当众质问可疑动作",
            "detail_en": "Force hidden tension into the open.", "detail_zh": "把隐藏的敌意直接推到众人面前。",
            "outcome_en": "Conversation stops for a heartbeat. You seize attention, but the room moves closer to open confrontation.",
            "outcome_zh": "席间交谈骤停了一瞬。你夺得了所有人的注意，但局势也更接近公开冲突。",
            "tension": 15, "influence": -2, "risk": "high",
        },
    ],
    3: [
        {
            "id": "intervene", "seal_en": "I", "seal_zh": "断",
            "label_en": "Intervene in the sword dance", "label_zh": "直接干预舞剑",
            "detail_en": "Accept immediate danger to change the physical situation.", "detail_zh": "承担眼前危险，直接改变场上的位置关系。",
            "outcome_en": "The performance can no longer pretend to be harmless. Your intervention creates space, but every hand in the tent tightens.",
            "outcome_zh": "这场表演再也无法伪装成单纯助兴。你的干预创造了空间，但帐中每个人都绷紧了神经。",
            "tension": 12, "influence": 10, "risk": "high",
        },
        {
            "id": "create_exit", "seal_en": "II", "seal_zh": "遁",
            "label_en": "Create a reason to leave the tent", "label_zh": "制造一个离席理由",
            "detail_en": "Turn ceremony itself into an escape route.", "detail_zh": "利用礼仪本身，为脱身制造正当借口。",
            "outcome_en": "A plausible interruption opens a narrow path away from the blade. The room relaxes slightly while your plan gains momentum.",
            "outcome_zh": "一个合乎礼数的插曲暂时打开了远离剑锋的道路。席间稍有缓和，而你的计划开始成形。",
            "tension": -6, "influence": 7, "risk": "low",
        },
        {
            "id": "wait_opening", "seal_en": "III", "seal_zh": "守",
            "label_en": "Wait for a clearer opening", "label_zh": "等待更明确的时机",
            "detail_en": "Preserve your cover while danger continues to move.", "detail_zh": "继续隐藏意图，但危险并不会停下。",
            "outcome_en": "You preserve your cover, yet the blade keeps moving. Hesitation costs influence and lets the room grow more dangerous.",
            "outcome_zh": "你保住了伪装，但剑锋仍在移动。迟疑消耗了影响力，也让席间更加危险。",
            "tension": 9, "influence": -5, "risk": "high",
        },
    ],
}

RISK_LABELS = {
    "en": {"low": "Lower risk", "medium": "Uncertain", "high": "High risk · history may break"},
    "zh": {"low": "风险较低", "medium": "结果难料", "high": "高风险 · 可能改写历史"},
}

TRACK_LABELS = {
    "en": {"historical": "History remains possible", "diverged": "Alternate timeline"},
    "zh": {"historical": "史实走向仍有可能", "diverged": "架空时间线已开启"},
}

BRANCH_CONSEQUENCES = {
    "verify_warning": {
        "track": "historical", "title_en": "The warning is confirmed", "title_zh": "警告得到证实",
        "text_en": "You enter the next encounter prepared without revealing how much you know. The recorded course of events remains possible—for now.",
        "text_zh": "你没有暴露自己掌握了多少情报，却能带着准备进入下一场交锋。史书记载的走向目前仍有可能发生。",
    },
    "alert_ally": {
        "track": "diverged", "title_en": "The camp betrays its nerves", "title_zh": "营中动静泄露了不安",
        "text_en": "A watcher notices the hurried preparations. Xiang Yu's camp will receive you with sharper suspicion than history records.",
        "text_zh": "有人察觉了仓促的准备。项羽阵营将以史书中没有出现过的更强戒心迎接你。",
    },
    "hold_watch": {
        "track": "diverged", "title_en": "The warning window closes", "title_zh": "示警的窗口正在关闭",
        "text_en": "Silence protects your intentions but leaves your allies unprepared. You will enter the banquet without the coordination history gave Liu Bang.",
        "text_zh": "沉默保护了你的意图，却让盟友没有准备。你将失去史实中刘邦阵营原本拥有的协调。",
    },
    "send_signal": {
        "track": "historical", "title_en": "A silent defense takes shape", "title_zh": "无声的防线开始成形",
        "text_en": "The signal is understood without breaking ceremony. A narrow route back toward the recorded escape remains open.",
        "text_zh": "暗示在不打破礼仪的情况下被理解。一条通往史实脱身结局的狭窄道路仍然存在。",
    },
    "seek_ally": {
        "track": "diverged", "title_en": "A third compact forms", "title_zh": "第三种盟约正在形成",
        "text_en": "Personal obligation begins to outweigh the two-army rivalry. A coalition unknown to the historical record may now decide the banquet.",
        "text_zh": "私人承诺开始压过两军对立。一种史书中不存在的联盟，可能成为决定宴会走向的新力量。",
    },
    "public_challenge": {
        "track": "diverged", "title_en": "Courtesy breaks", "title_zh": "礼仪的外壳被打破",
        "text_en": "The threat is spoken aloud. Hands move toward weapons, and a peaceful historical escape is no longer the most likely future.",
        "text_zh": "隐藏的威胁被当众说破，众人的手开始靠近兵器。史实中的和平脱身已经不再是最可能的未来。",
    },
    "intervene": {
        "track": "diverged", "title_en": "The blade meets resistance", "title_zh": "剑锋遭到正面阻挡",
        "text_en": "The performance becomes an open struggle. Someone will leave the tent wounded—or not leave it at all.",
        "text_zh": "助兴表演变成了公开冲突。有人会负伤离开营帐，也可能再也无法离开。",
    },
    "create_exit": {
        "track": "historical", "title_en": "The escape route opens", "title_zh": "脱身之路已经打开",
        "text_en": "Ceremony becomes cover for withdrawal. Your choices have preserved a path close to the escape remembered by history.",
        "text_zh": "礼仪成为撤离的掩护。你的选择保住了一条接近史实脱身结局的道路。",
    },
    "wait_opening": {
        "track": "diverged", "title_en": "Hesitation decides the room", "title_zh": "迟疑替你作出了决定",
        "text_en": "The blade keeps moving while help remains outside. The target may fall before a safer opening ever appears.",
        "text_zh": "援手仍在帐外，剑锋却没有停下。更安全的机会出现以前，目标就可能已经倒下。",
    },
}

BRANCH_SCENES = {
    "en": {
        2: {
            "verify_warning": "The warning was verified in secret. You enter the banquet prepared, while Xiang Yu's camp still believes it controls the surprise.",
            "alert_ally": "Your hurried preparations were noticed. The banquet begins under sharper suspicion, and Xiang Yu's guards watch every movement.",
            "hold_watch": "You kept the warning to yourself. The banquet begins before your allies can coordinate, leaving you politically isolated.",
        },
        3: {
            "send_signal": "Your silent signal was understood. As the sword dance begins, an ally is already watching for the moment to intervene.",
            "seek_ally": "A new personal compact now crosses the old battle lines. The sword dance may force that uncertain ally to choose a side.",
            "public_challenge": "Courtesy has already shattered. Xiang Zhuang draws his sword in a tent where everyone is prepared for open violence.",
        },
    },
    "zh": {
        2: {
            "verify_warning": "警告已被秘密证实。你带着准备进入宴会，而项羽阵营仍以为突袭完全掌握在自己手中。",
            "alert_ally": "仓促的准备已经被察觉。宴会在更强的戒心中开始，项羽的卫士紧盯每一个动作。",
            "hold_watch": "你把警告留在心中。盟友还没来得及协调，宴会便已开始，你在政治上更加孤立。",
        },
        3: {
            "send_signal": "无声的暗示已经被理解。舞剑开始时，一名盟友早已等待出手干预的时机。",
            "seek_ally": "新的私人盟约跨过了原有阵营。舞剑可能迫使那名立场未明的盟友立刻选择一边。",
            "public_challenge": "礼仪早已破裂。项庄在众人都准备公开动武的营帐中拔出了剑。",
        },
    },
}

ENDINGS = {
    "historical_escape": {
        "track": "historical", "title_en": "The Road Back to Bashang", "title_zh": "归返霸上",
        "text_en": "Liu Bang leaves the banquet alive. The uneasy rivalry survives the night, and the road toward the Han dynasty remains open—close to the history we know.",
        "text_zh": "刘邦活着离开了宴会。两方的危险竞争延续下去，通往汉朝的道路仍然存在——这条结局最接近我们熟悉的历史。",
    },
    "new_compact": {
        "track": "diverged", "title_en": "The Covenant of Three", "title_zh": "三方盟约",
        "text_en": "The ally you cultivated forces a negotiated withdrawal. Liu Bang survives, but a new coalition divides the realm differently; the future Han is no longer inevitable.",
        "text_zh": "你争取的盟友迫使各方接受谈判撤离。刘邦得以生还，但新的联盟将以不同方式瓜分天下，汉朝不再是必然结局。",
    },
    "blood_in_tent": {
        "track": "diverged", "title_en": "Blood Beneath the Banquet Lamps", "title_zh": "宴灯之下见血",
        "text_en": "Your public challenge and direct intervention turn the banquet into a melee. Xiang Yu's coalition fractures overnight, and no side leaves with the authority history granted it.",
        "text_zh": "当众质问与正面干预让宴会变成混战。项羽的联盟在一夜之间破裂，任何一方都没有获得史实中原本拥有的威望。",
    },
    "liu_bang_falls": {
        "track": "diverged", "title_en": "The Founder Who Never Was", "title_zh": "未能成为开国者的人",
        "text_en": "You wait for a safer moment, but the blade arrives first. Liu Bang dies at Hongmen; the Han dynasty of recorded history will never be founded by him.",
        "text_zh": "你等待更安全的时机，剑锋却先一步抵达。刘邦死于鸿门，史书中的汉朝将不再由他建立。",
    },
    "costly_survival": {
        "track": "diverged", "title_en": "Survival at a Different Price", "title_zh": "以另一种代价生还",
        "text_en": "The intervention saves Liu Bang, but the wounded alliance can no longer follow the recorded path. He survives the night while losing the political future history once promised.",
        "text_zh": "干预救下了刘邦，但受创的联盟再也无法沿史实前进。他活过了今夜，却失去了历史原本可能给予他的政治未来。",
    },
}

SCENES = {
    "en": {
        1: "Xiang Yu's army waits near Hongmen. A warning has crossed the night, but nobody sees the whole design.",
        2: "The banquet is underway. Fan Zeng watches Xiang Yu; ceremonial courtesy barely conceals political danger.",
        3: "The sword dance has turned the room dangerous. A loyal warrior waits beyond the guarded entrance.",
    },
    "zh": {
        1: "项羽大军驻扎鸿门。一封警讯穿过黑夜，但席中无人看见全局。",
        2: "宴会已经开始。范增紧盯项羽；周全礼数之下，政治杀机若隐若现。",
        3: "舞剑让宴席骤然危险。一名忠勇武士正在重重守卫之外等待。",
    },
}

SUGGESTED = {
    "en": {
        1: ["Who is threatening me, and what can I know for certain?", "Why was I warned tonight?", "Who might be an ally?"],
        2: ["Why is Xiang Zhuang performing a sword dance?", "What do Fan Zeng's gestures mean?", "Am I in immediate danger?"],
        3: ["Can Liu Bang leave the banquet safely?", "Who can intervene now?", "What changed during the sword dance?"],
    },
    "zh": {
        1: ["谁在威胁我？目前有哪些事可以确定？", "为什么今晚有人来示警？", "谁可能是盟友？"],
        2: ["项庄为什么突然舞剑？", "范增的动作意味着什么？", "我现在有直接危险吗？"],
        3: ["刘邦能安全离开宴会吗？", "现在谁能出面干预？", "舞剑期间发生了什么变化？"],
    },
}


def role_name(role: str, language: str) -> str:
    return ROLE_INFO[role]["zh_name"] if language == "zh" else role


def mark_language_change() -> None:
    st.session_state["language_changed"] = True


def change_act(target: int) -> None:
    if target > st.session_state.get("max_unlocked_act", 1):
        return
    previous = st.session_state.get("current_act", target)
    if previous != target:
        st.session_state["act_transition"] = {"from": previous, "to": target}
    st.session_state["current_act"] = target
    st.session_state.pop("question_context", None)


def advance_act(target: int) -> None:
    st.session_state["max_unlocked_act"] = max(
        target, st.session_state.get("max_unlocked_act", 1),
    )
    change_act(target)


def choose_question(
    question_key: str, question: str, panel_key: str | None = None,
) -> None:
    st.session_state[question_key] = question
    if panel_key:
        st.session_state[panel_key] = False


def toggle_panel(panel_key: str) -> None:
    st.session_state[panel_key] = not st.session_state.get(panel_key, False)


def choose_compare_question(question: str) -> None:
    st.session_state["compare_question"] = question


def clear_answer(answer_context: str) -> None:
    saved_answers = dict(st.session_state.get("answers_by_context", {}))
    saved_answers.pop(answer_context, None)
    st.session_state["answers_by_context"] = saved_answers


def accept_answer(answer_context: str, query_id: int, act: int) -> None:
    record_feedback(query_id, 1)
    accepted = dict(st.session_state.get("accepted_answers", {}))
    accepted[answer_context] = True
    st.session_state["accepted_answers"] = accepted
    st.session_state["feedback_notice"] = "accepted"
    if act < 3:
        st.session_state["max_unlocked_act"] = max(
            act + 1, st.session_state.get("max_unlocked_act", 1),
        )


def revise_answer(
    answer_context: str, query_id: int, question_key: str, previous_question: str,
) -> None:
    record_feedback(query_id, 0)
    clear_answer(answer_context)
    st.session_state[question_key] = previous_question
    accepted = dict(st.session_state.get("accepted_answers", {}))
    accepted.pop(answer_context, None)
    st.session_state["accepted_answers"] = accepted
    st.session_state["feedback_notice"] = "revised"


def render_provider_result(result: dict, text: dict, show_diagnostics: bool) -> None:
    if result["provider"] == "openai":
        st.success(text["provider_live"].format(model=result.get("model") or "OpenAI"))
    elif result["provider"].startswith("offline-fallback"):
        st.error(text["provider_fallback"])
        if show_diagnostics:
            st.caption(
                text["provider_error_detail"].format(
                    error=result.get("provider_error") or result["provider"],
                )
            )
    else:
        st.caption(text["provider_offline_result"])


def reset_decisions(role: str) -> None:
    initial_influence = {"Liu Bang": 45, "Xiang Yu": 80, "Zhang Liang": 60, "Fan Zeng": 65}
    st.session_state["game_role"] = role
    st.session_state["room_tension"] = 45
    st.session_state["player_influence"] = initial_influence[role]
    st.session_state["chosen_actions"] = {}
    st.session_state["action_history"] = []
    st.session_state["answers_by_context"] = {}
    st.session_state["accepted_answers"] = {}
    st.session_state["max_unlocked_act"] = 1
    st.session_state["current_act"] = 1
    st.session_state.pop("last_query_id", None)
    st.session_state.pop("act_transition", None)


def take_action(act: int, action_id: str) -> None:
    action = next(item for item in ACTIONS[act] if item["id"] == action_id)
    choices = dict(st.session_state.get("chosen_actions", {}))
    if act in choices:
        return
    choices[act] = action_id
    st.session_state["chosen_actions"] = choices
    st.session_state["room_tension"] = max(
        0, min(100, st.session_state["room_tension"] + action["tension"]),
    )
    st.session_state["player_influence"] = max(
        0, min(100, st.session_state["player_influence"] + action["influence"]),
    )
    history = list(st.session_state.get("action_history", []))
    history.append({"act": act, "action_id": action_id})
    st.session_state["action_history"] = history


def action_by_id(act: int, action_id: str) -> dict:
    return next(item for item in ACTIONS[act] if item["id"] == action_id)


def scene_for_state(language: str, act: int) -> str:
    if act == 1:
        return SCENES[language][act]
    previous_action = st.session_state.get("chosen_actions", {}).get(act - 1)
    return BRANCH_SCENES[language].get(act, {}).get(previous_action, SCENES[language][act])


def branch_context_for_state(language: str, through_act: int) -> str:
    text_key = "text_zh" if language == "zh" else "text_en"
    consequences = []
    for branch_act in range(1, through_act + 1):
        action_id = st.session_state.get("chosen_actions", {}).get(branch_act)
        if action_id:
            consequences.append(BRANCH_CONSEQUENCES[action_id][text_key])
    if consequences:
        return " ".join(consequences)
    return "玩家尚未改变时间线。" if language == "zh" else "No player-created divergence yet."


def ending_for_state() -> dict:
    choices = st.session_state.get("chosen_actions", {})
    if choices.get(3) == "wait_opening":
        return ENDINGS["liu_bang_falls"]
    if choices.get(2) == "public_challenge" and choices.get(3) == "intervene":
        return ENDINGS["blood_in_tent"]
    if choices.get(2) == "seek_ally" and choices.get(3) == "create_exit":
        return ENDINGS["new_compact"]
    if choices.get(3) == "create_exit":
        return ENDINGS["historical_escape"]
    return ENDINGS["costly_survival"]


def friendly_answer(answer: str, sources: list[dict], language: str,
                    show_diagnostics: bool) -> str:
    if show_diagnostics:
        return answer
    source_numbers = {doc["id"]: index for index, doc in enumerate(sources, start=1)}

    def replace_citation_group(match: re.Match) -> str:
        ids = re.findall(r"hm_\d+", match.group(1), flags=re.IGNORECASE)
        numbers = [source_numbers[citation.casefold()] for citation in ids
                   if citation.casefold() in source_numbers]
        if not numbers:
            return ""
        if language == "zh":
            return "〔" + "、".join(f"证据 {number}" for number in numbers) + "〕"
        return "[" + ", ".join(f"Evidence {number}" for number in numbers) + "]"

    return re.sub(
        r"\[((?:hm_\d+)(?:\s*,\s*hm_\d+)*)\]",
        replace_citation_group,
        answer,
        flags=re.IGNORECASE,
    )


@st.cache_data(show_spinner=False)
def cached_documents() -> list[dict]:
    return load_documents()


@st.cache_data(show_spinner=False)
def cached_scene_art() -> dict[int, str]:
    """Load the small, original SVG scene illustrations for inline animation."""
    return {act_number: path.read_text(encoding="utf-8") for act_number, path in SCENE_ART_PATHS.items()}


documents = cached_documents()
scene_art = cached_scene_art()
st.session_state.setdefault("current_act", 1)
st.session_state.setdefault("max_unlocked_act", 1)
st.session_state.setdefault("answers_by_context", {})
st.session_state.setdefault("accepted_answers", {})

with st.sidebar:
    language_choice = st.radio(
        COPY["en"]["language"], ("English", "中文"), horizontal=True, key="language_choice",
        on_change=mark_language_change,
    )
    language = "zh" if language_choice == "中文" else "en"
    t = COPY[language]
    if st.session_state.pop("language_changed", False):
        st.toast(t["language_ready"])
    st.header(t["game_state"])
    role_labels = {role_name(value, language): value for value in ROLES}
    current_role = st.session_state.get("game_role", ROLES[0])
    selected_role_label = st.selectbox(
        t["player_role"], list(role_labels), index=ROLES.index(current_role),
        key=f"player_role_label_{language}",
    )
    role = role_labels[selected_role_label]
    if st.session_state.get("game_role") != role:
        reset_decisions(role)
    act = st.session_state["current_act"]
    with st.popover(t["advanced"], use_container_width=True):
        method_labels = list(METHOD_LABELS[language].values())
        selected_method_label = st.selectbox(
            t["retrieval"], method_labels, index=3,
            key=f"retrieval_method_label_{language}",
        )
        method = next(
            value for value, label in METHOD_LABELS[language].items()
            if label == selected_method_label
        )
        st.caption(METHOD_DESCRIPTIONS[language][method])
        st.caption(t["retrieval_help"])
        provider_labels = {
            t["provider_offline"]: "offline",
            t["provider_openai"]: "openai",
        }
        selected_provider_label = st.selectbox(
            t["provider"], list(provider_labels),
            index=1 if os.getenv("LLM_PROVIDER", "offline") == "openai" else 0,
            key=f"answer_provider_label_{language}",
        )
        provider = provider_labels[selected_provider_label]
        provider_guide = PROVIDER_GUIDE[language]
        st.markdown(
            f'<div class="mode-guide">{provider_guide["offline"]}<br><br>'
            f'{provider_guide["openai"]}<span class="shared">'
            f'{provider_guide["shared"]}</span></div>',
            unsafe_allow_html=True,
        )
        variant = st.radio(
            t["prompt_style"], ("immersive", "concise"), horizontal=True, key="prompt_style",
            format_func=lambda value: STYLE_LABELS[language][value],
        )
        st.caption(STYLE_DESCRIPTIONS[language][variant])
        st.caption(t["style_help"])
        show_diagnostics = st.checkbox(
            t["diagnostics"], value=False, key="show_diagnostics",
            help=t["diagnostics_help"],
        )
        session_api_key = ""
        if provider == "openai":
            session_api_key = st.text_input(
                t["api_key"], type="password", key="session_openai_api_key",
                placeholder="sk-…", help=t["api_key_help"],
            ).strip()
            st.markdown(f"**{t['persist_key']}**")
            st.caption(t["persist_key_help"])
            st.code("OPENAI_API_KEY=your-key\nLLM_PROVIDER=openai", language="bash")
    openai_sdk_ready = importlib.util.find_spec("openai") is not None
    if provider == "openai" and not openai_sdk_ready:
        st.error(t["sdk_missing"])
    elif provider == "openai" and session_api_key:
        st.success(t["api_key_ready"])
    elif provider == "openai" and os.getenv("OPENAI_API_KEY"):
        st.info(t["env_key_ready"])
    elif provider == "openai":
        st.warning(t["missing_key"])
    elif provider == "offline":
        st.info(t["offline_note"])
    eligible = get_eligible_docs(documents, role, act)
    st.divider()
    st.markdown(f"**{t['knowledge']}**")
    st.markdown(f"### {len(eligible)} {t['knowledge_unit']}")
    st.caption(t["knowledge_note"])
    if show_diagnostics:
        st.caption(f"Eligible corpus: {len(eligible)} / {len(documents)} documents")

if HERO_PATH.exists():
    st.image(str(HERO_PATH))
st.markdown(f'<div class="hero-kicker">{t["kicker"]}</div>', unsafe_allow_html=True)
st.title(t["title"])
st.markdown(f'<div class="hero-subtitle">{t["subtitle"]}</div><div class="era-rule"></div>', unsafe_allow_html=True)

with st.expander(t["start_here"], expanded=False):
    intro_columns = st.columns(3)
    intro_cards = [
        (t["setting"], t["setting_title"], t["setting_body"]),
        (t["stakes"], t["stakes_title"], t["stakes_body"]),
        (t["how"], t["how_title"], t["how_body"]),
    ]
    for column, (eyebrow, title, body) in zip(intro_columns, intro_cards):
        with column:
            st.markdown(
                f'<div class="paper-card"><div class="eyebrow">{eyebrow}</div><h4>{title}</h4><p>{body}</p></div>',
                unsafe_allow_html=True,
            )

if ACT_TRIPTYCH_PATH.exists():
    with st.expander(t["story_map"]):
        st.image(str(ACT_TRIPTYCH_PATH))
        st.markdown(f'<div class="stat-note">{t["chapter_art_caption"]}</div>', unsafe_allow_html=True)
st.subheader(t["choose_act"])
st.caption(t["choose_act_help"])
timeline = st.columns(3)
for index, column in enumerate(timeline, start=1):
    with column:
        label = (
            f"Act {index} · {ACT_LABELS[language][index]}"
            if language == "en" else f"第 {index} 幕 · {ACT_LABELS[language][index]}"
        )
        st.button(
            label, key=f"main_act_{index}",
            type="primary" if index == act else "secondary",
            disabled=index > st.session_state["max_unlocked_act"],
            on_click=change_act, args=(index,),
        )
if st.session_state["max_unlocked_act"] < 3:
    st.markdown(
        f'<div class="unlock-note"><span>锁</span><small>{t["unlock_note"]}</small></div>',
        unsafe_allow_html=True,
    )

act_transition = st.session_state.get("act_transition")
if act_transition:
    transition_act = act_transition["to"]
    transition_seal = {1: "壹", 2: "贰", 3: "叁"}[transition_act]
    transition_title = (
        f"Entering Act {transition_act} · {ACT_LABELS[language][transition_act]}"
        if language == "en"
        else f"进入第 {transition_act} 幕 · {ACT_LABELS[language][transition_act]}"
    )
    st.markdown(
        f'<div class="act-transition"><span class="transition-seal">{transition_seal}</span>'
        f'<div><strong>{transition_title}</strong><small>{t["act_transition_detail"]}</small></div></div>',
        unsafe_allow_html=True,
    )

game_tab, compare_tab, monitor_tab, about_tab = st.tabs(
    [t["tab_play"], t["tab_compare"], t["tab_monitor"], t["tab_about"]]
)

with game_tab:
    scene_label = f"Act {act} · {ACT_LABELS[language][act]}" if language == "en" else f"第 {act} 幕 · {ACT_LABELS[language][act]}"
    st.markdown(
        f'<div class="scene-card scene-act-{act}"><div class="scene-copy">'
        f'<b>{scene_label}</b><p>{scene_for_state(language, act)}</p></div>'
        f'<div class="scene-sigil" aria-hidden="true">{scene_art[act]}</div></div>',
        unsafe_allow_html=True,
    )
    info = ROLE_INFO[role]
    title_key = "zh_title" if language == "zh" else "en_title"
    body_key = "zh_body" if language == "zh" else "en_body"
    goal_key = "zh_goal" if language == "zh" else "en_goal"
    role_mark = info["mark"] if language == "zh" else "·".join(part[0] for part in role.split())
    st.markdown(
        f'<div class="role-card"><div class="eyebrow">{t["you_are"]}</div>'
        f'<h3>{role_mark} · {role_name(role, language)}</h3>'
        f'<div><i>{info[title_key]}</i></div><p>{info[body_key]}</p>'
        f'<p class="role-goal">{t["your_goal"]}: {info[goal_key]}</p></div>',
        unsafe_allow_html=True,
    )
    chosen_action_id = st.session_state["chosen_actions"].get(act)
    answer_context = f"{language}:{role}:{act}:{method}:{variant}:{provider}"
    stored_answer = st.session_state["answers_by_context"].get(answer_context)
    accepted_answer = st.session_state["accepted_answers"].get(answer_context, False)
    question_key = f"player_question_{language}_{role}_{act}"
    current_step = (
        1 if not chosen_action_id else 2 if not stored_answer else 4 if accepted_answer else 3
    )
    step_labels = [t["step_action"], t["step_investigate"], t["step_resolve"]]
    step_markup = []
    for step_number, step_label in enumerate(step_labels, start=1):
        status = "complete" if step_number < current_step else "active" if step_number == current_step else "locked"
        step_markup.append(
            f'<div class="flow-step {status}"><span class="step-number">{step_number}</span>'
            f'<span>{step_label}</span></div>'
        )
    st.markdown(f'<div class="flow-steps">{"".join(step_markup)}</div>', unsafe_allow_html=True)
    feedback_notice = st.session_state.pop("feedback_notice", None)
    if feedback_notice == "accepted":
        st.toast(t["saved"])
    elif feedback_notice == "revised":
        st.info(t["revision_ready"])

    if not chosen_action_id:
        st.markdown('<div class="guided-panel">', unsafe_allow_html=True)
        st.subheader(t["your_move"])
        st.caption(t["move_help"])
        for action in ACTIONS[act]:
            label_key = "label_zh" if language == "zh" else "label_en"
            detail_key = "detail_zh" if language == "zh" else "detail_en"
            seal_key = "seal_zh" if language == "zh" else "seal_en"
            with st.container(border=True):
                st.markdown(
                    f'<div class="action-row"><span class="seal-icon">{action[seal_key]}</span>'
                    f'<div><p>{action[detail_key]}</p><span class="risk-tag {action["risk"]}">'
                    f'{RISK_LABELS[language][action["risk"]]}</span></div></div>',
                    unsafe_allow_html=True,
                )
                st.button(
                    action[label_key], key=f"action_{role}_{act}_{action['id']}",
                    use_container_width=True, on_click=take_action, args=(act, action["id"]),
                )
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        chosen_action = action_by_id(act, chosen_action_id)
        label_key = "label_zh" if language == "zh" else "label_en"
        outcome_key = "outcome_zh" if language == "zh" else "outcome_en"
        st.markdown(
            f'<div class="chosen-summary"><strong>{t["chosen_move"]} · '
            f'{chosen_action[label_key]}</strong><p>{chosen_action[outcome_key]}</p></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="state-chips"><span>{t["room_tension"]} · '
            f'{st.session_state["room_tension"]}</span><span>{t["influence"]} · '
            f'{st.session_state["player_influence"]}</span></div>',
            unsafe_allow_html=True,
        )

        if not stored_answer:
            st.markdown('<div class="guided-panel">', unsafe_allow_html=True)
            st.subheader(t["try_asking"])
            st.caption(t["recommended_lead"])
            st.session_state.setdefault(question_key, SUGGESTED[language][act][0])
            other_leads_key = f"other_leads_open_{language}_{role}_{act}"
            st.button(
                t["other_leads"], key=f"toggle_{other_leads_key}",
                use_container_width=True, on_click=toggle_panel, args=(other_leads_key,),
            )
            if st.session_state.get(other_leads_key, False):
                with st.container(border=True):
                    for suggestion_index, suggestion in enumerate(
                        SUGGESTED[language][act][1:], start=2,
                    ):
                        st.button(
                            suggestion,
                            key=f"suggestion_{language}_{act}_{suggestion_index}",
                            on_click=choose_question,
                            args=(question_key, suggestion, other_leads_key),
                            use_container_width=True,
                        )
            with st.form(f"ask_form_{role}_{act}_{language}", clear_on_submit=False):
                question = st.text_input(t["ask_gm"], key=question_key)
                submitted = st.form_submit_button(t["ask"], type="primary", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
            if submitted and question.strip():
                result = answer_question(
                    question, role, act, method=method, variant=variant,
                    provider=provider, language=language, api_key=session_api_key,
                    branch_context=branch_context_for_state(language, act),
                )
                query_id = log_query(
                    question, role, act, method, result["provider"],
                    [doc["id"] for doc in result["documents"]], result["latency_ms"],
                    result["spoiler_blocked"],
                )
                saved_answers = dict(st.session_state["answers_by_context"])
                saved_answers[answer_context] = {
                    "question": question, "result": result, "query_id": query_id,
                }
                st.session_state["answers_by_context"] = saved_answers
                st.session_state["last_query_id"] = query_id
                st.rerun()
        else:
            result = stored_answer["result"]
            # Preserve the last form value while the form is collapsed after an answer.
            # This also keeps Streamlit's widget-state transition stable across acts.
            st.session_state[question_key] = stored_answer["question"]
            st.markdown('<div class="guided-panel">', unsafe_allow_html=True)
            meta = f"{t['mode']}: {result['provider']}"
            if show_diagnostics:
                meta += f" · {result['latency_ms']} ms"
            if result["spoiler_blocked"]:
                meta += f" · {t['guard']}"
            if accepted_answer:
                st.markdown(
                    f'<div class="resolution-card"><span>定</span><div>'
                    f'<strong>{t["accepted_title"]}</strong><small>{t["accepted_body"]}</small>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
                answer_surface = st.expander(t["review_accepted"], expanded=False)
            else:
                answer_surface = st.container()
            with answer_surface:
                mode_label = t["provider_openai"] if result["provider"] == "openai" else t["provider_offline"]
                st.markdown(f'<div class="gm-mode-kicker">{mode_label}</div>', unsafe_allow_html=True)
                st.markdown(f"#### {t['gm']}")
                st.write(friendly_answer(result["answer"], result["documents"], language, show_diagnostics))
                render_provider_result(result, t, show_diagnostics)
                st.caption(meta)

            with st.expander(t["evidence"]):
                for evidence_number, doc in enumerate(result["documents"], start=1):
                    evidence_title_key = "title_zh" if language == "zh" else "title"
                    evidence_text_key = "text_zh" if language == "zh" else "text"
                    st.markdown(f"**{t['clue']} {evidence_number} · {doc[evidence_title_key]}**")
                    st.write(doc[evidence_text_key])
                    if show_diagnostics:
                        st.caption(f"{doc['id']} · score {doc['_score']:.3f}")
                if show_diagnostics:
                    st.caption(t["score_help"])

            feedback_key = f"{language}_{role}_{act}_{stored_answer['query_id']}"
            if not accepted_answer:
                st.markdown(
                    f'<div class="feedback-question"><span>评</span><div><strong>{t["useful"]}</strong>'
                    f'<small>{t["feedback_hint"]}</small></div></div>',
                    unsafe_allow_html=True,
                )
                yes, no = st.columns(2)
                yes.button(
                    t["feedback_yes"], key=f"feedback_yes_{feedback_key}",
                    help=t["feedback_yes_help"], use_container_width=True,
                    on_click=accept_answer,
                    args=(answer_context, stored_answer["query_id"], act),
                )
                no.button(
                    t["feedback_no"], key=f"feedback_no_{feedback_key}",
                    help=t["feedback_no_help"], use_container_width=True,
                    on_click=revise_answer,
                    args=(
                        answer_context, stored_answer["query_id"], question_key,
                        stored_answer["question"],
                    ),
                )
                if result["provider"].startswith("offline-fallback"):
                    st.button(
                        t["retry_ai"], key=f"retry_ai_{feedback_key}",
                        use_container_width=True, on_click=clear_answer, args=(answer_context,),
                    )

            branch = BRANCH_CONSEQUENCES[chosen_action_id]
            branch_title_key = "title_zh" if language == "zh" else "title_en"
            branch_text_key = "text_zh" if language == "zh" else "text_en"
            branch_class = "diverged" if branch["track"] == "diverged" else "historical"
            if accepted_answer:
                st.markdown(
                    f'<div class="branch-card {branch_class}"><div class="branch-kicker">'
                    f'{t["branch_heading"]} · {TRACK_LABELS[language][branch["track"]]}</div>'
                    f'<strong>{branch[branch_title_key]}</strong><p>{branch[branch_text_key]}</p>'
                    f'<p class="branch-note">{t["branch_note"]}</p></div>',
                    unsafe_allow_html=True,
                )
                if act < 3:
                    st.button(
                        t["continue_story"].format(act=act + 1), type="primary",
                        key=f"continue_to_act_{act + 1}", use_container_width=True,
                        on_click=advance_act, args=(act + 1,),
                    )
                else:
                    ending = ending_for_state()
                    ending_title_key = "title_zh" if language == "zh" else "title_en"
                    ending_text_key = "text_zh" if language == "zh" else "text_en"
                    st.markdown(
                        f'<div class="ending-card"><div class="branch-kicker">'
                        f'{t["ending_heading"]} · {TRACK_LABELS[language][ending["track"]]}</div>'
                        f'<h3>{ending[ending_title_key]}</h3><p>{ending[ending_text_key]}</p>'
                        f'<p class="branch-note">{t["finale"]}</p></div>',
                        unsafe_allow_html=True,
                    )
                with st.expander(t["know"]):
                    knowledge_title_key = "title_zh" if language == "zh" else "title"
                    for doc in eligible[-10:]:
                        prefix = f"[{doc['id']}] " if show_diagnostics else ""
                        st.markdown(f"- {prefix}{doc[knowledge_title_key]}")
            st.markdown("</div>", unsafe_allow_html=True)

        with st.expander(t["session_options"]):
            st.markdown(t["workflow_text"])
            if st.session_state["action_history"]:
                st.markdown(f"**{t['action_log']}**")
                history_label_key = "label_zh" if language == "zh" else "label_en"
                for entry in st.session_state["action_history"]:
                    history_action = action_by_id(entry["act"], entry["action_id"])
                    history_act = f"Act {entry['act']}" if language == "en" else f"第 {entry['act']} 幕"
                    st.markdown(f"- **{history_act}** · {history_action[history_label_key]}")
            st.button(
                t["reset_game"], key="reset_decisions_button",
                on_click=reset_decisions, args=(role,),
            )

with compare_tab:
    st.subheader(t["compare_title"])
    st.caption(t["compare_body"])
    compare_context = f"{language}:{act}"
    if st.session_state.get("compare_context") != compare_context:
        st.session_state["compare_question"] = SUGGESTED[language][act][0]
        st.session_state["compare_context"] = compare_context
    st.markdown(f"**{t['compare_examples']}**")
    st.caption(t["compare_help"])
    compare_suggestion_columns = st.columns(3)
    for suggestion_index, (column, suggestion) in enumerate(
        zip(compare_suggestion_columns, SUGGESTED[language][act]), start=1,
    ):
        with column:
            st.button(
                suggestion, key=f"compare_suggestion_{language}_{act}_{suggestion_index}",
                on_click=choose_compare_question, args=(suggestion,),
            )
    compare_question = st.text_input(t["compare_question"], key="compare_question")
    left_role, right_role = st.columns(2)
    with left_role:
        first_role_label = st.selectbox(
            t["left_role"], list(role_labels), index=0,
            key=f"left_role_label_{language}",
        )
        first_role = role_labels[first_role_label]
    with right_role:
        second_role_label = st.selectbox(
            t["right_role"], list(role_labels), index=3,
            key=f"right_role_label_{language}",
        )
        second_role = role_labels[second_role_label]
    if st.button(t["compare"], type="primary"):
        results = [
            answer_question(
                compare_question, selected_role, act, method=method,
                variant=variant, provider=provider, language=language,
                api_key=session_api_key,
            )
            for selected_role in (first_role, second_role)
        ]
        for column, selected_role, result in zip(st.columns(2), (first_role, second_role), results):
            with column:
                st.markdown(f"### {role_name(selected_role, language)}")
                mode_label = (
                    t["provider_openai"]
                    if result["provider"] == "openai"
                    else t["provider_offline"]
                )
                st.markdown(
                    f'<div class="gm-mode-kicker">{mode_label}</div>',
                    unsafe_allow_html=True,
                )
                st.write(friendly_answer(result["answer"], result["documents"], language, show_diagnostics))
                render_provider_result(result, t, show_diagnostics)
                if show_diagnostics:
                    st.caption(t["retrieved"] + ": " + ", ".join(doc["id"] for doc in result["documents"]))
                else:
                    st.caption(f"{len(result['documents'])} {t['sources_used']}")

with monitor_tab:
    st.subheader(t["monitor_title"])
    records = rows()
    if not records:
        st.info(t["monitor_empty"])
    else:
        frame = pd.DataFrame(records)
        frame["created_at"] = pd.to_datetime(frame["created_at"])
        frame["day"] = frame["created_at"].dt.date.astype(str)
        positive = frame["feedback"].dropna()
        metrics = st.columns(4)
        metrics[0].metric(t["queries"], len(frame))
        metrics[1].metric(t["latency"], f"{frame['latency_ms'].mean():.0f} ms")
        metrics[2].metric(t["positive"], f"{positive.mean() * 100:.0f}%" if len(positive) else "n/a")
        metrics[3].metric(t["blocks"], int(frame["spoiler_blocked"].sum()))
        row1 = st.columns(2)
        with row1[0]:
            st.markdown(f"**{t['charts'][0]}**")
            st.bar_chart(frame.groupby("day").size().rename("queries"))
        with row1[1]:
            st.markdown(f"**{t['charts'][1]}**")
            st.line_chart(frame.groupby("day")["latency_ms"].mean())
        row2 = st.columns(2)
        with row2[0]:
            st.markdown(f"**{t['charts'][2]}**")
            st.bar_chart(frame.groupby("role").size().rename("queries"))
        with row2[1]:
            st.markdown(f"**{t['charts'][3]}**")
            st.bar_chart(frame.groupby("act").size().rename("queries"))
        row3 = st.columns(2)
        with row3[0]:
            st.markdown(f"**{t['charts'][4]}**")
            st.bar_chart(frame.groupby("method").size().rename("queries"))
        with row3[1]:
            st.markdown(f"**{t['charts'][5]}**")
            feedback_labels = frame["feedback"].map({1.0: "positive", 0.0: "negative"}).fillna("unrated")
            st.bar_chart(feedback_labels.value_counts())
        st.dataframe(frame.sort_values("created_at", ascending=False))

with about_tab:
    st.subheader(t["about_title"])
    st.markdown(t["about_text"])
    with st.expander(t["setup"]):
        st.code(
            "cp .env.example .env\n"
            "# Edit .env and set:\n"
            "LLM_PROVIDER=openai\n"
            "OPENAI_API_KEY=your-key\n"
            "OPENAI_MODEL=gpt-4.1-mini",
            language="bash",
        )
    reference_links = (
        "[史料原文：中国哲学书电子化计划](https://ctext.org/shiji/xiang-yu-ben-ji) · "
        "[原文版本：维基文库](https://zh.wikisource.org/wiki/%E5%8F%B2%E8%A8%98/%E5%8D%B7007) · "
        "[故事背景：维基百科](https://zh.wikipedia.org/wiki/%E9%B8%BF%E9%97%A8%E5%AE%B4) · "
        "[英文简介](https://en.wikipedia.org/wiki/Feast_at_Hong_Gate)"
        if language == "zh"
        else
        "[Primary text: Chinese Text Project](https://ctext.org/shiji/xiang-yu-ben-ji) · "
        "[Source edition: Wikisource](https://zh.wikisource.org/wiki/%E5%8F%B2%E8%A8%98/%E5%8D%B7007) · "
        "[Story overview (Chinese)](https://zh.wikipedia.org/wiki/%E9%B8%BF%E9%97%A8%E5%AE%B4) · "
        "[Story overview (English)](https://en.wikipedia.org/wiki/Feast_at_Hong_Gate)"
    )
    st.markdown(reference_links)
