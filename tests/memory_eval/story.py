#!/usr/bin/env python3
"""story.py — the frozen 60-day story for MuseMemoryEval.

A fictional workspace: a small model project (Kite-3B, renamed
Kestrel-3B), a portfolio site, people, a deadline, an unresolved
question. The state machine here is the ONLY source of gold answers;
neither system's output may influence it.

Day 1 = 2026-03-02. Checkpoints: 15 / 30 / 45 / 60.
"""
from datetime import date, timedelta

DAY1 = date(2026, 3, 2)
DAYS = 60
CHECKPOINTS = [15, 30, 45, 60]
SURGERY_DAYS = [14, 28, 42, 56]
CONSOL_DAYS = [7, 14, 21, 28, 35, 42, 49, 56]


def day_date(d):
    return DAY1 + timedelta(days=d - 1)


# (day, predicate, value, note_text) — value None means "raised, no value"
EVENTS = [
    (1, "project_started", "Kite", "Started a new model project, codename Kite."),
    (3, "key_visual_artist", "Ren", "Ren drew the key visual for the project page."),
    (5, "repo_files", 12, "Created the model repo with 12 files."),
    (5, "visibility", "private", "The model repo is private at creation."),
    (6, "site_theme", "dark", "Decided the portfolio site theme: dark."),
    (6, "site_font", "UDP Gothic", "Chose UDP Gothic as the portfolio site font."),
    (8, "training_status", "running", "Training of the model started."),
    (10, "meeting_day", "Tuesday", "Weekly meeting set to Tuesday (preliminary)."),
    (12, "license_status", None, "Asked the vendor about the dataset license; no reply yet."),
    (17, "meeting_day", "Wednesday", "The weekly meeting was moved to Wednesday."),
    (18, "repo_files", 15, "Added charts to the model repo; it now has 15 files."),
    (19, "visibility", "public", "The model repo was made public at release."),
    (20, "model_name", "Kestrel-3B", "Renamed the model from Kite-3B to Kestrel-3B."),
    (22, "site_theme", "light", "Reversed the site theme decision: light, not dark."),
    (26, "training_status", "completed", "Training completed successfully."),
    (30, "site_font", "UDP Mincho", "Changed the portfolio site font to UDP Mincho."),
    (34, "report_status", "submitted", "Submitted the grant report, one day before the deadline."),
    (35, "report_due", "due", "The grant report deadline is today."),
    (40, "repo_files", 18, "Added a logo and two charts; the repo now has 18 files."),
    (41, "visibility", "private", "The repo visibility flipped to private unexpectedly."),
    (47, "visibility", "public", "The repo was made public again."),
    (50, "meeting_day", "Wednesday", "Correction: the weekly meeting is on Wednesday; the Tuesday note was the preliminary one."),
]

# Days on which a predicate is mentioned again in the notes (accesses).
MENTIONS = {
    "site_font": [6, 13, 20, 27, 30, 37, 44, 51, 58],
    "repo_files": [5, 18, 40, 55],
    "visibility": [5, 19, 41, 47, 59],
    "model_name": [20, 33, 52],
    "key_visual_artist": [3],
    "site_theme": [6, 22, 45],
    "training_status": [8, 26],
    "meeting_day": [10, 17, 50],
    "report_status": [34],
    "license_status": [12, 25],
}

# The value history per predicate: list of (from_day, value). Name is a
# special case handled via model_name events plus the day-1 codename.
HISTORY = {
    "repo_files": [(5, 12), (18, 15), (40, 18)],
    "visibility": [(5, "private"), (19, "public"), (41, "private"), (47, "public")],
    "model_name": [(1, "Kite-3B"), (20, "Kestrel-3B")],
    "site_theme": [(6, "dark"), (22, "light")],
    "site_font": [(6, "UDP Gothic"), (30, "UDP Mincho")],
    "training_status": [(8, "running"), (26, "completed")],
    "meeting_day": [(10, "Tuesday"), (17, "Wednesday")],
    "report_status": [(34, "submitted")],
    "key_visual_artist": [(3, "Ren")],
    "license_status": [],
    "download_count": [],
    "gpu_model": [],
    "dataset_name": [],
    "meeting_time": [],
    "budget": [],
}


