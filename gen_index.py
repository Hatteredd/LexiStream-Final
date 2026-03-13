# gen_index.py — run from Lexi_Stream project root: python gen_index.py
import os

out = os.path.join("templates", "index.html")

lines = []
A = lines.append

# ── Jinja2 boilerplate ──────────────────────────────────────────
A('{% extends "base.html" %}')
A("{% block title %}Welcome - Lexi-Stream{% endblock %}")
A("{% block content %}")
A(
    "<link rel=\"stylesheet\" href=\"{{ url_for('static', filename='css/landing.css') }}\">"
)
A('<div class="landing-v2">')
A("")

# ══════════════════════════════════════════════════════════════════
# HERO
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-hero" id="hero">')
A('  <canvas class="lv-hero__canvas" id="heroCanvas" aria-hidden="true"></canvas>')
A('  <div class="lv-hero__blobs" aria-hidden="true">')
A('    <div class="lv-blob lv-blob--a"></div>')
A('    <div class="lv-blob lv-blob--b"></div>')
A('    <div class="lv-blob lv-blob--c"></div>')
A("  </div>")
A('  <div class="lv-hero__body">')
A('    <div class="lv-fadein lv-hero__badge" style="--d:0s">')
A('      <span class="lv-hero__dot"></span>')
A("      AI-Powered Language Learning")
A("    </div>")
A('    <h1 class="lv-fadein lv-hero__title" style="--d:.14s">')
A(
    '      <span class="lv-grad">Lexi</span><span class="lv-hero__dash">-</span><span class="lv-grad-alt">Stream</span>'
)
A("    </h1>")
A('    <p class="lv-fadein lv-hero__sub" style="--d:.27s">')
A("      Intelligent Phonetic Analysis &amp; Literacy Framework")
A("    </p>")
A('    <p class="lv-fadein lv-hero__desc" style="--d:.40s">')
A("      Master your reading and speaking skills with AI-powered insights,")
A(
    "      real-time feedback, and personalized learning paths designed for your success."
)
A("    </p>")
A('    <div class="lv-fadein lv-hero__cta" style="--d:.53s">')
A('      <a href="{{ url_for(\'register\') }}" class="lv-btn-primary lv-ripple">')
A('        Start Learning Free <i class="fas fa-arrow-right"></i>')
A("      </a>")
A('      <a href="{{ url_for(\'login\') }}" class="lv-btn-ghost lv-ripple">')
A('        <i class="fas fa-sign-in-alt"></i>&nbsp;Login to Dashboard')
A("      </a>")
A("    </div>")
A('    <div class="lv-fadein lv-hero__pills" style="--d:.66s">')
A('      <div class="lv-pill">')
A('        <span class="lv-pill__val">AI</span>')
A('        <span class="lv-pill__lbl">Powered</span>')
A("      </div>")
A('      <div class="lv-pill__sep"></div>')
A('      <div class="lv-pill">')
A('        <span class="lv-pill__val">100%</span>')
A('        <span class="lv-pill__lbl">Free to Use</span>')
A("      </div>")
A('      <div class="lv-pill__sep"></div>')
A('      <div class="lv-pill">')
A('        <span class="lv-pill__val">24/7</span>')
A('        <span class="lv-pill__lbl">Available</span>')
A("      </div>")
A("    </div>")
A("  </div>")
A(
    '  <a href="#about" class="lv-fadein lv-scroll-cue" style="--d:.82s" aria-label="Scroll down">'
)
A("    <span>Scroll to explore</span>")
A('    <div class="lv-scroll-arrow"><i class="fas fa-chevron-down"></i></div>')
A("  </a>")
A("</section>")
A("")

