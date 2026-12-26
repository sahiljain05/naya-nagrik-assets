# @krishna.speaks.truth: publishing REELS through Buffer

Since 26 Dec 2026 every @krishna.speaks.truth post goes out as an Instagram **Reel**, not a carousel (carousels got ~1 account of reach each).
Content rules, rendering and captions stay as in the skills `gita-daily-carousel`, `gita-series-katha` and `krishna-se-baat`: render the slides exactly as they say, then turn them into a reel with `krishna/slides_to_reel.py`. Only the skills' final "Publish" step is replaced by the steps below. vidIQ is not used for posting.

## Fixed IDs

| Thing | Value |
| --- | --- |
| Buffer organization | `6b028ae1c16256a90aecfb2f` |
| Buffer channel (Instagram krishna.speaks.truth) | `6b02d5ef8541f09ecb62b42f` |
| Slides | this repo, `krishna/<YYYY-MM-DD>-<slot>/slide_NN.jpg` |
| Reels | this repo, `krishna/reels/<YYYY-MM-DD>-<slot>.mp4` |
| Reel renderer | `krishna/slides_to_reel.py` (needs ffmpeg + opencv-python; `pip install opencv-python-headless --break-system-packages` if missing) |

Slots: `shlok` (06:00), `katha` (14:00), `series` (19:30 Mon/Wed/Fri/Sun), `baat` (19:30 Tue/Sat), `backlog` reposts (11:30 and 21:00, see below).

## Steps for a new post

1. **Duplicate check first.** Buffer `list_posts` for the channel above (filter `dueAt` to today). If a post for today's slot is already scheduled or sent, stop and report it. Work out the next number from the latest captions in Buffer (`Day N ·`, `Katha N ·`, `Baat N ·` …; older captions used `#N`, read both).
2. Render the slides as the skill says (1080x1350 JPEG) and look at every slide. Drop any "swipe" cue text such as "पूरी कथा ➜" from the cover if the skill adds one (a reel has no swipe).
3. Make the reel: `python3 krishna/slides_to_reel.py krishna/<date>-<slot> krishna/reels/<date>-<slot>.mp4`. This adds original synthesized music (calm bansuri melody over a tanpura drone, raag Bhupali, seeded per post so each reel sounds a little different; no licensed audio). Look at 3–4 stills (`ffmpeg -ss <t> -i reel.mp4 -frames:v 1 still.jpg`).
4. Commit slides + reel and push to `main` (`git -c push.negotiate=true push origin main`; on rejection `git fetch --depth=50 origin main && git rebase origin/main` once and push again). Use the **commit-hash raw URL**, which works immediately (the `main` URL is cached for minutes): `https://raw.githubusercontent.com/sahiljain05/naya-nagrik-assets/<commit sha>/krishna/reels/<date>-<slot>.mp4`. Confirm it returns HTTP 200.
5. Buffer `upload_asset` with `organizationId` above, `url` = that raw URL, `name` = `<date>-<slot>.mp4`. Wait until `status` is `ready` (`list_assets`).
6. Buffer `create_post`:
   - `channelId` `6b02d5ef8541f09ecb62b42f`, `schedulingType` `automatic`, `mode` `customScheduled`, `dueAt` today's slot time in `+05:30`. If that time has passed, `mode` `shareNow`.
   - `metadata.instagram`: `{ "type": "reel", "shouldShareToFeed": true, "isAiGenerated": <true when the post uses an OpenArt illustration> }`. Instagram library audio is not available (the channel is not connected through Facebook Login), so do not set `audio`; the reel carries its own music.
   - `assets`: `[ { "video": { "id": <asset id> } } ]`.
   - `text`: the caption per the skill, with two changes: write the series number WITHOUT `#` (`Katha 34 ·`, not `Katha #34 ·`, because `#34` becomes a hashtag), and add `🎵 Original music` on the line with `🎨 Illustration made with AI` (or on its own line). Exactly 5 real hashtags at the end.
7. Check the response (`status` scheduled/sending/sent, one video asset). On error fix and retry once; never create a second copy of the same post.
8. Report in one line: tag, topic, Buffer post id, scheduled time, status.

## Backlog reposts (old carousels → reels)

`krishna/reel_backlog.json` lists every old carousel folder. Each backlog run takes the first item with `status: "todo"`:
1. Find that post's original caption: Buffer `list_posts` for the channel with `dueAt` on that folder's date and the matching slot (shlok 00:30 UTC, katha 08:30 UTC, series/baat 14:00 UTC); take its `text`.
2. Make the reel from the existing slides (step 3 above), push, upload, and schedule it as a reel at the backlog slot time (step 4–6). Caption = the original caption with `#N` → `N`, `🎵 Original music` added, max 5 hashtags.
3. Set the item's `status` to `posted` with `buffer_post_id` and `scheduled_for`, commit and push.
If no original caption can be found, write a short new one from the slides (same rules).

## Limits

Buffer free plan: 3 channels, 10 scheduled posts at a time across the organization (shared with @naya.nagrik). Each run schedules only the same day's post, so the queue stays small. If Buffer refuses because the queue is full, report it; do not delete other posts.