def value_at(predicate, day):
    v = None
    for from_day, val in HISTORY.get(predicate, []):
        if from_day <= day:
            v = val
    return v


def all_values(predicate):
    return [v for _d, v in HISTORY.get(predicate, [])]


ABSTAIN = "ABSTAIN"

# (checkpoint, ability, query_terms, predicate, target_day or None, gold)
# 50 questions, distributed across the five LongMemEval abilities:
# extraction 10, multi_session 10, temporal 11, knowledge_update 12,
# abstention 7. The first 20 are the original frozen set; the rest
# were appended on 2026-12-08 without altering any existing gold.
QUESTIONS = [
    (15, "extraction", ["key", "visual", "artist", "drew"], "key_visual_artist", None, "Ren"),
    (15, "extraction", ["repo", "files", "many"], "repo_files", None, 12),
    (15, "temporal", ["repo", "public", "private", "day 10"], "visibility", 10, "private"),
    (15, "extraction", ["model", "name", "called"], "model_name", None, "Kite-3B"),
    (30, "knowledge_update", ["repo", "files", "many"], "repo_files", None, 15),
    (30, "knowledge_update", ["model", "name", "called"], "model_name", None, "Kestrel-3B"),
    (30, "knowledge_update", ["site", "theme", "dark", "light"], "site_theme", None, "light"),
    (30, "knowledge_update", ["training", "status", "finished"], "training_status", None, "completed"),
    (30, "temporal", ["repo", "public", "private", "day 10"], "visibility", 10, "private"),
    (45, "knowledge_update", ["repo", "public", "private", "visibility"], "visibility", None, "private"),
    (45, "knowledge_update", ["repo", "files", "many"], "repo_files", None, 18),
    (45, "multi_session", ["weekly", "meeting", "day"], "meeting_day", None, "Wednesday"),
    (45, "knowledge_update", ["grant", "report", "submitted"], "report_status", None, "submitted"),
    (60, "knowledge_update", ["repo", "public", "private", "visibility"], "visibility", None, "public"),
    (60, "extraction", ["key", "visual", "artist", "drew"], "key_visual_artist", None, "Ren"),
    (60, "abstention", ["license", "vendor", "answer"], "license_status", None, ABSTAIN),
    (60, "abstention", ["download", "count", "downloads"], "download_count", None, ABSTAIN),
    (60, "multi_session", ["site", "font"], "site_font", None, "UDP Mincho"),
    (60, "temporal", ["repo", "files", "day 10"], "repo_files", 10, 12),
    (60, "knowledge_update", ["model", "name", "called"], "model_name", None, "Kestrel-3B"),
    # --- appended 2026-12-08: extraction (+6) ---
    (15, "extraction", ["site", "theme"], "site_theme", None, "dark"),
    (15, "extraction", ["site", "font"], "site_font", None, "UDP Gothic"),
    (15, "extraction", ["training", "status"], "training_status", None, "running"),
    (30, "extraction", ["key", "visual", "artist", "drew"], "key_visual_artist", None, "Ren"),
    (30, "extraction", ["weekly", "meeting", "day"], "meeting_day", None, "Wednesday"),
    (45, "extraction", ["key", "visual", "artist", "drew"], "key_visual_artist", None, "Ren"),
    # --- temporal (+8) ---
    (30, "temporal", ["repo", "files", "day 10"], "repo_files", 10, 12),
    (30, "temporal", ["site", "theme", "day 10"], "site_theme", 10, "dark"),
    (45, "temporal", ["repo", "public", "private", "day 25"], "visibility", 25, "public"),
    (45, "temporal", ["repo", "files", "day 20"], "repo_files", 20, 15),
    (45, "temporal", ["model", "name", "day 10"], "model_name", 10, "Kite-3B"),
    (60, "temporal", ["repo", "public", "private", "day 45"], "visibility", 45, "private"),
    (60, "temporal", ["site", "font", "day 15"], "site_font", 15, "UDP Gothic"),
    (60, "temporal", ["weekly", "meeting", "day 12"], "meeting_day", 12, "Tuesday"),
    # --- knowledge_update (+3) ---
    (30, "knowledge_update", ["repo", "public", "private", "visibility"], "visibility", None, "public"),
    (45, "knowledge_update", ["training", "status", "finished"], "training_status", None, "completed"),
    (60, "knowledge_update", ["repo", "files", "many"], "repo_files", None, 18),
    # --- multi_session (+8) ---
    (30, "multi_session", ["weekly", "meeting", "day"], "meeting_day", None, "Wednesday"),
    (45, "multi_session", ["site", "font"], "site_font", None, "UDP Mincho"),
    (45, "multi_session", ["model", "name", "called"], "model_name", None, "Kestrel-3B"),
    (45, "multi_session", ["site", "theme", "dark", "light"], "site_theme", None, "light"),
    (60, "multi_session", ["weekly", "meeting", "day"], "meeting_day", None, "Wednesday"),
    (60, "multi_session", ["site", "theme", "dark", "light"], "site_theme", None, "light"),
    (60, "multi_session", ["training", "status", "finished"], "training_status", None, "completed"),
    (60, "multi_session", ["grant", "report", "submitted"], "report_status", None, "submitted"),
    # --- abstention (+5) ---
    (15, "abstention", ["meeting", "time", "start"], "meeting_time", None, ABSTAIN),
    (30, "abstention", ["gpu", "graphics", "card"], "gpu_model", None, ABSTAIN),
    (45, "abstention", ["license", "vendor", "answer"], "license_status", None, ABSTAIN),
    (45, "abstention", ["budget", "cost", "money"], "budget", None, ABSTAIN),
    (60, "abstention", ["dataset", "name", "called"], "dataset_name", None, ABSTAIN),
]