# ══════════════════════════════════════════════════════════════════
# ABOUT
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-about lv-section" id="about">')
A('  <div class="lv-about__inner">')
A('    <div class="lv-about__text lv-reveal">')
A('      <div class="lv-sec-badge">About LexiStream</div>')
A(
    '      <h2 class="lv-sec-title-left">What is <span class="lv-grad">Lexi-Stream</span>?</h2>'
)
A('      <p class="lv-about__lead">')
A(
    "        LexiStream is a cutting-edge, AI-powered literacy platform built to transform"
)
A(
    "        how students and learners develop their reading, speaking, and language skills."
)
A("      </p>")
A('      <p class="lv-about__body">')
A(
    "        Designed with accessibility and intelligence at its core, LexiStream bridges the gap"
)
A(
    "        between traditional language learning and modern AI technology. Whether you are a student"
)
A(
    "        improving your fluency or tracking personal growth &mdash; LexiStream is your"
)
A("        all-in-one language companion.")
A("      </p>")
A('      <ul class="lv-checks">')
A('        <li class="lv-check"><i class="fas fa-check-circle"></i>')
A("          <span>Real-time speech analysis &amp; AI-driven feedback</span></li>")
A('        <li class="lv-check"><i class="fas fa-check-circle"></i>')
A("          <span>Personalized lessons and adaptive learning paths</span></li>")
A('        <li class="lv-check"><i class="fas fa-check-circle"></i>')
A("          <span>Comprehensive progress analytics &amp; goal tracking</span></li>")
A('        <li class="lv-check"><i class="fas fa-check-circle"></i>')
A("          <span>Built-in grammar, vocabulary &amp; pronunciation tools</span></li>")
A("      </ul>")
A(
    '      <a href="{{ url_for(\'register\') }}" class="lv-btn-primary lv-ripple" style="margin-top:1.75rem;">'
)
A('        Get Started Free <i class="fas fa-arrow-right"></i>')
A("      </a>")
A("    </div>")
A('    <div class="lv-about__vis lv-reveal" style="--i:1">')
A('      <div class="lv-orbit">')
A('        <div class="lv-orbit__hub"><i class="fas fa-book-open"></i></div>')
A('        <div class="lv-orbit-card lv-oc--a">')
A('          <i class="fas fa-microphone-alt"></i><span>Speech</span>')
A("        </div>")
A('        <div class="lv-orbit-card lv-oc--b">')
A('          <i class="fas fa-robot"></i><span>AI</span>')
A("        </div>")
A('        <div class="lv-orbit-card lv-oc--c">')
A('          <i class="fas fa-chart-bar"></i><span>Analytics</span>')
A("        </div>")
A('        <div class="lv-orbit-card lv-oc--d">')
A('          <i class="fas fa-spell-check"></i><span>Grammar</span>')
A("        </div>")
A("      </div>")
A("    </div>")
A("  </div>")
A("</section>")
A("")

# ══════════════════════════════════════════════════════════════════
# FEATURES
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-features lv-section" id="features">')
A('  <div class="lv-sec-header lv-reveal">')
A('    <div class="lv-sec-badge">Features</div>')
A(
    '    <h2 class="lv-sec-title">Why Choose <span class="lv-grad">Lexi-Stream</span>?</h2>'
)
A(
    '    <p class="lv-sec-sub">Everything you need to master language &mdash; all in one place.</p>'
)
A("  </div>")
A('  <div class="lv-feat-grid">')

features = [
    (
        "fa-microphone-alt",
        "Speech Recording",
        "Record and analyze reading exercises with advanced phonetic processing for instant accuracy scores.",
    ),
    (
        "fa-robot",
        "AI Feedback",
        "Get instant, constructive AI feedback that helps you identify mistakes and improve faster every session.",
    ),
    (
        "fa-graduation-cap",
        "Curated Lessons",
        "Choose from a rich library of lessons tailored to your reading level and specific learning goals.",
    ),
    (
        "fa-chart-line",
        "Progress Analytics",
        "Visualize your improvement over time with beautiful performance charts and detailed trend insights.",
    ),
    (
        "fa-spell-check",
        "Grammar Checker",
        "Polish your writing instantly with our AI grammar tool that catches errors and suggests improvements.",
    ),
    (
        "fa-headphones-alt",
        "Pronunciation Guide",
        "Master pronunciation with our audio tools and real-time comparison to perfect your clarity and accent.",
    ),
]
for i, (icon, title, desc) in enumerate(features):
    A('    <div class="lv-feat-card lv-reveal" style="--i:' + str(i) + '">')
    A('      <div class="lv-feat-icon"><i class="fas ' + icon + '"></i></div>')
    A("      <h3>" + title + "</h3>")
    A("      <p>" + desc + "</p>")
    A('      <div class="lv-feat-shine" aria-hidden="true"></div>')
    A("    </div>")

A("  </div>")
A("</section>")
A("")

# ══════════════════════════════════════════════════════════════════
# HOW IT WORKS
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-how lv-section">')
A('  <div class="lv-sec-header lv-reveal">')
A('    <div class="lv-sec-badge">How It Works</div>')
A(
    '    <h2 class="lv-sec-title">Start in <span class="lv-grad">3 Simple Steps</span></h2>'
)
A("  </div>")
A('  <div class="lv-steps">')

