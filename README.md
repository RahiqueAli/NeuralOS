# NeuralOS 0.5 for Windows

![NeuralOS Rewind comparing two versions of the Atlas launch notes](preview.png)

Open **NeuralOS.exe** in this folder. Keep the other files alongside it. This edition shares the local database and Python engine with Second Brain 0.4 and Rewind 0.3. Avoid editing in both windows at once. NeuralOS Web and the earlier desktop edition remain in the v0.2 folder.

## Conversations

Choose **Standard**, **Brief**, **Tutor**, **Developer** or **Detailed** above the composer. Typed local replies appear progressively, then render as Markdown with tables and copyable code. Stop generation from the send button while an answer is streaming. A stopped request puts the prompt back in the composer.

- **Save chat** keeps a snapshot of typed AI questions and answers in the unencrypted local database. **Saved chats** searches titles and message bodies. Open, pin, rename, export to Markdown or delete a snapshot. Choose **Update chat** to keep later messages, or **Save copy** for a separate version. Tools, retrieved files and attachment excerpts stay out of snapshots. Memory entries are managed separately.
- **Retry**, **Edit prompt** and **Branch** let you explore alternatives. Use **Back to original** to return to the earlier thread. Save a branch before leaving it if you want to keep it after closing the app.
- Select **Temporary** in an empty conversation to disable memory lookup, automatic memory, chat saving and desktop commands for that thread. **New session** clears the thread and its branches. The separate Model Lab, Files and College tools have their own storage controls.
- The paperclip attaches one local TXT, MD, CSV, DOCX or text PDF to this thread. It uses the existing extraction limits of 12 MB, up to 3,600 normalized characters and the first six PDF pages. Expand the source under a reply to inspect up to three passages. Offsets use the filtered extracted text. File-scoped replies skip memory. The document is held in this session, so reattach it to a reopened chat for new questions. Saving a chat includes text quoted in its answers.

## Model Lab

Open **Model Lab** from the sidebar or use the blocks button next to a typed Assistant draft. Standard chat and College stay local. The lab has its own per-request controls.

- **Auto route** uses MiniLM similarity and task cues. Simple requests go to Qwen2.5 1.5B. Coding uses Qwen2.5 Coder 0.5B locally. Reasoning and coding can use an approved OpenAI model within the cost cap.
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

Select a folder of syllabi, notices or past papers in **Files**, refresh the index after edits, then open **College**. Each question is independent. Type English, Hindi, Bengali or Hinglish, or dictate with English or [Hindi Vosk](https://alphacephei.com/vosk/models). Review the transcript before sending. Cross-language search uses a small glossary and training examples. Answers quote a single passage in its original language. Select the filename to locate the source. The shared index reads up to 3,600 characters per file and at most six PDF pages. Scanned images need OCR before indexing.

College combines keyword overlap and MiniLM similarity, reranks sentences and checks the top result with local Qwen2.5 1.5B Q4_K_M. It declines when evidence is insufficient. Pattern filters screen common abusive or injection phrases and can miss variants. Up to ten questions per minute are allowed. The dashboard records timing, model tokens, outcomes, ratings and a hash of the question and source match in SQLite. Ratings influence later rankings for that same match. API charges exclude local electricity and equipment.

Run `python -B train_college.py` to retrain the rank-eight LoRA update on the MiniLM query projection using 16 custom pairs. Restart the app to load the new adapter. Qwen uses the bundled weights. Run `python -B -X utf8 evaluate_college.py` for two prompts on 40 answerable and 10 unanswerable synthetic questions. Accuracy requires the expected source and answer substring or a correct abstention. The unsupported-answer rate counts incorrect non-abstentions divided by all questions. Timings include model startup when needed. These development cases were used during tuning.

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
3. To ask about another app, put it behind NeuralOS on the primary display. Click the scan icon beside **+**. Hide sensitive information, then choose **Capture once**. Review and edit the recognized text. Choose **Ask locally** or cancel.
4. Click the moon or sun to switch themes. The down arrow hides the window to the system tray. Press **Ctrl + Alt + M** to bring it back or click its orange tray icon. Settings shows whether the shortcut registered. The window close button and tray **Quit** exit the app.

## Voice

Press the microphone to dictate a command and pause or press Stop. Check the transcript before sending it. Settings offers English and Hindi dictation.

To wake the app from the tray, open **Settings → Hey Neural → Enable for this session**. Say “Hey Neural” and pause. Detection brings the assistant forward. Use the mic button for dictation. While enabled, the microphone is used continuously, including when the window is hidden. Stop it with the Listening indicator or in Settings. It starts off on each launch. No recording is saved. Background noise and accents can affect recognition.

## What stays local

- The bundled Qwen2.5 1.5B model runs through a private Ollama process on a dynamically assigned loopback port. It starts on the first model request. There is no separate Ollama installation or account. Use **Settings → Assistant mode → Local commands** to disable AI responses.
- Chat includes up to three previous chat exchanges in this session and relevant saved memories. **Ctrl + N** starts a new session. **Ctrl + K** focuses the input. The local model can make mistakes. Check its proposed actions and answers.
- **Remember I prefer morning meetings** stores a fact. **Recall my meeting preferences** retrieves it. Memory, workflow definitions, folder paths, document excerpts, vectors and move records are kept unencrypted in `data/neuralos.sqlite3`. Local Ollama service state and diagnostic logs live under `data/ollama`. Keep the data folder private.
- In **Memory**, enable **Automatically remember chats and preferences** to save a short first-sentence summary of each new AI exchange or a recognized English preference. This starts off. The three newest recognized preferences accompany future AI questions. Summaries are retrieved by relevance. Turning off automatic saving keeps existing memories available. Use the trash icon to delete an entry and clear the active conversation.
- Screen reading uses Windows OCR on one primary-display screenshot, with a limit of 5,200 characters in the review box. The app does not save the image. It only passes the edited text to the model when you submit it. This feature reads text and does not interpret visual layouts or click controls.
- The model can propose workflows. Execution requires a separate user action. Only Open, Find, Recall and Ask are accepted. Ask uses excerpts from up to four earlier results. Answers and document text are never executed as commands. A workflow stops on an error. Saved workflows run when selected or invoked by name.

## Files and commands

**Open Calculator**, **Open Notepad**, **Open File Explorer** and **Open Microsoft Edge** launch supported apps. **Find beach vacation** searches by meaning and keywords. **Run Project brief** starts a saved workflow.

Use **Files → Choose folder** to replace the sample index with a local folder. Refresh after editing files. The index covers up to 200 TXT, MD, CSV, DOCX and text-based PDF files across four subfolder levels. It skips hidden and linked items and files over 12 MB. It indexes the first 3,600 extracted characters, up to six pages for PDF or 180 paragraphs for Word.

**Organize files** previews category folders for top-level documents. Review the selection before applying. **Files → Undo last moves** previews the latest batch for this folder. Undo can leave empty folders. Files that have changed and destination conflicts can block a batch. If a move fails partway through, refresh to see which files moved. Keep backups of important files.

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

- [Ollama 0.40.23](https://github.com/ollama/ollama/releases/tag/v0.40.23) with Windows CPU and Vulkan libraries. License files are included in ai.
- [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b), local weights, template and license under ai/models. The downloaded registry blobs were checked against the manifest SHA-256 hashes.
- [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9) for file and memory embeddings and [Vosk](https://alphacephei.com/vosk/models) for local speech.
- See the included notices in models, dist, runtime and ai. Review third-party licenses before distributing this build.