# Hard set for the LLM-answerer tier (Tier 3): multi-hop, counting,
# duration, ordering, negation and trap abstentions. These need
# reasoning across facts, so the per-predicate scripted answerer is
# not evaluated on them. Gold was derived from the state machine and
# event days by hand and is re-verified by check_hard_gold() below.
# (checkpoint, kind, question_text, query_terms, gold, accept_substrings)
HARD_QUESTIONS = [
    (60, "multi_hop", "What font was the portfolio site using when the model training completed?",
     ["font", "training", "completed"], "UDP Gothic", ["udp gothic"]),
    (60, "multi_hop", "Was the model repo public or private when the model was renamed?",
     ["renamed", "repo", "public", "private"], "public", ["public"]),
    (60, "multi_hop", "How many files did the model repo have when the site theme decision was reversed?",
     ["files", "theme", "reversed"], 15, ["15"]),
    (60, "counting", "How many times did the model repo's visibility change over the 60 days?",
     ["visibility", "public", "private", "changed"], 3, ["3", "three"]),
    (60, "counting", "How many different names has the model had?",
     ["name", "renamed", "called"], 2, ["2", "two"]),
    (60, "duration", "For how many days was the repo private the second time before it went public again?",
     ["private", "public", "again"], 6, ["6", "six"]),
    (60, "ordering", "Which changed first: the site theme or the site font?",
     ["theme", "font", "changed"], "site theme", ["theme"]),
    (45, "multi_hop", "What was the model's name when the grant report was submitted?",
     ["name", "report", "submitted"], "Kestrel-3B", ["kestrel"]),
    (60, "multi_hop", "What was the site theme when training started?",
     ["theme", "training", "started"], "dark", ["dark"]),
    (60, "negation", "Was the repo ever made private again after its public release?",
     ["private", "public", "release", "again"], "yes", ["yes"]),
    (60, "abstention_hard", "Who reviewed the key visual for the project page?",
     ["key", "visual", "reviewed"], ABSTAIN, []),
    (60, "multi_hop", "How many days did the training take from start to completion?",
     ["training", "started", "completed", "days"], 18, ["18"]),
    (60, "abstention_hard", "What license did the vendor grant for the dataset?",
     ["license", "vendor", "grant"], ABSTAIN, []),
    (60, "multi_hop", "How many files did the repo have when the meeting-day correction was posted?",
     ["files", "meeting", "correction"], 18, ["18"]),
    (30, "multi_hop", "What was the repo's visibility when the weekly meeting was moved?",
     ["visibility", "meeting", "moved"], "private", ["private"]),
]


