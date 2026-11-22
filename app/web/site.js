"use strict";
/* Static pages: no API calls, so they work even when no database has any runs. */
const HOME = `
<section class="hero">
  <h1>Know when your camera or AI service stops working.</h1>
  <p class="lede">When the Camera Lies watches a camera-based AI pipeline. It turns symptoms into incidents and writes a short report for each one: what was seen, the most likely cause, other possible causes, and what to check next.</p>
  <div class="actions">
    <a class="btn primary" href="#/overview">Open dashboard</a>
    <a class="btn" href="#/manual">Read the manual</a>
  </div>
  <div class="note"><p><strong>What it does not do.</strong> It does not judge whether the AI's predictions are right. A camera can be healthy while the model is wrong. The dashboard says "Not evaluated" instead of guessing.</p></div>
</section>

<section id="features" aria-labelledby="f-h">
  <h2 id="f-h">What it watches</h2>
  <div class="grid">
    <div class="card stream"><h3>Stream health</h3><p>Missing frames, long gaps, a stalled stream, frozen video, delayed delivery and resolution changes.</p></div>
    <div class="card image"><h3>Image quality</h3><p>Images that become too dark or blurred, compared with how the camera looked at the start of the run.</p></div>
    <div class="card inference"><h3>Inference service</h3><p>Failed detector calls and slow responses. Seeing zero objects is not treated as a failure.</p></div>
    <div class="card resource"><h3>Machine resources</h3><p>High CPU and memory use that could slow the pipeline down.</p></div>
  </div>

  <h2>What you get</h2>
  <div class="grid">
    <div class="card"><h3>One incident per problem</h3><p>Many small symptoms are grouped into a single incident with a clear start, end and severity.</p></div>
    <div class="card"><h3>Reports that admit uncertainty</h3><p>Each report lists facts, a leading hypothesis, alternatives, the evidence still missing, and the next test to run.</p></div>
    <div class="card"><h3>Recovery that is checked</h3><p>An incident is only marked resolved after the problem has stayed away for a set time.</p></div>
    <div class="card"><h3>Built-in fault testing</h3><p>You can inject simulated faults into a video to see whether the monitor notices them. Anything simulated is labelled.</p></div>
  </div>
</section>

<section aria-labelledby="h-h">
  <h2 id="h-h">How it works</h2>
  <ol class="flow">
    <li><strong>Watch</strong><span>Read every frame and measure the stream, the image, the detector and the machine.</span></li>
    <li><strong>Group</strong><span>Combine related symptoms into one incident.</span></li>
    <li><strong>Explain</strong><span>Write a report with evidence and uncertainty.</span></li>
    <li><strong>Verify</strong><span>Confirm the problem is really gone before closing it.</span></li>
  </ol>
  <div class="note status"><p><strong>Current status.</strong> A working prototype. It has been tested on synthetic video and one public pedestrian video, with faults injected on purpose. It has not yet been tested on a real RTSP camera. Read the <a href="#/manual" data-goto="m-limits">limits</a> in the manual.</p></div>
</section>`;

const MANUAL_SECTIONS = [
  ["m-start", "Quick start"], ["m-run", "Monitor a video or a live camera"], ["m-dash", "Reading the dashboard"],
  ["m-states", "Incident states"], ["m-report", "Reading a report"], ["m-pages", "The other pages"],
  ["m-cmd", "Command reference"], ["m-help", "Troubleshooting"], ["m-limits", "Limits"],
];

const MANUAL = `
<h1>Manual</h1>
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
<li>The dashboard is read-only, has no login and shows no image samples. Keep it on <code>127.0.0.1</code> or a trusted network.</li>
</ul>
</div>`;
