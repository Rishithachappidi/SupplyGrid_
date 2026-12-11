"""Validate declared event before any hypothetical state transition."""
import json
from datetime import datetime
from pathlib import Path
import jsonschema


def load_event(payload, snapshot=None):
    schema=json.loads((Path(__file__).parent/'schemas/event_schema.json').read_text(encoding='utf-8'))
    jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(payload)
    event = payload['event']
    if snapshot is None:
        snapshot = payload['scenario']['snapshot']
    if event['effective_date']!=snapshot or not event['simulated']:
        raise ValueError('Event must explicitly be simulated and contemporaneous with frozen snapshot')
    initial_time = datetime.fromisoformat(event['initial_recommendation_time'])
    event_time = datetime.fromisoformat(event['event_time'])
    if (initial_time.tzinfo is None) != (event_time.tzinfo is None):
        raise ValueError('Use timezone offsets on both simulation timestamps or on neither')
    if event_time <= initial_time:
        raise ValueError('New event must happen AFTER first simulated recommendation')
    if initial_time.tzinfo is not None:
        event_time = event_time.astimezone(initial_time.tzinfo)
    if event_time.date().isoformat() != snapshot or initial_time.date().isoformat() != snapshot:
        raise ValueError('Only same-day replanning is supported by dated V2 model')
    return event