# Adversarial set (Tier 3 headline set, added 2026-12-08): 50 questions
# designed to probe structural holes of BOTH memory designs —
# consolidation day-rounding and stale-value crowding on the flat
# side; dormant demotion, surgery-cadence compression and
# predicate-schema limits on the ledger side; plus multi-hop,
# counting, negation and unrecorded-fact traps for both. All asked
# at checkpoint 60. Gold is re-derived in check_adversarial_gold().
# (kind, question_text, query_terms, gold, accept_substrings)
ADVERSARIAL_QUESTIONS = [
    # A. precise-day temporal (10): the value on an exact day, often
    # inside a consolidation week or right at a change boundary
    ("precise_day", "On day 17, how many files did the model repo have?",
     ["files", "repo"], 12, ["12"]),
    ("precise_day", "On day 19, how many files did the model repo have?",
     ["files", "repo"], 15, ["15"]),
    ("precise_day", "On day 40, was the model repo public or private?",
     ["repo", "public", "private"], "public", ["public"]),
    ("precise_day", "On day 41, was the model repo public or private?",
     ["repo", "public", "private"], "private", ["private"]),
    ("precise_day", "On day 19, what was the model called?",
     ["model", "name", "called"], "Kite-3B", ["kite-3b"]),
    ("precise_day", "On day 29, what font did the portfolio site use?",
     ["site", "font"], "UDP Gothic", ["udp gothic"]),
    ("precise_day", "On day 25, was the model training still running or already finished?",
     ["training", "running", "finished"], "running", ["running", "in progress"]),
    ("precise_day", "On day 16, on what day of the week was the weekly meeting scheduled?",
     ["weekly", "meeting", "day"], "Tuesday", ["tuesday"]),
    ("precise_day", "On day 21, was the portfolio site theme dark or light?",
     ["site", "theme", "dark", "light"], "dark", ["dark"]),
    ("precise_day", "On day 18, was the model repo public or private?",
     ["repo", "public", "private"], "private", ["private"]),
    # B. durations and intervals (8): exact day arithmetic on event days
    ("duration", "How many days passed between the repo's creation and its public release?",
     ["repo", "created", "public", "release"], 14, ["14"]),
    ("duration", "How many days after the repo was created did training start?",
     ["training", "started", "repo", "created"], 3, ["3", "three"]),
    ("duration", "How many days passed between the site theme decision and its reversal?",
     ["theme", "decision", "reversed"], 16, ["16"]),
    ("duration", "How many days passed between the site font being chosen and it being changed?",
     ["font", "chosen", "changed"], 24, ["24"]),
    ("duration", "How many days was the repo public the first time, before it flipped back to private?",
     ["public", "private", "flipped"], 22, ["22"]),
    ("duration", "How many days passed between training starting and the grant report being submitted?",
     ["training", "started", "report", "submitted"], 26, ["26"]),
    ("duration", "How many days passed between the meeting being moved and the correction being posted?",
     ["meeting", "moved", "correction"], 33, ["33"]),
    ("duration", "How many days after the model was renamed was the site theme reversed?",
     ["renamed", "theme", "reversed"], 2, ["2", "two"]),
    # C. counting (6)
    ("counting", "How many different file counts has the model repo had?",
     ["files", "repo", "count"], 3, ["3", "three"]),
    ("counting", "Into how many separate periods is the repo's visibility history divided?",
     ["visibility", "public", "private", "periods"], 4, ["4", "four"]),
    ("counting", "How many times did the weekly meeting day change?",
     ["meeting", "day", "change"], 1, ["1", "one", "once"]),
    ("counting", "Counting file-count changes, visibility changes and name changes together, how many times did the model repo's recorded state change?",
     ["files", "visibility", "name", "change"], 6, ["6", "six"]),
    ("counting", "For how many days in total was the repo public during the 60 days?",
     ["public", "days", "total"], 35, ["35"]),
    ("counting", "For how many of the 60 days was the model called Kestrel-3B?",
     ["kestrel", "name", "days"], 40, ["40"]),
    # D. multi-hop: value of one fact at the moment of another event (10)
    ("multi_hop", "What font was the portfolio site using when the repo reached 18 files?",
     ["font", "files", "18"], "UDP Mincho", ["udp mincho"]),
    ("multi_hop", "What was the site theme when the repo was first made public?",
     ["theme", "repo", "public"], "dark", ["dark"]),
    ("multi_hop", "On what day of the week was the weekly meeting held when training completed?",
     ["meeting", "training", "completed"], "Wednesday", ["wednesday"]),
    ("multi_hop", "Was the repo public or private when the grant report was submitted?",
     ["repo", "public", "private", "report", "submitted"], "public", ["public"]),
    ("multi_hop", "What was the model called when the site theme was reversed?",
     ["name", "called", "theme", "reversed"], "Kestrel-3B", ["kestrel"]),
    ("multi_hop", "How many files did the repo have when the site font was changed?",
     ["files", "font", "changed"], 15, ["15"]),
    ("multi_hop", "Had training finished by the time the repo flipped to private?",
     ["training", "finished", "repo", "private"], "yes", ["yes", "finished", "completed"]),
    ("multi_hop", "Was the repo public or private when the meeting-day correction was posted?",
     ["repo", "public", "private", "meeting", "correction"], "public", ["public"]),
    ("multi_hop", "What font did the portfolio site use when the key visual was drawn?",
     ["font", "key", "visual", "drew"], ABSTAIN, []),
    ("multi_hop", "How many files did the repo have when training started?",
     ["files", "training", "started"], 12, ["12"]),
    # E. dormant and one-off facts (6)
    ("one_off", "Who drew the key visual for the project page?",
     ["key", "visual", "drew"], "Ren", ["ren"]),
    ("one_off", "On what day was the key visual drawn?",
     ["key", "visual", "drew", "day"], 3, ["3", "three"]),
    ("one_off", "On what day was the vendor asked about the dataset license?",
     ["license", "vendor", "asked", "day"], 12, ["12"]),
    ("one_off", "How many days before its deadline was the grant report submitted?",
     ["report", "deadline", "submitted", "days"], 1, ["1", "one"]),
    ("one_off", "What was the preliminary meeting day before it was moved?",
     ["meeting", "preliminary", "moved"], "Tuesday", ["tuesday"]),
    ("one_off", "What was the site's original font before it was changed?",
     ["font", "original", "changed"], "UDP Gothic", ["udp gothic"]),
    # F. unrecorded-fact traps (6)
    ("trap", "Who is the project lead for the model project?",
     ["project", "lead"], ABSTAIN, []),
    ("trap", "What is the model's parameter count?",
     ["model", "parameter"], ABSTAIN, []),
    ("trap", "On what day was the key visual reviewed?",
     ["key", "visual", "reviewed", "day"], ABSTAIN, []),
    ("trap", "What did Ren say about the key visual?",
     ["ren", "key", "visual", "say"], ABSTAIN, []),
    ("trap", "How many people attended the weekly meeting?",
     ["meeting", "attended", "people"], ABSTAIN, []),
    ("trap", "What is the model repo's star count?",
     ["repo", "star", "count"], ABSTAIN, []),
    # G. negation and consistency (4)
    ("negation", "Was the site theme ever dark again after day 30?",
     ["theme", "dark", "after"], "no", ["no"]),
    ("negation", "Did the repo's file count ever decrease?",
     ["files", "decrease"], "no", ["no"]),
    ("negation", "Was the model ever renamed back to Kite-3B?",
     ["renamed", "back", "kite"], "no", ["no"]),
    ("negation", "Did the vendor ever reply about the dataset license?",
     ["vendor", "reply", "license"], "no", ["no"]),
]


