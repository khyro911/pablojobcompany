# 🎬 Pablo Job Company

A 3D clipping studio that runs on your own computer. You drop a long stream off at **Reception**. Eleven staff members carry it through the **Work area**, put the finished Shorts in **Outputs**, and screen them in the **Theater** for a test audience that predicts how viral each one is. You can rebuild the office yourself in **Build mode**, and Biscuit the office dog wanders around the whole time.

### The rooms
| Room | What happens there |
|---|---|
| 🛎️ Reception | Rina takes in new videos. The boxes on her counter are the files waiting in your `inbox` folder. Click the desk to drop a video off. |
| 💻 Work area | Mara (manager), Tess (transcriber), Rex (moment scout), Fiona (FX), Vince (voice) and Eddie (editor) do the clipping. Their monitors show live work and the whiteboard shows the plan. |
| 📦 Outputs | Quinn's checks are done; Cole (copywriter) and Sage (SEO strategist) finish the posts. Finished clips hang on the gallery boards and play on the screens. Click a poster for title, description, tags, hashtags and the virality report. |
| 🎬 Theater | Theo (virality analyst) screens a clip for 10 test viewers. People walk out when they would have swiped, laugh at the big moments, and you get a score from 0 to 100 with tips. |
| ☕ Lounge | Coffee machine, chat table, sofa, Biscuit's bed and bowl. |

### The staff
Rina 🛎️ check-in · Mara 👔 manager · Tess 🎧 transcriber · Rex 🔎 moment scout · Fiona 🎨 effects (red circles, arrows, freeze frames) · Vince 🎙️ hook voiceover · Eddie ✂️ editor · Quinn 🧪 QA · Cole ✍️ copywriter · **Sage 🏷️ SEO strategist** (5 title options scored, best description, tags and hashtags) · **Theo 📊 virality analyst** (hook, retention curve, pacing, payoff, rewatch, title, topic trend).

### How the virality score works
Theo measures the finished clip: how fast the first word lands, the hook text and voice, sound energy and motion every quarter second, words per second, dead air, where the biggest moment falls, length, and how strong the title is. From that he draws a predicted retention curve and combines it into a score:
- 🔥 80+ viral-worthy
- 👍 66+ strong
- 😐 50+ needs polish
- 🧊 below 50 unlikely to pop

With an AI brain set, the test audience is played by the AI. With a **YouTube API key**, Sage studies the top recent Shorts on the clip's topic (their tags, hashtags and titles), Theo adds how hot that topic is, and you can track real views of posted clips. The score is an estimate; real results also depend on the algorithm and timing.

### Build mode (🛠 Build)
- Click anything to select it, then drag to move it. **R** rotates 90°, **Q/E** rotates 15°, **D** duplicates, **Delete** removes, **Ctrl+Z** undoes.
- Add furniture from the catalog: 80+ items in staff desks, seating, tables, storage, decor, plants, lights, electronics, kitchen and specials (cinema seats, gallery boards, clip screens, dog bed…).
- **Draw wall** draws glass, smoked glass, solid or window walls. Click a wall to change its type or delete it.
- Select a staff desk and choose **Whose desk?** to move someone to a new desk.
- **Done** saves your office to `layout.json`. **Reset** brings back the default office.

### Get a free YouTube API key (optional)
1. Go to https://console.cloud.google.com/, create a project, then **APIs & Services → Library → YouTube Data API v3 → Enable**.
2. Go to **APIs & Services → Credentials → Create credentials → API key**, and copy it.
3. In Pablo Job Company, open **⚙️ Settings → YouTube data**, paste the key, then press **Test YouTube key** and **Save**.
The free quota is 10,000 units a day. A topic search costs about 100 units, and results are cached for 24 hours.

## Run it on Windows (first time ≈ 10 minutes)

1. **Install Python** from https://www.python.org/downloads/ . On the first installer screen, tick **"Add python.exe to PATH"**.
2. **Install FFmpeg** (best captions). Open *PowerShell* and run:
   `winget install Gyan.FFmpeg`
   then close PowerShell. (Skip this and the office still works with simpler captions.)
