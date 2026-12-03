const $ = id => document.getElementById(id);
let interview, index, results, started, rec, listening = false;

function show(id) {
  ["auth", "setup", "interview", "report"].forEach(s => $(s).hidden = s !== id);
  $("logout").hidden = id === "auth";
  $("msg").textContent = "";
}

async function api(url, body) {
  const opt = body === undefined ? {} : { method: "POST", body };
  if (body && !(body instanceof FormData)) {
    opt.body = JSON.stringify(body);
    opt.headers = { "Content-Type": "application/json" };
  }
  const r = await fetch(url, opt);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { $("msg").textContent = data.error || "Something went wrong."; throw new Error(r.status); }
  return data;
}

function add(parent, tag, text) {
  const e = document.createElement(tag);
  e.textContent = text;
  parent.appendChild(e);
  return e;
}

async function home() {
  const h = await api("/api/history");
  show("setup");
  $("history").textContent = "";
  h.forEach(i => add($("history"), "li", `${i.date}: ${i.role}, average ${i.average}/10 (${i.answered} answered)`));
}

document.querySelectorAll("[data-auth]").forEach(b => b.onclick = async () => {
  await api("/api/" + b.dataset.auth, { name: $("name").value, password: $("password").value });
  $("password").value = "";
  home();
});
$("logout").onclick = async () => { stopMic(); await api("/api/logout", {}); show("auth"); };

$("form").onsubmit = async e => {
  e.preventDefault();
  const button = e.target.querySelector("button");
  button.disabled = true;
  try {
    interview = await api("/api/interview", new FormData(e.target));
    index = 0; results = [];
    show("interview"); ask();
  } finally { button.disabled = false; }
};

function ask() {
  $("count").textContent = `Question ${index + 1} of ${interview.questions.length}`;
  $("question").textContent = interview.questions[index];
  $("answer").value = "";
  started = Date.now();
}

$("speak").onclick = () => speechSynthesis.speak(new SpeechSynthesisUtterance($("question").textContent));

let micStart = 0, spoken = 0;
function stopMic() { if (listening) { rec.stop(); } }
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!Speech) { $("mic").disabled = true; $("mic").textContent = "Microphone needs Chrome or Edge"; }
$("mic").onclick = () => {
  if (listening) return stopMic();
  rec = new Speech();
  rec.continuous = true; rec.lang = "en-IN";
  rec.onresult = e => {
    for (let i = e.resultIndex; i < e.results.length; i++)
      if (e.results[i].isFinal) $("answer").value += e.results[i][0].transcript + " ";
  };
  rec.onerror = e => $("msg").textContent = "Microphone error: " + e.error;
  rec.onend = () => { listening = false; spoken += (Date.now() - micStart) / 1000; $("mic").textContent = "Start microphone"; };
  rec.start(); listening = true; micStart = Date.now(); $("mic").textContent = "Stop microphone";
};

$("submit").onclick = async () => {
  stopMic();
  $("submit").disabled = true;
  try {
    // Speaking pace is measured only when the microphone was used.
    const seconds = spoken || (micStart > started ? (Date.now() - micStart) / 1000 : 0);
    const data = await api(`/api/interview/${interview.id}/answer`, { answer: $("answer").value, seconds });
    results.push(data.result); spoken = 0; micStart = 0;
    if (data.done) report(); else { index++; ask(); }
  } finally { $("submit").disabled = false; }
};

function report() {
  show("report");
  const avg = results.reduce((s, r) => s + r.score, 0) / results.length;
  $("total").textContent = `Overall score: ${avg.toFixed(1)}/10`;
  $("details").textContent = "";
  results.forEach(r => {
    const c = add($("details"), "div", ""); c.className = "card";
    add(c, "h3", r.question);
    add(c, "p", `Score: ${r.score}/10` + (r.mode === "rules" ? " (offline estimate)" : ""));
    add(c, "p", r.feedback);
    add(c, "p", `Words: ${r.words} | Filler words: ${r.fillers}` + (r.wpm ? ` | Pace: ${r.wpm} words/min` : ""));
  });
}
$("again").onclick = home;
home().catch(() => show("auth"));