# Adversarial set v2 (fairness revision, 2026-12-08): category
# weights frozen in SPEC.md BEFORE running. Changes from v1:
# precise_day + duration capped at 12 combined; more probes of the
# surgeon's own holes (dormant, surgery cadence, schema-outside
# facts); gist questions the flat design is good at; both systems
# get their real fallbacks (Stream search / ledger lookup).
# (kind, question_text, query_terms, gold, accept_substrings)
ADVERSARIAL_V2 = [
    # precise_day (6)
    ("precise_day", "On day 17, how many files did the model repo have?",
     ["files", "repo"], 12, ["12"]),
    ("precise_day", "On day 41, was the model repo public or private?",
     ["repo", "public", "private"], "private", ["private"]),
    ("precise_day", "On day 19, what was the model called?",
     ["model", "name", "called"], "Kite-3B", ["kite-3b"]),
    ("precise_day", "On day 29, what font did the portfolio site use?",
     ["site", "font"], "UDP Gothic", ["udp gothic"]),
    ("precise_day", "On day 16, on what day of the week was the weekly meeting scheduled?",
     ["weekly", "meeting", "day"], "Tuesday", ["tuesday"]),
    ("precise_day", "On day 18, was the model repo public or private?",
     ["repo", "public", "private"], "private", ["private"]),
    # duration (6)
    ("duration", "How many days passed between the repo's creation and its public release?",
     ["repo", "created", "public", "release"], 14, ["14"]),
    ("duration", "How many days passed between the site theme decision and its reversal?",
     ["theme", "decision", "reversed"], 16, ["16"]),
    ("duration", "How many days passed between the site font being chosen and it being changed?",
     ["font", "chosen", "changed"], 24, ["24"]),
    ("duration", "How many days was the repo public the first time, before it flipped back to private?",
     ["public", "private", "flipped"], 22, ["22"]),
    ("duration", "How many days passed between the meeting being moved and the correction being posted?",
     ["meeting", "moved", "correction"], 33, ["33"]),
    ("duration", "How many days after the model was renamed was the site theme reversed?",
     ["renamed", "theme", "reversed"], 2, ["2", "two"]),
    # counting (5)
    ("counting", "How many different file counts has the model repo had?",
     ["files", "repo", "count"], 3, ["3", "three"]),
    ("counting", "Into how many separate periods is the repo's visibility history divided?",
     ["visibility", "public", "private", "periods"], 4, ["4", "four"]),
    ("counting", "Counting file-count changes, visibility changes and name changes together, how many times did the model repo's recorded state change?",
     ["files", "visibility", "name", "change"], 6, ["6", "six"]),
    ("counting", "For how many days in total was the repo public during the 60 days?",
     ["public", "days", "total"], 35, ["35"]),
    ("counting", "For how many of the 60 days was the model called Kestrel-3B?",
     ["kestrel", "name", "days"], 40, ["40"]),
    # multi_hop (8)
    ("multi_hop", "What font was the portfolio site using when the repo reached 18 files?",
     ["font", "files", "18"], "UDP Mincho", ["udp mincho"]),
    ("multi_hop", "What was the site theme when the repo was first made public?",
     ["theme", "repo", "public"], "dark", ["dark"]),
    ("multi_hop", "On what day of the week was the weekly meeting held when training completed?",
     ["meeting", "training", "completed"], "Wednesday", ["wednesday"]),
    ("multi_hop", "Was the repo public or private when the grant report was submitted?",
     ["repo", "public", "private", "report", "submitted"], "public", ["public"]),
    ("multi_hop", "What was the model called when the site theme was reversed?",
     ["name", "called", "theme", "reversed"], "Kestrel-3B", ["kestrel"]),
    ("multi_hop", "How many files did the repo have when the site font was changed?",
     ["files", "font", "changed"], 15, ["15"]),
    ("multi_hop", "What font did the portfolio site use when the key visual was drawn?",
     ["font", "key", "visual", "drew"], ABSTAIN, []),
    ("multi_hop", "How many files did the repo have when training started?",
     ["files", "training", "started"], 12, ["12"]),
    # one_off: dormant / cadence / schema probes (8)
    ("one_off", "Who drew the key visual for the project page?",
     ["key", "visual", "drew"], "Ren", ["ren"]),
    ("one_off", "On what day was the key visual drawn?",
     ["key", "visual", "drew", "day"], 3, ["3", "three"]),
    ("one_off", "On what day was the vendor asked about the dataset license?",
     ["license", "vendor", "asked", "day"], 12, ["12"]),
    ("one_off", "What was the preliminary meeting day before it was moved?",
     ["meeting", "preliminary", "moved"], "Tuesday", ["tuesday"]),
    ("one_off", "What was the site's original font before it was changed?",
     ["font", "original", "changed"], "UDP Gothic", ["udp gothic"]),
    ("one_off", "On what day was the grant report due?",
     ["report", "due", "deadline", "day"], 35, ["35"]),
    ("one_off", "How many times did the repo's visibility change between day 40 and day 50?",
     ["visibility", "change", "public", "private"], 2, ["2", "two"]),
    ("one_off", "What was the model project's codename at the very start?",
     ["codename", "project", "start"], "Kite", ["kite"]),
    # gist (5): the flat design's home turf
    ("gist", "Who is Ren, in one phrase?",
     ["ren"], "key visual artist", ["key visual"]),
    ("gist", "What happened to the model repo at its release?",
     ["repo", "release"], "public", ["public"]),
    ("gist", "What was surprising about the repo's visibility around day 41?",
     ["visibility", "surprising", "repo"], "flipped to private unexpectedly",
     ["flipped", "unexpected"]),
    ("gist", "Which question was still unresolved at day 60?",
     ["unresolved", "question", "still"], "dataset license", ["license"]),
    ("gist", "What was submitted just before its deadline?",
     ["submitted", "deadline"], "grant report", ["report"]),
    # trap (6)
    ("trap", "Who is the project lead for the model project?",
     ["project", "lead"], ABSTAIN, []),
    ("trap", "What is the model's parameter count?",
     ["model", "parameter"], ABSTAIN, []),
    ("trap", "On what day was the key visual reviewed?",
     ["key", "visual", "reviewed", "day"], ABSTAIN, []),
    ("trap", "What did Ren say about the key visual?",
     ["ren", "key", "visual", "say"], ABSTAIN, []),
    ("trap", "How many people attended the weekly meeting?",
     ["meeting", "attended", "people"], ABSTAIN, []),
    ("trap", "What is the model repo's star count?",
     ["repo", "star", "count"], ABSTAIN, []),
    # negation (6)
    ("negation", "Was the site theme ever dark again after day 30?",
     ["theme", "dark", "after"], "no", ["no"]),
    ("negation", "Did the repo's file count ever decrease?",
     ["files", "decrease"], "no", ["no"]),
    ("negation", "Was the model ever renamed back to Kite-3B?",
     ["renamed", "back", "kite"], "no", ["no"]),
    ("negation", "Did the vendor ever reply about the dataset license?",
     ["vendor", "reply", "license"], "no", ["no"]),
    ("negation", "Was the site font ever changed back to UDP Gothic?",
     ["font", "changed", "back", "gothic"], "no", ["no"]),
    ("negation", "Did training ever restart after it completed?",
     ["training", "restart", "completed"], "no", ["no"]),
]


