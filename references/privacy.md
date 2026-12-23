# Privacy

Tell the user the truth about where their photos go, in simple words.

**Stays on the computer**

- The original photos and videos. They are read, never changed, moved or deleted.
- Reading dates and GPS, finding faces, cutting people out, drawing frames, making the video.
- Place names. They are looked up in lists saved on the computer, so no name or coordinate is sent out.

**Leaves the computer**

- The contact sheets and preview frames that Claude opens are sent to Anthropic as part of the chat, like any picture shared with Claude. How long they are kept, and whether they are used for training, depends on the user's own account settings (claude.ai, Settings, Privacy).
- Map outlines, place lists and other setup files are downloaded once from public websites. Nothing about the user is sent with these requests.

**What to do**

- Say this before opening the first sheet.
- If the user wants some pictures kept private, ask them to move those out of the folder before `prep.py` runs. `leave_out` keeps a photo out of the video, but its small picture is already on a contact sheet.
- Do not upload the video, photos or project anywhere unless the user asks for that.
- Do not put names, places or photos from one person's reel into this skill's files.
- The project folder holds copies of photos, frames and GPS positions. Tell the user it is there, and let them decide when to delete it.