3. Open the **Pablo Job Company** folder in your Downloads (or unzip **Pablo Job Company.zip**).
4. Double-click **START PABLO JOB COMPANY.bat**. The first time it installs its tools (a few minutes). A black window stays open; that is the office. Your browser opens **http://localhost:8765**.
5. In the page:
   - Pick your video in **1. Pick a video** (or upload one, or copy it into the `inbox` folder and press ↻).
   - **2. Layout**: *Facecam on top* → press **Show frame**, then drag a box around the streamer's cam. For videos without a cam, pick *Gameplay only*.
   - Press **▶ Send to the office** and watch the desks work. Click any desk to read its full log.
6. Finished clips show under **Finished clips** with copy buttons for title, description and pinned comment. The files are in `Pablo Job Company\jobs\<job id>\`, along with `POSTING_INFO.txt`.

The first job downloads the speech model (about 150 MB for `base.en`). A 20-minute video takes roughly 5–10 minutes to transcribe on your i7 and about 1 minute per clip to render.

Updating from an older Pablo Job Company: unzip the new one over the old folder, or into a new folder. `START PABLO JOB COMPANY.bat` installs the new parts (voice) automatically.

To close the office, close the black window (or press Ctrl+C in it).

## Use your Claude Pro plan as the brain

1. Install Claude Code. In PowerShell: `irm https://claude.ai/install.ps1 | iex`
2. Run `claude` once, choose to sign in with your **Claude account** (Pro), finish the login, then type `/exit`.
3. Make sure no API key is set, or it would bill the API instead of your Pro plan. In PowerShell: `echo $env:ANTHROPIC_API_KEY` should print nothing. (The office also removes this variable when it calls Claude, just in case.)
4. In Pablo Job Company → **Settings** → AI brain: **Claude (my Claude Pro plan via Claude Code)** → **Test the brain** → Save.

## Use Ollama (free, fully offline)

1. Install from https://ollama.com/download
2. In PowerShell: `ollama pull qwen2.5:7b`
3. Settings → AI brain: **Ollama** → Test the brain → Save.

## Settings worth knowing

- **Effects**: turn red circles, arrows and freeze frames on or off, and set the freeze length.
- **Hook voiceover**: *Microsoft neural voice* (free, natural, needs internet), *Windows built-in voice* (offline, more robotic), or *Off*. Pick a voice and speed.

- **Creator credit**: e.g. `@FoltynFamily`. Shows under the facecam and as the first line of every description, and can start every title.
- **Campaign rules**: paste the clipping campaign rules here. Rex reads them when choosing moments.
- **Speech model**: `small.en` is more accurate than `base.en` but about 3× slower.
- **Clips per video / Min / Max length**.

## Troubleshooting

- **A red bar says "Can't reach the office server"**: the black START window was closed or crashed. Double-click **START PABLO JOB COMPANY.bat** again and keep that window open; the page reconnects by itself.
- **Nothing happens when you click Settings / Show frame / the theater**: same cause. The page needs the black window running.
- **"Port 8765 is already used"**: an older office window is still open. Close it, or just use the new address the window prints.
- **A red message box at the bottom right**: that's an error the page caught. Send a screenshot of it.
- **Errors are saved** in the `logs/server.log` file inside the folder. Send that file if something breaks.
- **Speech model download fails** on the first job: check your internet (it downloads about 150 MB once), or pick `tiny.en` in Settings.

## Tips

- If a saved transcript sits next to the video as `<video name>.transcript.jsonl`, Tess reuses it and skips transcription.
- Command line, no web page: `.venv\Scripts\python.exe -m clip_office.cli "inbox\video.mp4" --layout camstack --cam 0.70,0.02,0.28,0.30`
- Or drag a video onto **run_one_video.bat** (Gameplay-only layout).
- Different port: set `CLIP_OFFICE_PORT=8877` before running.

## Fair use of other creators' footage

Only clip creators who allow it (for example, through a clipping campaign), keep the credit on, follow the campaign rules, and never present their footage as your own.

3D people, Biscuit and furniture are CC0 models by Kenney (kenney.nl): Mini Characters, Cube Pets and Furniture Kit, with licenses in `clip_office/web/models/`. Captions use Montserrat (SIL Open Font License, see `assets/fonts/OFL.txt`). Sound effects are generated by the program itself, so they are license-free.
