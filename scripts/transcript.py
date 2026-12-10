#!/usr/bin/env python3
"""Turn a speaker-labelled ASR transcript (CSV) into batch messages.

Input is the CSV that local speaker transcription writes, one row per turn:
    file,start,end,duration,speaker,text
`start` is in seconds. `speaker` is an anonymous label such as SPEAKER_00, or an
enrolled name when a voiceprint match already ran. Voiceprints only suggest names:
the same person can score low across rooms and microphones. So the operator
confirms the mapping once in a speakers file, and any label left out stays
visible as `unmapped:<label>`; its lines go to review instead of a guess.
"""

import argparse
import csv
import io
import json
from datetime import date
from pathlib import Path


COLUMNS = ["file", "start", "end", "duration", "speaker", "text"]


def clock(seconds):
    whole = int(float(seconds))
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


def read_transcript(text, speakers):
    workshop_date = speakers.get("workshop_date")
    if not isinstance(workshop_date, str) or date.fromisoformat(workshop_date).isoformat() != workshop_date:
        raise ValueError("workshop_date must be YYYY-MM-DD")
    confirmed = speakers.get("speakers")
    if not isinstance(confirmed, dict):
        raise ValueError("speakers must map transcript labels to source author IDs")
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != COLUMNS:
        raise ValueError(f"CSV header must be {','.join(COLUMNS)}")
    messages = []
    for row in reader:
        said = (row["text"] or "").strip()
        if not said:
            continue
        label = row["speaker"].strip()
        messages.append({
            "anchor": f"{clock(row['start'])}@L{reader.line_num}",
            "author": confirmed.get(label, f"unmapped:{label}"),
            "date": workshop_date,
            "text": said,
        })
    return messages


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("transcript", type=Path, help="ASR CSV: file,start,end,duration,speaker,text")
    parser.add_argument("speakers", type=Path, help="JSON with workshop_date and confirmed speaker labels")
    args = parser.parse_args()
    try:
        messages = read_transcript(args.transcript.read_text(encoding="utf-8"),
                                   json.loads(args.speakers.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{type(error).__name__}: {error}\n")
    print(json.dumps(messages, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
