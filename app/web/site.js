"use strict";
/* Static pages: no API calls, so they work even when no database has any runs. */
const HERO_VISUAL = `
<figure class="visual">
<div class="scene3d" id="hero3d"><svg viewBox="0 0 560 250" role="img" aria-label="Example incident timeline with four layers. Image problem from 8 to 15 seconds, stream problem from 24 to 32 seconds.">
  <g class="vgrid">
    <line x1="110" y1="20" x2="110" y2="200"/><line x1="230" y1="20" x2="230" y2="200"/><line x1="350" y1="20" x2="350" y2="200"/><line x1="470" y1="20" x2="470" y2="200"/>
    <line x1="20" y1="65" x2="540" y2="65"/><line x1="20" y1="110" x2="540" y2="110"/><line x1="20" y1="155" x2="540" y2="155"/>
  </g>
  <g class="vlabel"><text x="20" y="48">Stream</text><text x="20" y="93">Image</text><text x="20" y="138">Inference</text><text x="20" y="183">Resources</text></g>
  <rect x="330" y="34" width="110" height="18" rx="3" class="vbar v-stream"/><rect x="440" y="34" width="60" height="18" rx="3" class="vrec"/>
  <rect x="150" y="79" width="90" height="18" rx="3" class="vbar v-image"/><rect x="240" y="79" width="60" height="18" rx="3" class="vrec"/>
  <g class="vlabel small"><text x="110" y="222" text-anchor="middle">10 s</text><text x="230" y="222" text-anchor="middle">20 s</text><text x="350" y="222" text-anchor="middle">30 s</text><text x="470" y="222" text-anchor="middle">40 s</text></g>
</svg></div>
<figcaption data-cap>Example only, not a real run. A dark image, then a lost stream. Dashed boxes are the recovery check before an incident closes.</figcaption>
</figure>`;

const HOME = `
<section class="hero">
  <div class="hero-text">
    <h1>Know when your camera or AI service stops working.</h1>
    <p class="lede">When the Camera Lies watches a camera-based AI system, finds problems, and writes a short report for each one: what was seen, the most likely cause, other possible causes, and what to check next.</p>
    <div class="actions">
      <a class="btn primary" href="#/overview">Get started</a>
      <a class="btn" href="#/manual">Read the user guide</a>
    </div>
  </div>
  ${HERO_VISUAL}
</section>

<section id="about-project" aria-labelledby="ab-h">
  <h2 id="ab-h">About the project</h2>
  <div class="prose">
    <p><strong>The problem.</strong> Camera AI fails quietly. A camera freezes, the picture goes dark or blurry, the detector crashes, or the computer runs out of power. The screen can still look fine while the AI sees nothing useful, and people lose hours guessing which part broke.</p>
    <p><strong>What this does.</strong> It checks the stream, the image, the detector service and the machine, groups related symptoms into one incident, and explains each incident in plain words with the evidence behind it. It only closes an incident after the problem has stayed away.</p>
    <p><strong>What it does not do.</strong> It does not judge whether the AI's predictions are right. A healthy camera can still feed a wrong model, so the dashboard says "Not evaluated" instead of guessing.</p>
  </div>
</section>

<section id="features" aria-labelledby="f-h">
  <h2 id="f-h">Features</h2>
  <div class="featlist">
    <div><h3>Stream health</h3><p>Finds missing frames, long gaps, a stalled stream, frozen video, delayed delivery and resolution changes.</p></div>
    <div><h3>Image quality</h3><p>Finds pictures that become too dark or blurred, compared with how the camera looked at the start.</p></div>
    <div><h3>Inference service</h3><p>Finds failed or slow detector calls. Seeing zero objects is not treated as a failure.</p></div>
    <div><h3>Machine resources</h3><p>Finds high CPU and memory use that could slow the pipeline down.</p></div>
    <div><h3>Reports that admit uncertainty</h3><p>Each report lists facts, a likely cause, other causes, missing evidence, and the next test to run.</p></div>
    <div><h3>Checked recovery</h3><p>An incident closes only after the problem has stayed away for a set time.</p></div>
    <div><h3>Built-in fault testing</h3><p>Inject simulated faults into a video to see whether the monitor notices them. Simulated runs are always labelled.</p></div>
    <div><h3>Live or recorded video</h3><p>Works on video files and on network streams (RTSP or HTTP) with automatic reconnect.</p></div>
  </div>
</section>

<section id="how" aria-labelledby="h-h">
  <h2 id="h-h">How it works</h2>
  <ol class="flow">
    <li><strong>Watch</strong><span>Read every frame. Measure the stream, the image, the detector and the machine.</span></li>
    <li><strong>Group</strong><span>Combine related symptoms into a single incident with a start time and severity.</span></li>
    <li><strong>Explain</strong><span>Write a report with the evidence and what is still unknown.</span></li>
    <li><strong>Verify</strong><span>Confirm the problem is really gone before closing the incident.</span></li>
  </ol>
</section>

<section id="start" aria-labelledby="s-h">
  <h2 id="s-h">Get started</h2>
  <div class="prose">
    <p>The fastest way to see everything is the demo. It uses made-up video with simulated faults, so no camera is needed.</p>
    <pre><code>pip install -e ".[web,test]"
python -m scripts.demo</code></pre>
    <p>To monitor your own video or camera, see the <a href="#/manual">user guide</a>. This dashboard shows the results of a monitoring run. It does not start one.</p>
  </div>
  <div class="actions"><a class="btn primary" href="#/overview">Open dashboard</a><a class="btn" href="#/about">Technical details</a></div>
  <div class="note status"><p><strong>Current status.</strong> A working prototype. Tested on synthetic video and one public pedestrian video, with faults injected on purpose. Not yet tested on a real RTSP camera. See the <a href="#/about">limitations</a>.</p></div>
</section>`;