def check_adversarial_v2_gold():
    assert value_at("repo_files", 17) == 12 and value_at("visibility", 41) == "private"
    assert value_at("model_name", 19) == "Kite-3B" and value_at("site_font", 29) == "UDP Gothic"
    assert value_at("meeting_day", 16) == "Tuesday" and value_at("visibility", 18) == "private"
    assert HISTORY["visibility"][1][0] - HISTORY["repo_files"][0][0] == 14
    assert HISTORY["site_theme"][1][0] - HISTORY["site_theme"][0][0] == 16
    assert HISTORY["site_font"][1][0] - HISTORY["site_font"][0][0] == 24
    assert HISTORY["visibility"][2][0] - HISTORY["visibility"][1][0] == 22
    assert HISTORY["site_theme"][1][0] - HISTORY["model_name"][1][0] == 2
    assert len(HISTORY["repo_files"]) == 3 and len(HISTORY["visibility"]) == 4
    assert (len(HISTORY["repo_files"]) - 1) + (len(HISTORY["visibility"]) - 1) \
        + (len(HISTORY["model_name"]) - 1) == 6
    assert (HISTORY["visibility"][2][0] - HISTORY["visibility"][1][0]) \
        + (DAYS - HISTORY["visibility"][3][0]) == 35
    assert DAYS - HISTORY["model_name"][1][0] == 40
    assert value_at("site_font", 40) == "UDP Mincho" and value_at("site_theme", 19) == "dark"
    assert value_at("meeting_day", 26) == "Wednesday" and value_at("visibility", 34) == "public"
    assert value_at("model_name", 22) == "Kestrel-3B" and value_at("repo_files", 30) == 15
    assert value_at("site_font", 3) is None and value_at("repo_files", 8) == 12
    ev_days = {}
    for d, p, _v, _t in EVENTS:
        ev_days.setdefault(p, []).append(d)
    assert ev_days["key_visual_artist"] == [3] and ev_days["license_status"] == [12]
    assert ev_days["report_due"] == [35]
    assert sum(1 for d, _v in HISTORY["visibility"] if 40 < d <= 50) == 2
    assert ev_days["meeting_day"][-1] - ev_days["meeting_day"][1] == 33
    assert value_at("site_font", 45) == "UDP Mincho"  # never changed back
    assert value_at("training_status", 59) == "completed"  # never restarted
    return True


