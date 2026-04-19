from fastapi import FastAPI, HTTPException

app = FastAPI(title="Mock Teams API")

# -----------------------------
# Mock data
# -----------------------------

MOCK_LICENSES = {
    "123": {
        "hasTeamsLicense": True,
        "licenseType": "Microsoft Teams E5"
    },
    "456": {
        "hasTeamsLicense": False
    }
}

MOCK_TRANSCRIPTS = {
    "meeting-001": [
        {
            "speaker": "Alice",
            "timestamp": "00:01:05",
            "text": "Good morning everyone"
        },
        {
            "speaker": "Bob",
            "timestamp": "00:01:12",
            "text": "Let’s start with the agenda"
        }
    ]
}

# -----------------------------
# Endpoints
# -----------------------------

@app.get("/api/licenses/teams/{user_id}")
def get_teams_license(user_id: str):
    license_info = MOCK_LICENSES.get(user_id)

    if not license_info:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "userId": user_id,
        **license_info
    }


@app.get("/api/meetings/{meeting_id}/transcripts")
def get_meeting_transcripts(meeting_id: str):
    transcripts = MOCK_TRANSCRIPTS.get(meeting_id)

    if not transcripts:
        raise HTTPException(status_code=404, detail="Meeting not found")

    return {
        "meetingId": meeting_id,
        "transcripts": transcripts
    }
