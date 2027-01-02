# NeuralOS

<p align="center">
  <a href="https://github.com/RahiqueAli/NeuralOS"><img src="https://img.shields.io/badge/Repository-NeuralOS-2E1065?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;labelColor=130A24" alt="Repository — NeuralOS"></a>
  <a href="https://github.com/RahiqueAli/NeuralOS/releases/latest/download/NeuralOS.apk"><img src="https://img.shields.io/badge/APK%20Download-Android-2E1065?style=for-the-badge&amp;logo=android&amp;logoColor=white&amp;labelColor=130A24" alt="APK Download — Android"></a>
  <a href="https://neuralos-rahique.onrender.com/"><img src="https://img.shields.io/badge/Live%20Demo-onrender.com-2E1065?style=for-the-badge&amp;logo=render&amp;logoColor=white&amp;labelColor=130A24" alt="Live demo — onrender.com"></a>
</p>

**NeuralOS is an AI workspace with retrieval-augmented generation (RAG) for saved notes and documents.** Ask a question, save the useful part of an answer and turn the next step into a task. The web app runs on Render with Neon PostgreSQL. Android opens that same app and includes Pocket for offline use. The Windows edition adds local models and desktop tools.

[Open the live workspace](https://neuralos-rahique.onrender.com/) · [Download the signed APK](https://github.com/RahiqueAli/NeuralOS/releases/latest/download/NeuralOS.apk) · [Release notes](https://github.com/RahiqueAli/NeuralOS/releases)

![NeuralOS home in a desktop browser](preview/1360.png)

## Server AI without a phone download

On Render, NeuralOS runs [SmolLM2 135M Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) on the server when no external provider is configured. The server loads the pinned INT8 ONNX model and tokenizer from [server_weights](server_weights) and verifies both checksums before loading. The server runs a short generation check at startup. If it fails, the built-in tools remain available. Check `generator` at `/healthz` to see which model is ready.

This small CPU model is best for short drafts and straightforward questions. It can repeat itself, misunderstand instructions or invent details. Answers are limited to 144 generated tokens, with a shorter limit for Brief. With retrieval enabled the model sees up to three shortened passages and the app appends matching excerpts for verification. Server inference runs one request at a time. Retrieval and generation share a memory budget and load sequentially. A single attached passage goes directly to the generator.

Set `NEURALOS_SERVER_AI=true` to enable this fallback on SQLite, or `false` to disable it. PostgreSQL deployments enable it by default. A configured external AI provider takes precedence. Browser Qwen remains optional.

## Retrieval-augmented generation (RAG)

NeuralOS retrieves relevant passages before asking a model to write an answer. For example, a note that says “The automobile is parked in garage B” can match “Where is the car?” even though the two sentences use different words. Retrieval uses the bundled MiniLM encoder on the server. Searching does not require installing a model on your phone.

### Try it on the web or in the Android workspace

1. Open **Workspace → Notes** and save a note titled *Launch plan* containing “The pilot starts on 18 July in Pune.”
2. Start a new chat, choose **+ → Search my notes** and ask “When and where does the pilot start?” The indicator above the input shows when note search is active. Close it to stop searching.
3. Open **source excerpts** under the answer to check the numbered passages and character ranges. Use **Sources** to review references across the conversation.
4. For a one-off document question, use **+ → Attach files** in NeuralOS tools mode. To reuse that material across chats, save it as a note.

| Mode | What happens after retrieval |
| --- | --- |
| NeuralOS tools while no generator is ready | Shows matching sentences with numbered excerpts. This is extractive search. |
| Hosted AI with provider settings | Sends the question, recent conversation context and selected passages to the configured model. The prompt asks for numbered citations and an explicit acknowledgment of missing evidence. |
| Browser AI or optional Qwen | With note search enabled, the server retrieves notes and the browser model generates the answer. Browser-mode file attachments go directly to the browser model and bypass server ranking. |
| Windows | Uses its local encoder and desktop model pipeline. |
| Pocket offline | Uses local text matching without the Neon index. |

### How retrieval works

- **Chunking.** The server splits notes and attached text into passages of up to 760 characters with 120 characters of overlap. It considers the 12 most recently edited notes in the current workspace. Pinning a chat does not add it to the knowledge base.
- **Hybrid ranking.** Rare keyword matches prioritize up to 96 candidates. MiniLM produces 384-dimensional normalized vectors. The ranker combines cosine similarity, weighted term matches and query coverage, filters weak matches and removes duplicate text. At most four passages become evidence. Long inputs can miss relevant material outside the candidate set.
- **Storage.** PostgreSQL deployments try to enable pgvector and create the `note_vectors` table at startup. The first search computes missing note embeddings. Later searches reuse vectors only for the same owner, entry and revision. Editing invalidates the cache and deleting a note cascades to its vectors. Attachments and questions are never added to this vector cache.
- **Fallbacks.** SQLite and PostgreSQL without the extension can compute similarity in memory. If the encoder is unavailable, keyword ranking can still return excerpts. The health endpoint reports `pgvector` for database vector support and `ai` for hosted provider configuration. Neither flag establishes answer accuracy.

### Privacy and limitations

Saved-note search starts off. Temporary chats skip saved-note retrieval. A normal conversation can retain retrieved excerpts in its history after a source note changes or is deleted. Delete that conversation separately if necessary. Turning off search does not remove earlier messages from conversation context. If you enable a hosted provider, relevant passages can be sent to it.

RAG does not train the model. It supplies evidence at question time. Verify the excerpts when details matter, since generated citations can be incorrect. The knowledge base follows the current browser session and does not automatically synchronize across different devices.

## What's new in the 0.10 workspace

The new interface adapts the supplied Stitch desktop, conversation and mobile designs. The screens above and below show the running app with an empty test workspace.

<table>
<tr><td width="32%"><img src="preview/390.png" alt="NeuralOS mobile browser home with four shortcuts and bottom navigation"></td>
<td valign="top">

### Start a conversation

1. Open **Discover** to choose an example, or type a question directly. Try `15% of 2400`, `Weather in Kolkata` or `What is photosynthesis?`.
2. Choose **Documents** to attach up to four text files of 24,000 bytes each. Try asking which passages mention a deadline.
3. Look for **Sources** when a reply includes references. Open a link to check the original material. On small screens the panel starts closed.
4. Use **Continue working** to return to a chat. Pinned conversations take priority. On desktop the neighboring card opens Notes and shows your latest note title.

### Organize the next step

**Workspace** opens the mobile sidebar. Use **Saved replies** for excerpts, **Notes** for drafts and **Tasks** for next steps. **Daily overview** shows open task and saved reply counts, plus up to two unfinished tasks. The focus timer helps you work through one item at a time.

**Profile** changes the greeting on this device. The display name is optional and does not sign you in.

</td></tr></table>

## Choose an edition

| Edition | Best for | Where work is stored |
| --- | --- | --- |
| [Web](https://neuralos-rahique.onrender.com/) | Research, chat, prompt templates, tasks and notes | Neon, identified by a browser session cookie |
| Android workspace | The hosted workspace with a phone layout and a file picker | Neon, using the app's own WebView session |
| Pocket inside Android | Offline calculations, time and passage search | Device storage for history, memory for pasted notes |
| Windows 0.9 tools | Local inference, desktop search, model comparisons and automation | Local Windows workspace, subject to the integrations you enable |

### How answers work

- **NeuralOS tools** handles calculations, weather, headlines, Wikipedia topic lookups and selected text passages. A topic lookup can miss the intended meaning. Check sources before relying on an answer.
- **Write & Edit**, **Code & Debug** and **Brainstorm** prepare editable prompts. You can also select Qwen 2.5 0.5B in the model menu. This optional first download is about 512 MB plus runtime files. Small phones can run out of memory. Decline to keep using the built-in tools.
- **External hosted AI** requires a compatible provider configured by the server operator. The model menu indicates the available mode. General answers can contain errors. Neither a language model nor paid API access is bundled in the APK.

## Web chat and history

- Select **Browser AI** in the model menu on browsers that expose the built-in LanguageModel API. The browser may need a large model download. This mode uses recent conversation context and up to 16,000 characters of attached text. It does not browse the web. Temporary skips history storage. Regular conversations save questions and replies to Neon.
- Search History to see how many messages match and open the first matching exchange. Use **JSON** to download a plain-text chat backup. Treat the file as private.
- **Import JSON** accepts a single NeuralOS conversation or Open WebUI chat of up to 250 KB. Review the confirmation before uploading. Only paired text from the active branch is copied into Imports. System messages, alternate branches, files, and metadata are excluded.

### Privacy and continuity

The hosted workspace uses a secure cookie with a 90-day session lifetime. Clearing app storage, clearing cookies, switching browsers or using a second device can open a different workspace. Export important chats first. A matching display name cannot recover the original session. Temporary chats skip chat history. Network tools and external AI providers can still receive the inputs they need.

## Android 0.10.1 and Pocket

Choose **+ → Attach files** to select up to four supported text files in one Android picker request. Ask a question to search the documents and read the cited passages. The online workspace uses the server model without downloading model weights to your phone. Pocket remains available offline.

1. Download [NeuralOS.apk](https://github.com/RahiqueAli/NeuralOS/releases/latest/download/NeuralOS.apk) on Android 8 or newer. Keep Android System WebView updated.
2. Open the file and choose **Update** if you already have the official 0.9.0 or 0.10.0 APK. All three versions use the same package and signing certificate. Avoid uninstalling if you want to keep Pocket history.
3. Launch NeuralOS online. To revisit the previous offline tools, open the sidebar and select **Open Pocket offline**. A network failure or server error while loading the main page also opens Pocket. Select **Open workspace** there to retry.
4. Pocket history and hosted history remain separate. An already loaded workspace needs a connection for cloud actions. The offline fallback does not queue cloud edits.

### Pocket modes

- **Smart tools** handles arithmetic and device time offline. Other questions use Wikipedia topic search or Open-Meteo for city weather. Try “weather in Kolkata” or “what is a neural network?”.
- **My notes** finds matching passages in pasted text offline. Notes stay in memory until reload. Excerpts can appear in saved conversations.
- **AI server** sends up to eight messages to your chosen OpenAI-compatible HTTPS chat completions endpoint. Select the mode, enter the full URL, model ID and optional key. The service must allow CORS from the web or Android app origin. Use only a trusted provider and a restricted key. The key stays in memory. No server or desktop model is bundled.
- History is stored separately on each device and browser. Temporary starts a fresh conversation without saving it. Provider retention policies still apply. Pocket does not control your PC or synchronize desktop files.

### Build the Android app

With Android SDK platform 35, Build Tools 35.0.0 and JDK 17 or newer, run `powershell -File android/build.ps1` on Windows. Override `-Sdk` and `-Jdk` if needed. The script packages the same three static files in `docs/` used by GitHub Pages. Keep the signing material in `.build/android/` private and backed up for upgrades. The output is `.build/android/NeuralOS.apk`.

## Run the web workspace from source

Use Node.js with npm and Python in a virtual environment. Run these commands from the repository root in PowerShell.

```powershell
npm ci
npm run build
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-cloud.txt
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = "sqlite:///neuralos-dev.db"
python -m flask --app cloud run --host 127.0.0.1
```

Open [the local workspace](http://127.0.0.1:5000/). Use localhost for secure session cookies in development. The example generates a fresh signing secret each time you run the setup. Keep a stable private secret for persistent sessions.

| Path | Responsibility |
| --- | --- |
| `ui/app.jsx`, `ui/Home.jsx`, `ui/stitch.css` | App shell, launch cards, navigation, context panel and responsive styles |
| `ui/Library.jsx` | Saved answers, tasks, notes and focus timer |
| `dist/` | Built assets served by Flask. Rebuild after editing the UI |
| `cloud.py` | Session isolation, workspace entries, chat actions and provider requests |
| `retrieval.py`, `vectors.py`, `models/minilm.onnx` | Passage splitting, keyword scoring, MiniLM embeddings, pgvector cache and reranking |
| `quick_answers.py`, `web_answers.py` | Topic lookup, text tools, calculations and live information |
| `android/`, `docs/` | Android WebView, signing script and packaged offline frontend |
| `render.yaml` | Render build command, start command and health check |

### Deploy on Render with Neon

Create a Neon PostgreSQL database and configure the Render service from `render.yaml`. Set **DATABASE_URL** to the Neon connection string with TLS enabled. Keep **SECRET_KEY** stable and private. The app initializes missing tables at startup. Use a separate database for tests.

To enable hosted generation, configure **AI_URL** with the full HTTPS chat completions endpoint, **AI_KEY** with the provider credential and **AI_MODEL** with its model ID. Keep them in the service environment. Leaving the provider unset on Render enables the built-in server model.

Render serves the committed `dist/` files. Before pushing a UI change, rebuild and include the generated changes. Check [service health](https://neuralos-rahique.onrender.com/healthz) after deployment, then test a calculation and reopen it from History. A health check alone cannot verify a generated answer. If the site returns 502, retry after startup and check Render logs, database connectivity and environment settings if it persists.

### Tests

```powershell
python -m unittest test_cloud
node test_transfer.mjs
python -m unittest discover -s tests
```

Cloud tests run against temporary SQLite storage and use the bundled MiniLM model. They verify semantic retrieval, isolation, note edits and deletion, source history and a simulated provider request. They cover workspace isolation, task completion, history, prompt management, tools and chat imports. The desktop suite uses the Windows dependencies described below.

## NeuralOS 0.9 for Windows

![NeuralOS assistant and local workspace](neuralos-09.png)

If you have a packaged Windows build, open **NeuralOS.exe** in its folder. GitHub source downloads omit the executable, local AI weights and private runtime files. Keep the other files alongside it. This edition shares the local database and Python engine with Second Brain 0.4 and Rewind 0.3. Avoid editing in both windows at once. NeuralOS Web and the earlier desktop edition remain in the v0.2 folder.

## New in 0.9

- **Assistant** gives best-effort answers and explains uncertainty. When live sources fail, the model can still provide background. A source mismatch shows the nearest excerpt. **Review** asks the same installed model to check an ordinary answer in a second pass. It costs time and can still miss errors. **Correct** saves an explicit replacement answer. Matching ordinary questions can reuse it after capitalization and whitespace normalization. Review and remove corrections in **Memory**. Corrections are separate from chat history and do not train model weights.
- **Vision** uses [Qwen3-VL 4B](https://ollama.com/library/qwen3-vl:4b) for PNG and JPEG attachments. Images are scaled to fit 896 × 896 for analysis. The model sees images on this PC. Photos stay in the session and are not copied to history. Answers describing them can appear in history. Use Temporary to avoid this. Multiple images and long passages may exceed model context. Screen capture and scanned PDFs still use OCR.
- **Create** generates 512 × 512 images with SD-Turbo. For a silent MP4 use one to three scene descriptions on separate lines. Each generates a still with four seconds of procedural snow, embers or crossfades. Choose Crossfade only with at least two scenes. This is motion design, not a full text-to-video model. Output files are kept in `data/creations`. A seed allows similar reruns. Close other GPU-heavy applications if rendering fails.
- **Workspace → Research** proposes a small search plan that you can edit. When approved, the agent searches indexed files, checks the report's references, and shows the passages. **Workspace → Desktop & sync** lists visible windows on demand. Pick a window and confirm one action such as tiling, focusing, restoring or minimizing. These controls do not execute arbitrary model-generated commands.
- **Conversation sync** uses a user-selected folder. Use a private folder managed by OneDrive or another sync client on both PCs. Preview first and choose Sync chat copies now on each PC. Changes are separate versions. Old copies remain in the folder after local deletion. Files are unencrypted. Only use a trusted folder. NeuralOS does not verify provider connectivity or run a background sync service.
- The calculator also supports common metric conversions, temperatures, summary statistics, square roots and integer-coefficient quadratics in standard form. Try `solve x^2 - 5x + 6 = 0`, `mean of 2,4,9` and `convert 25 c to f`.

## Getting reliable answers

- Local chat uses Qwen3 4B Instruct when available. Select Qwen2.5 1.5B in Settings to save memory. Older installations with the original default switch to Qwen3 when installed. Explicit selections in 0.6 take priority. A model can still give incorrect answers.
- **Web auto** is the default for a new setup. A previous Web on/off choice is respected. Auto uses a trained MiniLM classifier and timing cues to decide whether a short, standalone question needs public information. It skips some sensitive patterns, but cannot detect every private detail. Select **Web off** or **Temporary** before entering sensitive information. **Web on** requests search for general questions. No chat history is sent to search providers.
- Current questions can use Bing, Wikipedia, linked articles, Google News (India English edition) or [Open-Meteo](https://open-meteo.com/) for a named city. Try “What is the weather in Kolkata?” or “Latest technology news”. Times on headlines are in your computer's time zone. Weather uses the chosen city's time zone. Live data is fetched per question and may be delayed. A model answer is not a live data feed.
- Reproduce the routing experiment with `python -B -X utf8 train_live.py`. This trains the classification layer in `models/live.npz` with 72 synthetic queries, leaving Qwen and MiniLM weights fixed. It classified 15 of 16 held-out examples correctly. That small test measures search routing only. Restart after training.
- Check web and attachment excerpts below each answer. The app checks reference numbers and numerical values against the cited text before displaying a sourced reply. These checks cannot establish whether the source is accurate, current or relevant.
- Try “15% of 420”, “Solve 2x + 5 = 13” or “0.1 + 0.2”. The calculator handles exact fractions, decimal arithmetic, integer powers, percentages, linear equations in x and a limited set of two-item price comparisons. Other questions can still require model reasoning.
- After upgrading, refresh Files to rebuild the index. Windows OCR runs locally on image-only PDF pages. Review OCR for recognition errors.

## Conversations

Choose **Standard**, **Brief**, **Tutor**, **Developer** or **Detailed** in the composer. Typed local replies appear progressively, then render as Markdown with tables and copyable code. Stop generation from the send button while an answer is streaming. A stopped request puts the prompt back in the composer.

- **History** (Ctrl + H) automatically saves completed Assistant chat exchanges to the local SQLite database. History includes older saved chats. Search titles and message text, pin favorites, archive or restore threads, rename, export Markdown, or delete individual conversations. **Folder** accepts a new name or an existing one. Leave it blank to remove a chat from its folder. Folders are labels, with no movement of files. Up to 40 chats appear in the sidebar with pins first.
- Continuing a conversation updates that thread. **Save copy** duplicates it. **Retry**, **Edit prompt** and **Branch** start a separate history entry on the next completed reply. **Back to original** restores your previous view. History contains the typed questions, reply text and model labels. It excludes tool actions, file contents and source panels, though answers can quote sources. Memory is separate. The database is unencrypted and shared by anyone with access to this project folder. History cannot recover previously unsaved conversations.
- **Compare models** beside the model selector runs two installed models sequentially. Both receive the same prompt and chat context. Web, memory and command execution are off during comparison. Answers appear side by side at wider widths and stack in narrow windows. Comparisons can take longer while models switch.
- **Workspace** expands to show Model Lab, College, Second Brain, Rewind, Workflows and Memory. Type `/` in the composer to find prompts, or `@` to select an indexed file. Arrow keys and Enter select a result. Escape dismisses the list.
- **Prompts** includes four starters and a local library for your own reusable prompts. Select one to place it in the composer for editing. The header model selector changes local models. The lightning button opens Quick launch. **Read aloud** uses an available local Windows browser speech voice.
- Select **Temporary** in an empty conversation to disable memory lookup, automatic memory, chat saving and desktop commands for that thread. **New chat** clears the thread and its branches. The separate Model Lab, Files and College tools have their own storage controls.
- The + menu attaches up to four local TXT, MD, CSV, DOCX, PDF, PNG or JPEG to this thread. Each attachment is limited to 12 MB. The reader processes all PDF pages and ranks up to 100 candidate chunks before picking excerpts. Expand the source under a reply to inspect up to four passages. Offsets use the filtered extracted text. File-scoped replies skip memory. Documents are held in this session, so reattach them to a reopened chat for new questions. History includes any text quoted in an answer.

## Model Lab

Open **Model Lab** from the sidebar or use the blocks button next to a typed Assistant draft. College runs locally. Assistant web lookup is controlled separately. The lab has its own per-request controls.

- **Auto route** uses MiniLM similarity and task cues. Simple requests go to the first installed local model. Coding uses Qwen2.5 Coder 0.5B locally. Reasoning and coding can use an approved OpenAI model within the cost cap.
- **Compare** runs both local models and optionally a third cloud model. Select **Use indexed evidence** to include the top three available passages. The judge validates the answer and quote fields, checks verbatim support, compares normalized answer text, and shows differences. A textual match can still be factually wrong.
- **Generate JS** drafts code. **Review in sandbox** opens the editable program and shows changes before a separate run approval. QuickJS runs in WebAssembly with a 16 MiB heap, 512 KiB stack, 1.5 second interrupt timer, and a five-second process timeout. Use `console.log` for output. The guest has no host filesystem, network, process or package bindings. Requires Node.js and `npm.cmd ci` in a fresh checkout.
- **Review request** shows the filtered payload and destinations. Approval is single-use and expires in five minutes. Lab runs save prompts, tool calls, outputs, versions and diffs in unencrypted local SQLite. A replay uses the saved inputs and evidence, requests new approval and compares the output. Recent traces lists the latest 100 runs. Delete a trace from its detail view. Existing file moves use their own preview and Apply action.

### Optional frontier routing

Set these environment variables before launching the app. The API key stays outside the trace and UI. Use the model ID available to your account and its current standard rates. [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) and [pricing](https://openai.com/api/pricing/).

| Variable | Value |
| --- | --- |
| `OPENAI_API_KEY` | API key for the app process |
| `NEURALOS_FRONTIER_MODEL` | OpenAI Responses model ID |
| `NEURALOS_USD_INPUT` | USD per million input tokens |
| `NEURALOS_USD_OUTPUT` | USD per million output tokens |

Enable **Allow cloud proposal** on a request, set a dollar cap, and inspect the exact instructions and input before approving. Filters cover common injection phrases, abuse, email addresses, long phone or ID numbers, tax IDs and selected credential formats. Review any remaining sensitive text. Only the reviewed content and instructions go to the provider, with storage disabled. The budget check estimates input from UTF-8 bytes plus overhead and reserves up to 512 output tokens. Spend uses returned usage and configured rates. Missing usage after a failed API request is marked unknown. The provider invoice is authoritative.

The dashboard aggregates retained lab traces and computes nearest-rank p95 over the last 100 saved runs. The time budget is shared across sequential model calls. Auto and code modes allow one local fallback when time remains. Process startup and transport delays can exceed the target. The lab never retries an external request automatically.

## College desk

Select a folder of syllabi, notices or past papers in **Files**, refresh the index after edits, then open **College**. Each question is independent. Type English, Hindi, Bengali or Hinglish, or dictate with English or [Hindi Vosk](https://alphacephei.com/vosk/models). Review the transcript before sending. Cross-language search uses a small glossary and training examples. Answers quote a single passage in its original language. Select the filename to locate the source. The shared index reads up to 36,000 characters per file and at most 60 PDF pages.

College combines keyword overlap and MiniLM similarity, reranks sentences and checks the top result with local Qwen3 4B Instruct when installed, otherwise Qwen2.5 1.5B. It declines when evidence is insufficient. Pattern filters screen common abusive or injection phrases and can miss variants. Up to ten questions per minute are allowed. The dashboard records timing, model tokens, outcomes, ratings and a hash of the question and source match in SQLite. Ratings influence later rankings for that same match. API charges exclude local electricity and equipment.

Run `python -B train_college.py` to retrain the rank-eight LoRA update on the MiniLM query projection using 16 custom pairs. Restart the app to load the new adapter. Qwen uses the bundled weights. Run `python -B -X utf8 evaluate_college.py` for two prompts on 40 answerable and 10 unanswerable synthetic questions. Accuracy requires the expected source and answer substring or a correct abstention. The unsupported-answer rate counts incorrect non-abstentions divided by all questions. Timings include model startup when needed. These development cases were used during tuning. In a 0.6 run with Qwen3 4B the default prompt answered 36 of 40 answerable questions and declined all ten unsupported ones (46/50 overall). Four answerable questions were missed. This is a small synthetic benchmark, not a general chat accuracy estimate.

For an MCP client, configure a local stdio server with command `python` and arguments `-B`, `-X`, `utf8` and the absolute path to `college_mcp.py`. The client can list indexed filenames with `college_files` and retrieve quoted evidence with `college_answer`. Only connect clients that may read the selected documents.

### Retrieval hit rate and citation audit

Run `python -B evaluate_college.py --retrieval`. The benchmark groups the 20 synthetic passages into four bulletins and tests two questions per passage. Hit@1 requires the expected bulletin and the golden answer substring in the first returned passage. It excludes the ten unanswerable questions used by the full answer benchmark. The small fixtures use 110-character chunks with 20-character overlap for fixed splits. Sentence-aware splits prefer complete sentences. The baseline takes the first passage in the top hybrid chunk. The vector reranker uses MiniLM sentence similarity. The hybrid reranker adds the trained projection and keyword overlap.

| Chunk strategy | Chunk ranking only | Vector reranker | Hybrid reranker |
| --- | ---: | ---: | ---: |
| Fixed | 11/40 (27.5%) | 35/40 (87.5%) | 35/40 (87.5%) |
| Sentence-aware | 20/40 (50%) | 39/40 (97.5%) | 40/40 (100%) |

All 240 returned spans matched the corresponding normalized source substring. That audit measures quotation fidelity independently of question relevance. The desktop index uses 800-character fixed chunks with 80 characters of overlap. College shows one-based inclusive character positions in normalized extracted text and checks the live file against its indexed fingerprint. Results above are development measurements on synthetic data.

## Explore Second Brain

![Sample Second Brain map](brain-preview.png)

Select a node to center it, or pick any item in the dropdown. The map shows up to nine nodes at a time. Choose **Add idea or goal** to save a private note locally in the unencrypted SQLite database. To remove it, select the note and confirm deletion.

Solid lines show a tracked Rewind source or the current top match for a workflow Find step. Dotted lines are suggestions based on MiniLM similarity, using the first indexed passage of each file. Scores measure similarity, not certainty. Refresh the index in Files after editing documents.

**Ask local AI** uses the first 420 characters of each numbered item, up to seven items. Check citations against the source excerpts. Select a Rewind node and choose **View history** to compare saved versions.

![Comparing two versions of a sample launch plan](preview.png)

## Track a question

1. Explore the fictional Project Atlas revisions. Change the version selectors to see how the quotes and highlighted changes respond. Select a superscript number to inspect its source.
2. Choose **New question → Use sample launch notes → Save first version**. To choose your own documents instead, go to **Files → Choose folder** first. You can also start from **Track this question with files** under a chat answer.
3. Edit and save a tracked document in your editor. Choose **Check files** to read the latest text directly. Rewind saves a version only if the extracted text has changed. It never edits your files. After switching folders, select the original folder again to resume checks.
4. Select **Explain the change** to ask local Qwen about the displayed quotes. MiniLM picks up to three relevant excerpts per version. These excerpts may miss important details. The explanation can be wrong. Check the highlighted source text for yourself.

Rewind reads one to three indexed files per question, on demand. It compares the first 3,600 extracted characters per file after normalizing whitespace. Changes beyond the extraction limits, formatting and images are outside its scope. The question, original folder, file names, excerpts, timestamps and saved text remain in the unencrypted local database even if the original files move or disappear. **Delete history** removes a question and its versions. The separate Files index is unaffected. Checking a question does not refresh that index.

## Assistant

Select **Assistant** in the sidebar to chat.

1. Ask **What is the capital of France?** and follow up with **Which river runs through it?**. The first response may take 30–60 seconds while the local model starts and prepares the GPU.
2. Try **Plan find my budget and summarize the costs**. Inspect the proposed steps. Choose **Run these steps** or **Edit and save**. The sample studio budget totals ₹26,450.
3. To ask about another app, put it behind NeuralOS on the primary display. Choose **+ → Read screen**. Hide sensitive information, then choose **Capture once**. Review and edit the recognized text. Choose **Ask locally** or cancel.
4. Click the moon or sun to switch themes. The down arrow hides the window to the system tray. Press **Ctrl + Alt + M** to bring it back or click its orange tray icon. Settings shows whether the shortcut registered. The window close button and tray **Quit** exit the app.

## Voice

Press the microphone to dictate a command and pause or press Stop. Check the transcript before sending it. Settings offers English and Hindi dictation.

To wake the app from the tray, open **Settings → Hey Neural → Enable for this session**. Say “Hey Neural” and pause. Detection brings the assistant forward. Use the mic button for dictation. While enabled, the microphone is used continuously, including when the window is hidden. Stop it with the Listening indicator or in Settings. It starts off on each launch. No recording is saved. Background noise and accents can affect recognition.

## What stays local

- The selected Qwen model runs through a private Ollama process on a dynamically assigned loopback port. It starts on the first model request. There is no separate Ollama installation or account. Use **Settings → Assistant mode → Local commands** to disable AI responses.
- Chat includes up to three previous exchanges in this session. Local general chat can use saved memories. **Ctrl + N** starts a new session. **Ctrl + K** focuses the input. The local model can make mistakes. Check its proposed actions and answers.
- **Remember I prefer morning meetings** stores a fact. **Recall my meeting preferences** retrieves it. Memory, workflow definitions, folder paths, document excerpts, vectors and move records are kept unencrypted in `data/neuralos.sqlite3`. Local Ollama service state and diagnostic logs live under `data/ollama`. Keep the data folder private.
- In **Memory**, enable **Automatically remember chats and preferences** to save a short first-sentence summary of each new AI exchange or a recognized English preference. This starts off. The three newest recognized preferences accompany future AI questions. Summaries are retrieved by relevance. Turning off automatic saving keeps existing memories available. Use the trash icon to delete an entry and clear the active conversation.
- Screen reading uses Windows OCR on one primary-display screenshot, with a limit of 5,200 characters in the review box. The app does not save the image. It only passes the edited text to the model when you submit it. This feature reads text and does not interpret visual layouts or click controls.
- The model can propose workflows. Execution requires a separate user action. Only Open, Find, Recall and Ask are accepted. Ask uses excerpts from up to four earlier results. Answers and document text are never executed as commands. A workflow stops on an error. Saved workflows run when selected or invoked by name.

## Files and commands

**Open Calculator**, **Open Notepad**, **Open File Explorer** and **Open Microsoft Edge** launch supported apps. **Find beach vacation** searches by meaning and keywords. **Run Project brief** starts a saved workflow.

Use **Files → Choose folder** to replace the sample index with a local folder. Refresh after editing files. The index covers up to 200 TXT, MD, CSV, DOCX and text-based PDF files across four subfolder levels. It skips hidden and linked items and files over 12 MB. It indexes the first 36,000 extracted characters, up to 60 pages for PDF. Word paragraphs and table cells are included.

**Organize files** previews category folders for top-level documents. Review the selection before applying. **Files → Undo last moves** previews the latest batch for this folder. Undo can leave empty folders. Files that have changed and destination conflicts can block a batch. If a move fails partway through, refresh to see which files moved. Keep backups of important files.

## Design references

The [Open WebUI chat guide](https://docs.openwebui.com/features/chat/) informed the local comparison tool and the prompt and file shortcuts. The [Open-Meteo forecast API](https://open-meteo.com/en/docs) provides current weather estimates and [geocoding](https://open-meteo.com/en/docs/geocoding-api) resolves place names.


Open WebUI's [chat controls](https://github.com/open-webui/docs/blob/main/docs/features/chat/index.mdx) and [folders](https://github.com/open-webui/docs/blob/main/docs/features/folders/index.mdx) informed the sidebar and history organization. [Cherry Studio](https://github.com/CherryHQ/cherry-studio) informed local conversation search, model access and spoken replies. NeuralOS uses its own React interface, procedural glass artwork and local SQLite implementation.

## Source and verification

This is a local developer build for the existing Windows x64 Python 3.11 environment. The WebView2 desktop shell is in `src-tauri`. The React interface is in `ui`. Python modules handle indexing, model inference, workflow validation, speech and OCR. The native shell launches the worker through a private stdin/stdout pipe.

For a source rebuild, keep the supplied ai, models and runtime directories. Use Python 3.11 x64 with tkinter, Node, the Rust MSVC toolchain, Visual Studio C++ Build Tools and a Windows SDK. Close the app before replacing the executable.

```powershell
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
npm.cmd ci
npm.cmd run build
cargo build --locked --manifest-path src-tauri/Cargo.toml
Copy-Item src-tauri/target/debug/neuralos.exe "./NeuralOS.exe"
```

The runtime includes the four native DLLs from the vosk 0.3.45 Windows x64 wheel. Preserve these alongside the Python packages. An installed Windows OCR language is needed for screen reading. Theme preferences are stored by WebView2.

## Components

- The local vision manifest is `qwen3-vl:4b`. The media runtime in `ai/art` uses [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases/tag/master-1352-400a530) for Windows Vulkan and [SD-Turbo Q8](https://huggingface.co/Green-Sky/SD-Turbo-GGUF/tree/19a31586d02d64a73b4419bc193b3ecfaf38e1f0). The checkpoint is named `sd_turbo.gguf`. Keep the runtime DLLs and license notices together. OpenCV and imageio-ffmpeg render the MP4. Check the included Stability AI license before redistribution.


- Qwen3 4B Instruct is installed under ai/models as qwen3:4b-instruct with its Ollama manifest and license. Keep the model directory alongside the executable. It is excluded from Git along with the other local runtimes.

- [Ollama 0.40.23](https://github.com/ollama/ollama/releases/tag/v0.40.23) with Windows CPU and Vulkan libraries. License files are included in ai.
- [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b), local weights, template and license under ai/models. The downloaded registry blobs were checked against the manifest SHA-256 hashes.
- [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9) for file and memory embeddings and [Vosk](https://alphacephei.com/vosk/models) for local speech.
- See the included notices in models, dist, runtime and ai. Review third-party licenses before distributing this build.