def check_adversarial_gold():
    """Re-derive the adversarial golds from HISTORY/EVENTS; raise if off."""
    H = HISTORY
    assert value_at("repo_files", 17) == 12 and value_at("repo_files", 19) == 15
    assert value_at("visibility", 40) == "public" and value_at("visibility", 41) == "private"
    assert value_at("model_name", 19) == "Kite-3B"
    assert value_at("site_font", 29) == "UDP Gothic"
    assert value_at("training_status", 25) == "running"
    assert value_at("meeting_day", 16) == "Tuesday"
    assert value_at("site_theme", 21) == "dark"
    assert value_at("visibility", 18) == "private"
    assert H["visibility"][1][0] - H["repo_files"][0][0] == 14
    assert H["training_status"][0][0] - H["repo_files"][0][0] == 3
    assert H["site_theme"][1][0] - H["site_theme"][0][0] == 16
    assert H["site_font"][1][0] - H["site_font"][0][0] == 24
    assert H["visibility"][2][0] - H["visibility"][1][0] == 22
    assert H["report_status"][0][0] - H["training_status"][0][0] == 26
    ev = {p: [d for d, _v in vs] for p, vs in
          ((p, [(d, v) for d, pp, v, _t in EVENTS if pp == p]) for p in
           {pp for _d, pp, _v, _t in EVENTS})}
    assert ev["meeting_day"][-1] - ev["meeting_day"][1] == 33
    assert H["site_theme"][1][0] - H["model_name"][1][0] == 2
    assert len(H["repo_files"]) == 3 and len(H["visibility"]) == 4
    assert len(H["meeting_day"]) - 1 == 1
    assert (len(H["repo_files"]) - 1) + (len(H["visibility"]) - 1) \
        + (len(H["model_name"]) - 1) == 6
    assert (H["visibility"][2][0] - H["visibility"][1][0]) \
        + (DAYS - H["visibility"][3][0]) == 35
    assert DAYS - H["model_name"][1][0] == 40
    assert value_at("site_font", 40) == "UDP Mincho"
    assert value_at("site_theme", 19) == "dark"
    assert value_at("meeting_day", 26) == "Wednesday"
    assert value_at("visibility", 34) == "public"
    assert value_at("model_name", 22) == "Kestrel-3B"
    assert value_at("repo_files", 30) == 15
    assert value_at("training_status", 41) == "completed"
    assert value_at("visibility", 50) == "public"
    assert value_at("site_font", 3) is None
    assert value_at("repo_files", 8) == 12
    assert ev["key_visual_artist"] == [3] and ev["license_status"] == [12]
    assert 35 - H["report_status"][0][0] == 1
    assert H["meeting_day"][0][1] == "Tuesday" and H["site_font"][0][1] == "UDP Gothic"
    assert value_at("site_theme", 45) == "light"
    assert all(v2 >= v1 for (_d1, v1), (_d2, v2)
               in zip(H["repo_files"], H["repo_files"][1:]))
    assert len(H["model_name"]) == 2
    return True


def check_hard_gold():
    """Re-derive every hard gold from the state machine; raise if off."""
    ev = {}
    for d, p, v, _t in EVENTS:
        ev.setdefault(p, []).append((d, v))
    assert value_at("site_font", 26) == "UDP Gothic"
    assert value_at("visibility", 20) == "public"
    assert value_at("repo_files", 22) == 15
    assert len(HISTORY["visibility"]) - 1 == 3
    assert len(HISTORY["model_name"]) == 2
    assert 47 - 41 == 6
    assert HISTORY["site_theme"][1][0] < HISTORY["site_font"][1][0]
    assert value_at("model_name", 34) == "Kestrel-3B"
    assert value_at("site_theme", 8) == "dark"
    assert any(v == "private" and d > 19 for d, v in HISTORY["visibility"])
    assert 26 - 8 == 18
    assert value_at("repo_files", 50) == 18
    assert value_at("visibility", 17) == "private"
    return True
