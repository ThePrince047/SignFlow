import { letter, word } from "./recognition.mjs";
const $ = (id) => document.getElementById(id);
const stage = $("stage"),
  video = $("camera"),
  canvas = $("overlay"),
  text = $("text"),
  status = $("status"),
  result = $("result");
let catalog,
  tracker,
  stream,
  raf,
  previous,
  mode = "live",
  paused = false,
  state = {},
  timer;
const banks = {};
async function load(file) {
  const response = await fetch(file);
  if (!response.ok) throw Error(file + " unavailable");
  return response;
}
async function init() {
  catalog = await (await load("catalog.json")).json();
  for (const [group, items] of Object.entries({
    Greetings: catalog.greetings,
    Everyday: catalog.examples,
    Letters: catalog.poses,
  })) {
    const opt = document.createElement("optgroup");
    opt.label = group;
    for (const name of Object.keys(items)) opt.append(new Option(name, name));
    $("choice").append(opt);
  }
  await Promise.all(
    ["words", "letters1", "letters2"].map(
      async (name) =>
        (banks[name] = new Float32Array(
          await (await load(name + ".bin")).arrayBuffer(),
        )),
    ),
  );
  $("start").disabled = false;
  status.textContent = "Camera off";
}
init().catch(
  (e) => (status.textContent = "Could not load sign data. " + e.message),
);
function reset() {
  state = {};
  result.textContent = "";
}
function stop() {
  cancelAnimationFrame(raf);
  stream?.getTracks().forEach((t) => t.stop());
  stream = null;
  video.srcObject = null;
  canvas.width = 1;
  stage.classList.remove("on");
  $("start").textContent = "Start camera";
  status.textContent = "Camera off";
  reset();
}
$("start").onclick = async () => {
  if (stream) {
    stop();
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    status.textContent = "Open on HTTPS or localhost to enable the camera.";
    return;
  }
  $("start").disabled = true;
  try {
    status.textContent = "Loading hand tracker…";
    if (!tracker) {
      const { FilesetResolver, HandLandmarker } =
        await import("./vision_bundle.mjs");
      const vision = await FilesetResolver.forVisionTasks("./wasm");
      tracker = await HandLandmarker.createFromOptions(vision, {
        baseOptions: { modelAssetPath: "./hand_landmarker.task" },
        runningMode: "VIDEO",
        numHands: 2,
        minHandDetectionConfidence: 0.3,
        minHandPresenceConfidence: 0.35,
        minTrackingConfidence: 0.4,
      });
    }
    status.textContent = "Allow camera access";
    stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: "user",
        width: { ideal: 1280 },
        height: { ideal: 720 },
      },
      audio: false,
    });
    video.srcObject = stream;
    await video.play();
    stream.getVideoTracks()[0].onended = stop;
    stage.classList.add("on");
    $("start").textContent = "Stop camera";
    previous = -1;
    raf = requestAnimationFrame(tick);
  } catch (e) {
    stop();
    status.textContent =
      e.name === "NotAllowedError"
        ? "Camera permission denied. Allow access and retry."
        : e.message;
  } finally {
    $("start").disabled = false;
  }
};
window.addEventListener("pagehide", stop);
function draw(ctx, hands) {
  for (const [i, hand] of hands.entries()) {
    if (!hand.some((p) => p[0] || p[1])) continue;
    ctx.strokeStyle = i ? "#ffbc78" : "#74e8c3";
    ctx.lineWidth = 3;
    ctx.beginPath();
    for (const [a, b] of catalog.edges) {
      ctx.moveTo(hand[a][0], hand[a][1]);
      ctx.lineTo(hand[b][0], hand[b][1]);
    }
    ctx.stroke();
    ctx.fillStyle = "white";
    for (const [x, y] of hand) {
      ctx.beginPath();
      ctx.arc(x, y, 3, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}
function tick(now) {
  if (!stream) return;
  if (video.readyState >= 2 && previous !== video.currentTime) {
    previous = video.currentTime;
    try {
      const hands = tracker
        .detectForVideo(video, now)
        .landmarks.map((h) => h.map((p) => [1 - p.x, p.y, p.z]));
      if (
        canvas.width !== video.videoWidth ||
        canvas.height !== video.videoHeight
      ) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
      }
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      draw(
        ctx,
        hands.map((hand) =>
          hand.map(([x, y]) => [x * canvas.width, y * canvas.height]),
        ),
      );
      status.textContent = paused ? "Paused" : hands.length + " / 2 hands";
      if (!paused && !$("guide").open && !$("credits").open)
        recognize(hands, now);
    } catch (e) {
      stop();
      status.textContent = e.message;
      return;
    }
  }
  raf = requestAnimationFrame(tick);
}
function append(s) {
  text.value += s;
  text.scrollTop = text.scrollHeight;
}
function recognize(hands, now) {
  if (now - state.previous > 800) reset();
  state.previous = now;
  if (mode === "letters") {
    if (hands.length === 2) state.pair = now;
    else if (now - state.pair < 220) return;
    const pairMissing = $("pair").checked && hands.length < 2;
    const name =
      hands.length && !pairMissing
        ? letter(
            hands,
            banks["letters" + hands.length],
            catalog["letters" + hands.length],
          )
        : "";
    result.textContent = name || (pairMissing ? "Show both hands" : "");
    if (state.name !== name) {
      state.name = name;
      state.since = now;
    }
    if (!name && now - state.since >= 350) state.last = "";
    if (name && name !== state.last && now - state.since >= 750) {
      append(name);
      state.last = name;
    }
    return;
  }
  const raised = hands.some((h) => h.some((p) => p[1] < 0.72));
  if (raised) state.active = now;
  if (state.wait) {
    if (now - state.active >= 400) state.wait = false;
    return;
  }
  if (raised) {
    if (!state.frames) {
      state.frames = [];
      state.start = now;
    }
    state.frames.push(hands);
    result.textContent = "Signing…";
  }
  if (!state.frames || (now - state.active < 400 && now - state.start < 5000))
    return;
  const name =
    state.active - state.start >= 350
      ? word(state.frames, banks.words, catalog.labels)
      : "";
  state.frames = null;
  state.wait = now - state.active < 400;
  result.textContent = name || "Try again";
  if (name)
    append((text.value && !/\s$/.test(text.value) ? " " : "") + name + " ");
}
function select(value) {
  mode = value;
  reset();
  for (const id of ["letters", "live"])
    $(id).setAttribute("aria-pressed", String(id === mode));
  $("two").hidden = mode !== "letters";
  $("tip").textContent =
    mode === "letters"
      ? "Hold a letter for 0.75 seconds. Lower both hands briefly to repeat it."
      : "Perform one sign, then lower your hands for half a second. Try Hello or Thank you.";
}
$("letters").onclick = () => select("letters");
$("live").onclick = () => select("live");
$("pair").onchange = reset;
$("pause").onclick = () => {
  paused = !paused;
  $("pause").textContent = paused ? "Resume" : "Pause";
  reset();
};
$("fit").onclick = () => {
  $("fit").textContent = stage.classList.toggle("fit")
    ? "Fill view"
    : "Show full frame";
};
$("expand").onclick = async () => {
  if (document.fullscreenElement) {
    await document.exitFullscreen();
    return;
  }
  if (stage.classList.contains("expanded")) {
    stage.classList.remove("expanded");
    return;
  }
  try {
    await stage.requestFullscreen();
  } catch {
    stage.classList.add("expanded");
  }
};
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") stage.classList.remove("expanded");
});
$("space").onclick = () => append(" ");
$("back").onclick = () => (text.value = text.value.slice(0, -1));
$("clear").onclick = () => (text.value = "");
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(text.value);
    $("copy").textContent = "Copied";
  } catch {
    text.select();
    $("copy").textContent = "Press Ctrl+C";
  }
  setTimeout(() => ($("copy").textContent = "Copy text"), 1800);
};
$("save").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text.value], { type: "text/plain" }));
  a.download = "signflow.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("about").onclick = () => {
  reset();
  $("credits").showModal();
};
const demo = $("demo"),
  diagram = $("diagram"),
  guide = $("guide"),
  ctx = diagram.getContext("2d");