const ABOUT = `
<h1>About and technical details</h1>
<p class="lede">How the system works and how well it has been tested. This page is for readers who want the details.</p>
<div class="prose about">
<h2>Method</h2>
<p>Four monitors produce <strong>observations</strong>, which are plain facts with a time. A separate incident engine decides what counts as an incident. Reports are written by fixed rules, not by a language model, so every statement can be traced to a measurement.</p>
<ul>
<li><strong>Stream:</strong> frame gaps, a 2 second stall timer, 10 identical frames in a row (frozen), delivery delay above 0.5 s.</li>
<li><strong>Image:</strong> brightness and sharpness compared with a baseline. A change must last 10 frames, and leaving a problem uses a looser threshold so the state does not flicker.</li>
<li><strong>Inference:</strong> service is down after 3 failed calls in a row, and slow after 3 calls above 0.5 s.</li>
<li><strong>Machine:</strong> CPU or memory above 90% for 5 samples.</li>
<li><strong>Incidents:</strong> Detected, Investigating, Recovering, Resolved. Resolving needs 6 quiet seconds by default.</li>
</ul>

<h2>Data and preprocessing</h2>
<ul>
<li><strong>Synthetic video</strong> (made with a fixed random seed) for the fault benchmark.</li>
<li><strong>One public pedestrian video</strong> from the OpenCV sample data, 80 seconds, for a real-footage check.</li>
<li><strong>coco128</strong>, a 128-image subset of COCO, for the detector check.</li>
<li><strong>Preprocessing:</strong> frames are converted to grey. Brightness is the mean pixel value. Sharpness is the variance of the Laplacian divided by brightness squared, so plain darkening is not mistaken for blur. The baseline is the median of the first 30 frames. The detector runs on CPU at image size 640.</li>
</ul>

<h2>Evaluation and performance</h2>
<div class="warnbox"><p><strong>Read this first.</strong> The fault tests use <strong>simulated</strong> faults on <strong>synthetic</strong> video, and the detector images were part of the model's training data. None of this is real-camera accuracy.</p></div>
<ul>
<li><strong>Fault benchmark:</strong> all 9 simulated faults found in 10 of 10 trials each, 0 false alarms in 800 simulated seconds. Detection delay ranged from 0.13 s (inference faults) to 4.4 s (CPU pressure).</li>
<li><strong>Real video check:</strong> no incidents on the clean clip, and all 4 injected faults found with the default thresholds. One clip only.</li>
<li><strong>Cost:</strong> about 1.7 ms per frame at 640x360 and 7 ms at 1280x720. In a 5-minute real-time run, about 5% of one CPU core and 11 MB over plain decoding.</li>
<li><strong>Detector under degradation (leaky data):</strong> F1 0.59 on clean images, 0.53 when darkened to 0.15, 0.46 with moderate blur and 0.25 with heavy blur. Blur hurts detection sooner than darkness.</li>
</ul>
<p>Full tables are on the <a href="#/performance">Performance</a> page.</p>

<h2>Known limitations</h2>
<ul>
<li>Not tested on a real RTSP camera. Thresholds are not tuned on real footage.</li>
<li>The baseline is taken from the first 30 frames, so a camera that is already bad at the start gives a bad baseline.</li>
<li>Frozen video is detected only when frames are byte-identical.</li>
<li>Live sources cannot measure delivery delay.</li>
<li>The dashboard is read-only and has no login. Incident image samples may show people; use <code>--no-samples</code> to turn them off.</li>
</ul>

<h2>Credits</h2>
<p>Built by the project owner with help from Claude (Anthropic). Uses OpenCV, NumPy, psutil, Ultralytics YOLO11, FastAPI and SQLite. The 15-part documentation in the <code>documentation/</code> folder has the full details.</p>
</div>`;

