# Signflow

**Website** • See [HOSTING.md](HOSTING.md) for the browser version, local preview and HTTPS deployment. Upload only the generated `signflow-site` folder.

**Desktop camera** • Press F11 or double-click the video to enter or leave full screen. Esc exits. Fill view uses the available area and can crop the edges. Choose **Show full frame** to see everything the camera captures.

A Python desktop app for **Indian Sign Language (ISL)** fingerspelling and isolated greetings. Track up to two hands in a mirrored camera view, compose text, and teach the app custom signs.

Live mode translates 24 isolated ISL signs into English text. Letters mode supports 26 held poses. Leave a short pause between signs. The app cannot interpret continuous ISL grammar or facial expressions. Check the editable transcript before sharing it.

## Run on Windows

This workspace already has a virtual environment. Double-click **Start Signflow.cmd** or run the following in PowerShell from the project folder.

```powershell
.\.venv\Scripts\python.exe main.py
```

For a fresh checkout, use 64-bit Python 3.13 with Tkinter. Create the environment once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Select **Start camera** when ready. On first use the app downloads the [MediaPipe hand model](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) into the project root and checks its SHA-256 digest. The two ISL reference models ship in `signflow/`. Inference works offline once the hand model is cached.

If the preview fails, close other camera apps, check Windows camera permissions and try `main.py --camera 1`. For a blocked download, place the linked file beside `main.py` as `hand_landmarker.task`.

## Using the translator

### First lesson

1. Choose **Learn signs** without starting the camera. Open **Greetings** and watch **Hello**. Pause, replay or select half speed to study the movement.
2. Select **Try on camera** to start practice. Frame your upper body in even light. Keep wrists and fingertips visible. Copy the sign, then lower both hands out of view for half a second.
3. Look for **Matched** or **Try again**. Practice leaves the transcript alone. Choose **Learn signs** to revisit the lesson or **Live** to exit practice and begin transcribing.
4. Open **Conversation** and use **Next turn** to follow a short dialogue. **Everyday** shows recorded hand movements with a head and shoulder reference. **Letters** shows hand diagrams and **Gestures** gives step-by-step hand positions.

The guide works offline. Signers can use regional variants and landmark diagrams may lose detail where fingers overlap.

For two-hand letters such as **A**, select **Two hands only** in Letters. Start with your palms apart until you see two boxes, then bring them together to form the letter. Keep both wrists visible. If a box disappears, separate your hands briefly to let tracking recover. The app skips incomplete poses in this mode. Uncheck it for C, I, L, O, U and V.

| Mode | How to use it |
| --- | --- |
| Live | Raise your hands, perform one sign and lower them for half a second. The app adds a recognized sign to the transcript automatically. After five seconds it finishes the clip and waits for your hands to return to rest. |
| Letters | Hold a letter steady for 0.75 seconds. Change poses for the next letter. Move both hands out of view for about half a second to repeat a letter. F2 pauses or resumes typing. |
| Greetings | Press F2, perform one sign and press F2 again. Recording stops automatically after five seconds. Try a two to three second clip with hands starting and ending at rest. |
| Gestures | Inspect common upright poses such as an open hand, fist or peace sign. This mode leaves the transcript unchanged. |

Built-in greetings include **Alright, Good morning, Good afternoon, Good evening, Good night, Hello, How are you, Pleased** and **Thank you**. Similar movements can be confused. An uncertain match leaves the transcript unchanged. You can type corrections directly, copy the result or save UTF-8 text.

Live mode also recognizes **Water, Time, Understand, Namaste, Bye bye, Please, Sorry, Correct, Good, Bad, Food, Lunch, House, I love you** and **Deaf**.

### Personal signs

Record one sign in Greetings and choose **Teach last**. Enter a label and repeat the motion in a new recording to test it. Teaching the same label again replaces that personal example. Correct any previous guess in the transcript manually. A single example is sensitive to changes in camera angle and speed.

Webcam images stay in memory. Teaching saves numerical motion features and labels in `personal.npz` beside the launcher. Close the app and remove this file to reset personal examples. Keep it private. Neither this file nor the model cache and raw training archives are tracked by Git.