let speed = 1;
function show() {
  const name = $("choice").value;
  clearInterval(timer);
  demo.pause();
  demo.hidden = !catalog.greetings[name];
  diagram.hidden = !demo.hidden;
  $("slow").hidden = !!catalog.poses[name];
  if (!demo.hidden) {
    demo.src = "./examples/" + encodeURIComponent(name) + ".mp4";
    demo.playbackRate = speed;
    demo.play().catch(() => {});
    $("help").textContent = catalog.greetings[name];
    return;
  }
  ctx.clearRect(0, 0, 480, 270);
  if (catalog.poses[name]) {
    const points = catalog.poses[name],
      flat = points.flat();
    const bounds = [0, 1].map((i) => {
      const values = flat.map((p) => p[i]);
      return [Math.min(...values), Math.max(...values)];
    });
    const scale = Math.min(
      ...bounds.map(([a, b], i) => (i ? 290 : 410) / (b - a)),
    );
    draw(
      ctx,
      points.map((h) =>
        h.map((p) =>
          bounds.map(
            ([a, b], i) =>
              (p[i] - (a + b) / 2) * scale * (i ? 0.75 : 1) + (i ? 135 : 240),
          ),
        ),
      ),
    );
    $("help").textContent =
      "Match the diagram with " +
      points.length +
      " hand(s). Each color represents one hand.";
  } else {
    $("help").textContent =
      "Copy the colored hands. Use the head and shoulders as reference points.";
    let i = 0;
    const render = () => {
      const [a, b, nose, ...points] =
        catalog.examples[name][i++ % catalog.examples[name].length];
      ctx.clearRect(0, 0, 480, 270);
      ctx.strokeStyle = "#9bb2c9";
      ctx.beginPath();
      ctx.ellipse(...nose, 28, 35, 0, 0, Math.PI * 2);
      ctx.moveTo(...a);
      ctx.lineTo(...b);
      ctx.stroke();
      draw(ctx, [points.slice(0, 21), points.slice(21)]);
    };
    render();
    timer = setInterval(render, 75 / speed);
  }
}
$("learn").onclick = () => {
  if (catalog) {
    reset();
    guide.showModal();
    show();
  }
};
$("choice").onchange = show;
$("slow").onclick = () => {
  speed = speed === 1 ? 0.5 : 1;
  $("slow").textContent = speed === 1 ? "Half speed" : "Normal speed";
  show();
};
$("close").onclick = () => guide.close();
guide.onclose = () => {
  demo.pause();
  clearInterval(timer);
};
$("try").onclick = () => {
  const pose = catalog.poses[$("choice").value];
  select(pose ? "letters" : "live");
  $("pair").checked = pose?.length === 2;
  guide.close();
};