const MANUAL_SECTIONS = [
  ["m-start", "Quick start"], ["m-run", "Monitor a video or a live camera"], ["m-dash", "Reading the dashboard"],
  ["m-states", "Incident states"], ["m-report", "Reading a report"], ["m-pages", "The other pages"],
  ["m-cmd", "Command reference"], ["m-help", "Troubleshooting"], ["m-limits", "Limits"],
];

const MANUAL = `
<h1>User guide</h1>
<p class="lede">Everything you need to run the monitor and read what it shows.</p>
<nav class="toc" aria-label="Manual contents"><strong>Contents</strong><ol>${MANUAL_SECTIONS.map(([id, t]) => `<li><a href="#/manual" data-goto="${id}">${t}</a></li>`).join("")}</ol></nav>

<div class="manual prose">
<h2 id="m-start">1. Quick start</h2>
<p>Install, then run the demo. The demo uses made-up video with simulated faults, so you can see every screen without a camera.</p>
<pre><code>pip install -e ".[web,test]"
python -m scripts.demo</code></pre>
<p>Open <code>http://127.0.0.1:8000</code> and choose <strong>Open dashboard</strong>. The demo finds three simulated problems: a dark image, a frozen stream and a lost stream.</p>

<h2 id="m-run">2. Monitor a video or a live camera</h2>
<h3>A video file</h3>
<pre><code>python -m app.run --source my_video.mp4 --db data/incidents.db</code></pre>
<p>Add <code>--paced</code> to play in real time instead of a fast replay. Add <code>--detector yolo --detect-every 3</code> to also watch a real object detector (needs the <code>yolo</code> extra).</p>
<h3>A live camera</h3>
<pre><code>python -m app.run --source rtsp://user:pass@192.168.1.10/stream --live --fps 15 --max-seconds 600</code></pre>
<p>Press Ctrl-C to stop; the run is saved cleanly. Passwords in the address are hidden in the output and in storage. A live source has no trusted camera clock, so delivery delay cannot be measured on it.</p>
<h3>Test the monitor with simulated faults</h3>
<pre><code>python -m app.run --source my_video.mp4 \\
  --inject darken:10:15:0.2 --inject blur:18:23:9 \\
  --inject freeze:30:35 --inject interruption:45:50</code></pre>
<p>The format is <code>KIND:START:END[:PARAM]</code> in seconds. Kinds: <code>interruption</code>, <code>stop</code>, <code>freeze</code>, <code>delay</code> (seconds), <code>darken</code> (factor such as 0.2), <code>blur</code> (odd size such as 9). Runs with injected faults carry a <span class="tag">Simulated</span> tag everywhere.</p>
<h3>Show the results</h3>
<pre><code>python -m app.web --db data/incidents.db</code></pre>

<h2 id="m-dash">3. Reading the dashboard</h2>
<p>The <strong>Overview</strong> shows one box per layer for the selected run. Use the <strong>Run</strong> menu at the top to switch runs.</p>
<ul>
<li><strong>Active incident:</strong> the layer has a problem right now (red box).</li>
<li><strong>No active incident:</strong> nothing is wrong now. The number of resolved incidents is shown.</li>
<li><strong>Not monitored in this run:</strong> that layer was not running, for example no detector was used. This is not the same as healthy.</li>
<li><strong>Unknown:</strong> the run details are missing, so the monitor cannot tell.</li>
<li><strong>Predictions: Not evaluated live:</strong> the dashboard never claims the AI's answers are correct.</li>
</ul>
<p>A yellow bar saying <em>No update for over 30 seconds</em> means the run is marked as running but nothing has been written. The monitor may have stopped.</p>

<h2 id="m-states">4. Incident states</h2>
<ul>
<li><strong>Detected:</strong> a symptom has lasted long enough to count.</li>
<li><strong>Investigating:</strong> the problem is ongoing and more evidence is being collected.</li>
<li><strong>Recovering:</strong> the symptom stopped. The monitor is waiting to see that it stays away.</li>
<li><strong>Resolved:</strong> it stayed away for the full recovery time. If a run ends before that, the incident stays in Recovering and is not called resolved.</li>
</ul>

<h2 id="m-report">5. Reading a report</h2>
<p>Open any incident to see its report. Every report has the same five parts:</p>
<ol>
<li><strong>What we observed:</strong> measured facts only.</li>
<li><strong>Leading hypothesis:</strong> the most likely cause, stated as a hypothesis, not a fact.</li>
<li><strong>Alternatives:</strong> other causes that fit the same evidence.</li>
<li><strong>Missing evidence:</strong> what the monitor could not see.</li>
<li><strong>Next test:</strong> the cheapest check that would tell the causes apart.</li>
</ol>
<p>Use <strong>Export report</strong> on the incident page to save it as a Markdown file.</p>

<h2 id="m-pages">6. The other pages</h2>
<ul>
<li><strong>Incidents:</strong> a timeline with one row per layer, plus a list you can filter by category, severity, state and time.</li>
<li><strong>Performance:</strong> results of the fault-injection tests and a detector check. Read the warnings on that page: the tests used synthetic video and a small sample set.</li>
<li><strong>Configuration:</strong> the thresholds every monitor uses. This page is read-only. Change thresholds in code or with command options.</li>
</ul>

<h2 id="m-cmd">7. Command reference</h2>
<div class="scroll"><table>
<thead><tr><th>Command</th><th>What it does</th></tr></thead><tbody>
<tr><td><code>python -m app.run</code></td><td>Monitor a video file or, with <code>--live</code>, a stream.</td></tr>
<tr><td><code>python -m app.web</code></td><td>Start this dashboard (read-only). It needs an existing database.</td></tr>
<tr><td><code>python -m scripts.demo</code></td><td>Run the demo and start the dashboard.</td></tr>
<tr><td><code>python -m scripts.prune_runs --db FILE --keep 20</code></td><td>Delete old runs, keeping the newest 20.</td></tr>
<tr><td><code>python -m evaluation.benchmark</code></td><td>Run the fault-injection benchmark.</td></tr>
<tr><td><code>pytest -q</code></td><td>Run the automated tests.</td></tr>
</tbody></table></div>

<h2 id="m-help">8. Troubleshooting</h2>
<ul>
<li><strong>"Can't reach the data":</strong> check that <code>python -m app.web</code> is still running and the database file still exists.</li>
<li><strong>The dashboard will not start:</strong> run the monitor once first. The dashboard refuses to start without a database.</li>
<li><strong>"No update for over 30 seconds":</strong> the monitor may have stopped. Look at the terminal where it was started.</li>
<li><strong><code>--inject</code> is rejected:</strong> blur, darken and delay need a value. Without one the fault would do nothing.</li>
<li><strong>The first detector call is slow:</strong> the monitor warms the detector up first and does not count that time.</li>
<li><strong>Incident times drift in a real-time run:</strong> times use the moment frames arrive. If processing falls behind, they differ from the video's own time.</li>
</ul>

<h2 id="m-limits">9. Limits</h2>
<ul>
<li>It checks that the camera, image and AI service are healthy. It does not check that predictions are correct.</li>
<li>Tested on synthetic video and one public clip, with simulated faults. Not tested on a real RTSP camera yet.</li>
<li>Thresholds have not been tuned on your own footage. Expect some false alarms or misses until they are.</li>
<li>The dashboard is read-only and has no login. Keep it on <code>127.0.0.1</code> or a trusted network.</li>
<li>Each incident saves two shrunk images (a reference from the start and the last frame received). They may show people. Turn this off with <code>--no-samples</code>; deleting a run deletes its images.</li>
</ul>
</div>`;