## Project map

| Path | Responsibility |
| --- | --- |
| `main.py` | Command-line entry point |
| `signflow/app.py` | Tkinter interface and transcript |
| `signflow/guide.py`, `examples/`, `ui.py` | Interactive lessons, local video demonstrations and shared controls |
| `signflow/live.py`, `everyday.npz` | Automatic sign boundaries, everyday templates and animated landmark examples |
| `signflow/camera.py`, `vision.py` | Background capture, overlays and MediaPipe lifecycle |
| `signflow/alphabet.py`, `letters.npz` | Wrist-relative features, nearest neighbors and stable letter entry |
| `signflow/words.py`, `greetings.npz` | Resampled hand motion, timing-tolerant template matching and personal examples |
| `signflow/gestures.py` | Basic gesture rules |
| `train/` | Reproducible model preparation |
| `tests/` | Unit tests and optional recorded-camera integration test |

## Validation

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set `$env:SIGNFLOW_VIDEO` to a short MP4 with visible hands to include the Tk and MediaPipe replay test. The test needs a desktop session. It uses the file in place of a webcam.

| Development check | Correct | Rejected | Incorrect |
| --- | ---: | ---: | ---: |
| 1,026 letter examples | 894 | 94 | 38 |
| 18 greeting clips in manual Greetings mode | 13 | 4 | 1 |
| 75 everyday landmark recordings in Live mode | 63 | 8 | 4 |
| 18 greeting landmark recordings in Live mode | 12 | 5 | 1 |

Live evaluation replayed the last five everyday recordings per sign at 14 frames per second and greeting tracks at nine frames per second with a resting interval at the end. Only a single correct prediction counted as a success. Extra segments counted as incorrect. These are development checks on prerecorded landmarks. The teaching videos are training examples.

Letter evaluation sampled every tenth row from the final 20% of each class. Greeting evaluation used the last two sorted clips per class. The greeting split guided development, including how resting hands are filtered. Neither check establishes accuracy for new signers. D, P and X were challenging, and neither Good night clip was recognized correctly. The app can also assign a known label to an unfamiliar sign.

## Data credits and rebuilding

Training is optional. Download the archives below into a local `.data/` folder and keep the original internal filenames.

- Use **Download All** on [Dataset of Common phrases in Indian Sign Language](https://data.mendeley.com/datasets/y8vg69brn2/1) by Kaushik Sanjiv Gurav, Shreya Jadhav, Aayushi Gandhi, Yash Khatri and Shweta Tiwaskar (2022). Save the outer archive as `phrases.zip`. The everyday model uses resampled hand features and scaled pose landmarks for the guide.
- The everyday source and [INCLUDE](https://huggingface.co/datasets/ai4bharat/INCLUDE) are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The nine MP4s in `signflow/examples` are renamed copies from the greeting subset below.

- Save [eraakash's Indian Sign Language Hand Landmarks Dataset](https://www.kaggle.com/datasets/eraakash/indian-sign-language-hand-landmarks-dataset) as `eraakash.zip`. The derived `letters.npz` contains sampled, normalized and reordered landmarks and is shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Save the [INCLUDE greetings subset hosted by manojkumarcs28](https://www.kaggle.com/datasets/manojkumarcs28/indian-sign-language-greetings-video-dataset) as `greetings.zip`. Credit to Advaith Sridhar, Rohith Gandhi Ganesan, Pratyush Kumar and Mitesh Khapra for [INCLUDE](https://doi.org/10.1145/3394171.3413528). The greeting model contains motion features extracted from the recordings. See the [original dataset](https://huggingface.co/datasets/ai4bharat/INCLUDE) for context and terms.

Run from the repository root. The scripts replace the corresponding model files. Extraction uses `.data/clip.mp4` as a scratch file and writes `.data/tracks.npz`.

```powershell
.\.venv\Scripts\python.exe -m train.alphabet
.\.venv\Scripts\python.exe -m train.extract
.\.venv\Scripts\python.exe -m train.greetings
.\.venv\Scripts\python.exe -m train.everyday
```