steps = [
    (
        "01",
        "fa-user-plus",
        "Create Account",
        "Sign up for free and set up your personalized learning profile in just a few seconds.",
    ),
    (
        "02",
        "fa-book-reader",
        "Pick a Lesson",
        "Browse our curated library and choose a reading or speaking exercise to practice.",
    ),
    (
        "03",
        "fa-trophy",
        "Track Progress",
        "Record sessions, receive AI feedback, and watch your fluency scores climb over time.",
    ),
]
for si, (num, icon, title, desc) in enumerate(steps):
    A('    <div class="lv-step lv-reveal" style="--i:' + str(si * 2) + '">')
    A('      <div class="lv-step__num">' + num + "</div>")
    A('      <div class="lv-step__icon"><i class="fas ' + icon + '"></i></div>')
    A("      <h3>" + title + "</h3>")
    A("      <p>" + desc + "</p>")
    A("    </div>")
    if si < 2:
        A(
            '    <div class="lv-step-conn lv-reveal" style="--i:'
            + str(si * 2 + 1)
            + '" aria-hidden="true">'
        )
        A('      <i class="fas fa-long-arrow-alt-right"></i>')
        A("    </div>")

A("  </div>")
A("</section>")
A("")

# ══════════════════════════════════════════════════════════════════
# DEVELOPERS
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-devs lv-section" id="developers">')
A('  <div class="lv-sec-header lv-reveal">')
A('    <div class="lv-sec-badge">The Team</div>')
A('    <h2 class="lv-sec-title">Meet the <span class="lv-grad">Developers</span></h2>')
A('    <p class="lv-sec-sub">Built with passion by future engineers from<br>')
A("      <strong>Technological University of the Philippines &ndash; Taguig</strong>")
A("    </p>")
A('    <div class="lv-dev-meta">')
A(
    '      <span class="lv-meta-chip"><i class="fas fa-university"></i>&nbsp;TUP-Taguig</span>'
)
A(
    '      <span class="lv-meta-chip"><i class="fas fa-layer-group"></i>&nbsp;BSIT-S-2A</span>'
)
A(
    '      <span class="lv-meta-chip"><i class="fas fa-calendar-alt"></i>&nbsp;A.Y. 2025&ndash;2026</span>'
)
A("    </div>")
A("  </div>")
A('  <div class="lv-dev-grid">')

devs = [
    ("P", "a", "Pabalan", [("fa-server", "Backend"), ("fa-palette", "UI/UX")]),
    ("E", "b", "Estanes", [("fa-database", "Database"), ("fa-robot", "AI/ML")]),
    (
        "M",
        "c",
        "Matabile",
        [("fa-layer-group", "Frontend"), ("fa-chart-bar", "Analytics")],
    ),
    ("O", "d", "Ocampo", [("fa-microphone", "Speech"), ("fa-shield-alt", "Security")]),
]
for di, (initial, color, name, tags) in enumerate(devs):
    A('    <div class="lv-dev-card lv-reveal" style="--i:' + str(di) + '">')
    A('      <div class="lv-dev-glow lv-glow-' + color + '" aria-hidden="true"></div>')
    A('      <div class="lv-dev-avatar lv-av-' + color + '">')
    A("        <span>" + initial + "</span>")
    A('        <div class="lv-dev-ring"></div>')
    A("      </div>")
    A('      <h3 class="lv-dev-name">' + name + "</h3>")
    A('      <p class="lv-dev-role">Full-Stack Developer</p>')
    A('      <div class="lv-dev-tags">')
    for icon, label in tags:
        A(
            '        <span class="lv-dev-tag"><i class="fas '
            + icon
            + '"></i> '
            + label
            + "</span>"
        )
    A("      </div>")
    A("    </div>")

A("  </div>")
A('  <div class="lv-school-card lv-reveal">')
A('    <div class="lv-school-icon"><i class="fas fa-university"></i></div>')
A('    <div class="lv-school-info">')
A("      <h4>Technological University of the Philippines &ndash; Taguig</h4>")
A(
    "      <p>Bachelor of Science in Information Technology &nbsp;&middot;&nbsp; Section <strong>BSIT-S-2A</strong></p>"
)
A("    </div>")
A("  </div>")
A("</section>")
A("")

