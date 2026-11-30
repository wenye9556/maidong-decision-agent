import json

events = json.load(open("data/mock/golden_trajectory_events.json", encoding="utf-8"))
for e in events:
    print(f"#{e['seq_id']} {e['event_type']:<22} [{e['stage_label']}] {e['summary_text'][:75]}")
