# Publish Signflow

The desktop app runs through Tkinter. The separate website runs MediaPipe and the two classifiers on each visitor's device. Hosting requires a static HTTPS site. No Python server, API keys or camera uploads are needed.

## Publish the prepared site

1. Open [Netlify Drop](https://app.netlify.com/drop). Sign in so you can manage future updates.
2. From the project directory, drag **only the `signflow-site` folder** into the drop area. It should contain `index.html`, `catalog.json`, `examples`, `wasm`, and the model files. Keep the project root, `.data`, `.venv`, personal samples and transcripts private.
3. Open the generated HTTPS address. Click **Start camera**, allow access and check the hand count. Use **Learn signs** to try Hello. Lower your hands after the sign and check the transcript.
4. To publish changes later, rebuild locally and drag the updated folder to the existing site's **Deploys** page. See [Netlify's deployment guide](https://docs.netlify.com/deploy/create-deploys/#drag-and-drop).

The website includes 24 isolated signs, A–Z, visual guides, editable transcripts and full-screen video. Personal teaching, guided dialogues, scored practice, the extra hand recovery pass and the basic gesture demo are desktop features. Browser and desktop results may differ. The site downloads models and a WebAssembly runtime on first use. Processing speed depends on the device.

## Local preview

Run from the repository root using PowerShell.

```powershell
.\.venv\Scripts\python.exe -m http.server 8000 --bind 127.0.0.1 --directory signflow-site
```

Visit [localhost](http://localhost:8000) in Chrome or Edge. Press Ctrl+C in the terminal to stop the server. Opening the HTML file directly can block model loading. Browsers require a [secure context for camera access](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia). For phones, use the published HTTPS link.

## Rebuild after code or model changes

The generated folder is ignored by Git. A fresh checkout needs the Python dependencies in the README, Node.js with npm, and the following commands.

```powershell
npm.cmd install --prefix .data/browser --ignore-scripts --no-audit --no-fund @mediapipe/tasks-vision@0.10.22-rc.20250304
.\.venv\Scripts\python.exe build_site.py
```

The builder reads the public sign models and guide assets, checks the hand model, and copies the browser runtime into `signflow-site`. Keep this generated folder dedicated to the website. The build overwrites its known assets and leaves any unrelated files in place.

If the camera fails, close other camera apps and check the site's camera permission. If you use a different host, serve `.mjs` as JavaScript and `.wasm` as `application/wasm`. Preserve filename case and directory structure.