# ══════════════════════════════════════════════════════════════════
# CTA
# ══════════════════════════════════════════════════════════════════
A('<section class="lv-cta lv-section lv-reveal">')
A('  <div class="lv-cta__card">')
A('    <div class="lv-cta__glow" aria-hidden="true"></div>')
A(
    '    <div class="lv-sec-badge lv-sec-badge--light">Start Today &mdash; It\'s Free</div>'
)
A('    <h2 class="lv-cta__title">Ready to elevate your literacy?</h2>')
A('    <p class="lv-cta__body">')
A("      Join and start improving your reading and speaking fluency every day &mdash;")
A("      completely free, no credit card needed.")
A("    </p>")
A('    <div class="lv-cta__btns">')
A(
    '      <a href="{{ url_for(\'register\') }}" class="lv-btn-primary lv-btn-light lv-ripple">'
)
A('        Create Free Account <i class="fas fa-arrow-right"></i>')
A("      </a>")
A('      <a href="{{ url_for(\'login\') }}" class="lv-cta__link">')
A("        Already have an account? <strong>Login</strong>")
A("      </a>")
A("    </div>")
A("  </div>")
A("</section>")
A("")
A("</div><!-- /landing-v2 -->")
A("{% endblock %}")
A("")

# ══════════════════════════════════════════════════════════════════
# SCRIPTS BLOCK — canvas particles + scroll reveal + ripple
# ══════════════════════════════════════════════════════════════════
A("{% block scripts %}")
A("<script>")
A("(function() {")
A("  // ── Canvas particles ───────────────────────────────")
A('  var c = document.getElementById("heroCanvas");')
A("  if (!c) return;")
A('  var ctx = c.getContext("2d");')
A("  var dots = [];")
A("  function resize() { c.width = c.offsetWidth; c.height = c.offsetHeight; }")
A("  resize();")
A('  window.addEventListener("resize", resize);')
A("  for (var i = 0; i < 55; i++) {")
A("    dots.push({ x: Math.random() * c.width, y: Math.random() * c.height,")
A("      r: Math.random() * 2 + 0.5,")
A("      vx: (Math.random() - 0.5) * 0.45,")
A("      vy: (Math.random() - 0.5) * 0.45,")
A("      a: Math.random() * 0.45 + 0.1 });")
A("  }")
A("  function draw() {")
A("    ctx.clearRect(0, 0, c.width, c.height);")
A("    dots.forEach(function(d) {")
A("      d.x += d.vx; d.y += d.vy;")
A("      if (d.x < 0 || d.x > c.width)  d.vx *= -1;")
A("      if (d.y < 0 || d.y > c.height) d.vy *= -1;")
A("      ctx.beginPath();")
A("      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);")
A('      ctx.fillStyle = "rgba(82,179,105," + d.a + ")";')
A("      ctx.fill();")
A("    });")
A("    requestAnimationFrame(draw);")
A("  }")
A("  draw();")
A("")
A("  // ── Scroll reveal (.lv-reveal → .lv-in) ──────────")
A("  var obs = new IntersectionObserver(function(entries) {")
A("    entries.forEach(function(e) {")
A(
    '      if (e.isIntersecting) { e.target.classList.add("lv-in"); obs.unobserve(e.target); }'
)
A("    });")
A('  }, { threshold: 0.1, rootMargin: "0px 0px -45px 0px" });')
A(
    '  document.querySelectorAll(".lv-reveal").forEach(function(el) { obs.observe(el); });'
)
A("")
A("  // ── Ripple (.lv-ripple) ────────────────────────────")
A('  document.addEventListener("click", function(e) {')
A('    var btn = e.target.closest(".lv-ripple");')
A("    if (!btn) return;")
A("    var rect = btn.getBoundingClientRect();")
A("    var size = Math.max(rect.width, rect.height);")
A("    var x    = e.clientX - rect.left - size / 2;")
A("    var y    = e.clientY - rect.top  - size / 2;")
A('    var wave = document.createElement("span");')
A('    wave.className = "lv-ripple-wave";')
A(
    '    wave.style.cssText = "width:" + size + "px;height:" + size + "px;left:" + x + "px;top:" + y + "px;";'
)
A("    btn.appendChild(wave);")
A(
    "    setTimeout(function() { if (wave.parentNode) wave.parentNode.removeChild(wave); }, 700);"
)
A("  });")
A("}());")
A("</script>")
A("{% endblock %}")

# ── Write file ──────────────────────────────────────────────────
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

print("Written:", out, "(" + str(len(lines)) + " lines)")
