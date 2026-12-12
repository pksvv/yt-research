"""Client-only contract for a co-located Slack poller. No Slack credentials."""

import http.client
import json


class SlackTranscriptionClient:
    def __init__(self, token, port=8765):
        self.token, self.port = token, port

    def _request(self, method, path, payload=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            conn.request(
                method,
                path,
                json.dumps(payload) if payload else None,
                {
                    "Authorization": "Bearer " + self.token,
                    "Content-Type": "application/json",
                },
            )
            response = conn.getresponse()
            if response.status not in {200, 202}:
                raise ValueError(f"Transcription service HTTP {response.status}")
            return json.loads(response.read())
        finally:
            conn.close()

    def submit(self, video_url):
        return self._request("POST", "/jobs", {"source": video_url})["id"]

    def poll(self, job_id):
        if len(job_id) != 64 or any(c not in "0123456789abcdef" for c in job_id):
            raise ValueError("Invalid job identifier")
        status = self._request("GET", "/jobs/" + job_id)
        if status["state"] == "complete":
            status["transcript"] = self._request(
                "GET", "/jobs/" + job_id + "/transcript"
            )
        return status
