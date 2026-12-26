# CEMM Reading Room

From the extracted project directory, run the chat using the same Python interpreter as the reader.

```bash
python3 -B -m chat
```

Open [the local reading room](http://127.0.0.1:8765/). The standard library server listens on the loopback interface. No external assets or online model are needed. Use a dedicated checkpoint and an alternative port if desired.

```bash
python3 -B -m chat --state ./reader-demo.json --port 8800
```

## Try a conversation

1. Select **Trace a transfer**, then **Send**. Auto mode treats a final sentence ending in a question mark as a question and preceding sentences as reported prose. Send one question per turn. Use **Ask** for questions without a question mark and **Read** for quoted material.
2. Open a source chip to inspect the corresponding observation. **Inspect reasoning** shows the native decision, plan, source records, effects and blocked transitions at the time of the answer. A successful replay confirms reproducibility under the reader's semantics. The original interpretation can still be wrong.
3. Correct one source in **Sources**. Select **Ask again** to see the current answer. Retracting a correction restores its predecessor. Retracting a report removes its live support. Disputed reports remain visible for inspection.
4. Start a new story and select **Clarify a reference**. Choose a live alternative. The nucleus applies a local reference lesson when a unique ambiguous mention matches. For a conflict or several competing mentions, correct the source or supply more information.
5. Use **Teach a verb** to teach the base form `mip` with meaning `kick`. Try “Ren mipped the ball. Who kicked the ball?” Retract the lesson to remove its effect across stories. The interface uses explicit verb teaching and native clarification, with no remote learner.

## Local storage

The default file is `~/.cemm-sapiens/chat.json`. Use one chat server per file. A complete checksummed native checkpoint includes the conversation, decision history, all source records and lessons. Every accepted turn is saved atomically. New stories isolate their episode and keep global verb lessons. Selecting a story restores its conversation. Older answers preserve their original source snapshot even after a correction. Retraction changes active evidence and retains the audit history. It does not erase saved text.

Use a private workstation and a dedicated file. The file contains plaintext. Local users who can access this loopback server can read and change the conversation. Use this demo for a single trusted user. Invalid or unrelated checkpoints are rejected. A stale browser window must review the latest state before retrying. Individual HTTP submissions above one MiB are rejected in full. Large histories cost more to replay and save.

A current `Sapiens.load(path)` can read the reasoning state. Saving over a chat checkpoint through a standalone reader omits its extra transcript metadata. Keep separate files for other clients.

```bash
python3 -B -m unittest discover -s tests -p test_chat.py -v
```
