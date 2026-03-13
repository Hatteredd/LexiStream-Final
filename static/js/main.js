// Main JavaScript file for LexiStream

let voices = [];

/**
 * Speak a word using the browser's text-to-speech API.
 * @param {string} word - The word to pronounce
 * @param {string} lang - Language code (default: en-US)
 */
function speakWord(word, lang, rate) {
  if (!word || typeof word !== "string") return;
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(word.trim());
    utterance.lang = lang || "en-US";
    utterance.rate = rate || 0.9;
    
    // ── Try to find a female voice ──
    const currentVoices = window.speechSynthesis.getVoices();
    const availableVoices = currentVoices.length > 0 ? currentVoices : voices;
    
    if (availableVoices.length > 0) {
      const langCode = lang || "en-US";
      const femaleVoice = availableVoices.find(v => {
        const name = v.name.toLowerCase();
        return (name.includes('female') || 
                name.includes('samantha') || 
                name.includes('zira') || 
                name.includes('victoria') || 
                name.includes('hazel') || 
                name.includes('susan') || 
                (name.includes('google') && name.includes('english') && !name.includes('male'))) && 
               v.lang.startsWith(langCode.split('-')[0]);
      });
      if (femaleVoice) {
        utterance.voice = femaleVoice;
      }
    }

    window.speechSynthesis.speak(utterance);
  } else {
    alert("Text-to-speech is not supported in your browser.");
  }
}

document.addEventListener("DOMContentLoaded", function () {
  // ── 1. Speech Synthesis ─────────────────────────────────────
  function loadVoices() {
    voices = window.speechSynthesis.getVoices();
  }
  if ("speechSynthesis" in window) {
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
  }

  document.addEventListener("click", function (e) {
    const btn = e.target.closest(".speak-btn");
    if (btn) {
      e.preventDefault();
      const word = btn.getAttribute("data-word");
      if (word) speakWord(word);
    }
  });

  // ── 2. UI Toggles ───────────────────────────────────────────
  const toggleCanvasBtn = document.getElementById("toggleCanvasBtn");
  if (toggleCanvasBtn) {
    toggleCanvasBtn.addEventListener("click", function () {
      document.body.classList.toggle("full-canvas");
    });
  }

  // ── 3. Flash Messages ───────────────────────────────────────
  function dismissFlash(el) {
    if (!el || el.dataset.dismissing) return;
    el.dataset.dismissing = "1";
    el.style.transition = "all 0.4s cubic-bezier(0.4, 0, 0.2, 1)";
    el.style.opacity = "0";
    el.style.transform = "translateY(-12px) scale(0.95)";
    el.style.maxHeight = "0";
    el.style.margin = "0";
    el.style.padding = "0";
    setTimeout(() => el.remove(), 450);
  }

  document.querySelectorAll(".flash-message").forEach((msg, i) => {
    setTimeout(() => dismissFlash(msg), 6000 + i * 300);
  });

  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".flash-close");
    if (btn) dismissFlash(btn.closest(".flash-message"));
  });

  // ── 4. Animations & Reveal ──────────────────────────────────
  const revealObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('active');
        revealObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1, rootMargin: "0px 0px -50px 0px" });

  document.querySelectorAll('.reveal, .card, .stats-card, .management-card').forEach(el => {
    el.classList.add('reveal');
    revealObserver.observe(el);
  });

  // ── 5. Counter Animation ─────────────────────────────────────
  function animateValue(element, start, end, duration) {
    let startTimestamp = null;
    const step = (timestamp) => {
      if (!startTimestamp) startTimestamp = timestamp;
      const progress = Math.min((timestamp - startTimestamp) / duration, 1);
      const current = Math.floor(progress * (end - start) + start);
      element.textContent = current;
      if (progress < 1) {
        window.requestAnimationFrame(step);
      } else {
        element.textContent = end;
      }
    };
    window.requestAnimationFrame(step);
  }

  document.querySelectorAll(".stat-info h3, .stat-value").forEach((stat) => {
    const text = stat.textContent.trim();
    const number = parseInt(text.replace(/[^0-9]/g, ''));
    if (!isNaN(number) && number > 0) {
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && !entry.target.dataset.animated) {
            entry.target.dataset.animated = "true";
            animateValue(entry.target, 0, number, 1500);
          }
        });
      }, { threshold: 0.5 });
      observer.observe(stat);
    }
  });

  // ── 6. Interactive Effects ──────────────────────────────────
  document.querySelectorAll('.btn, .card, .stats-card').forEach(el => {
    el.addEventListener('mousedown', () => {
      el.style.transform = 'scale(0.97) translateY(2px)';
    });
    el.addEventListener('mouseup', () => {
      el.style.transform = '';
    });
    el.addEventListener('mouseleave', () => {
      el.style.transform = '';
    });
  });

  // ── 7. Auto-Stop Audio on Tab Change ────────────────────────
  function stopAllAudio() {
    // Stop Text-to-Speech
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    // Stop all <audio> elements
    document.querySelectorAll('audio').forEach(audio => {
      audio.pause();
      audio.currentTime = 0; // Reset to start
    });
  }

  // Handle visibility change (switching tabs)
  document.addEventListener("visibilitychange", function() {
    if (document.hidden) {
      stopAllAudio();
    }
  });

  // Handle navigating away from the page
  window.addEventListener("pagehide", stopAllAudio);
  window.addEventListener("beforeunload", stopAllAudio);

  // ── 8. Lesson modal (lessons page) ───────────────────────────
  const lessonModal = document.getElementById("lessonModal");
  if (lessonModal) {
    const modalTitle = lessonModal.querySelector(".lesson-modal-title");
    const modalBody = lessonModal.querySelector(".lesson-modal-body");

    function openLessonModal(card) {
      if (!card || !modalTitle || !modalBody) return;
      const titleEl = card.querySelector("h3");
      const fullContentEl = card.querySelector(".lesson-full-content");
      const title = titleEl ? titleEl.textContent.trim() : "";
      const content = fullContentEl ? fullContentEl.textContent.trim() : "";

      modalTitle.textContent = title;
      modalBody.textContent = content;

      lessonModal.classList.add("is-open");
      lessonModal.setAttribute("aria-hidden", "false");
      document.body.style.overflow = "hidden";
    }

    function closeLessonModal() {
      lessonModal.classList.remove("is-open");
      lessonModal.setAttribute("aria-hidden", "true");
      document.body.style.overflow = "";
    }

    document.addEventListener("click", (e) => {
      const viewBtn = e.target.closest(".lesson-view-btn");
      if (viewBtn) {
        const card = viewBtn.closest(".lesson-card");
        if (card) openLessonModal(card);
        return;
      }

      const cardClick = e.target.closest(".lesson-card");
      if (cardClick && !e.target.closest(".lesson-actions")) {
        openLessonModal(cardClick);
        return;
      }

      if (
        e.target.closest(".lesson-modal-close") ||
        e.target.classList.contains("lesson-modal-backdrop")
      ) {
        closeLessonModal();
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && lessonModal.classList.contains("is-open")) {
        closeLessonModal();
      }
    });
  }
});


// ── 9. Navbar hide-on-scroll + page-load fade ──────────────────
(function () {
  // Fade page in on load
  document.body.style.opacity = '0';
  document.body.style.transition = 'opacity 0.4s ease';
  window.addEventListener('load', function () {
    document.body.style.opacity = '1';
  });

  // Smooth navbar hide/show on scroll
  var lastY = 0;
  var navbar = document.querySelector('.navbar');
  window.addEventListener('scroll', function () {
    var y = window.scrollY;
    if (navbar) {
      if (y > lastY && y > 80) {
        navbar.style.transform = 'translateY(-100%)';
      } else {
        navbar.style.transform = 'translateY(0)';
      }
    }
    lastY = y;
  }, { passive: true });
}());

// ── 10. Global button press microinteraction ──────────────────
document.addEventListener('mousedown', function (e) {
  var btn = e.target.closest('.btn, .btn-primary, .btn-secondary, .btn-outline, button[type="submit"]');
  if (btn && !btn.disabled) {
    btn.style.transition = 'transform 0.1s ease, box-shadow 0.1s ease';
    btn.style.transform = 'translateY(3px) scale(0.97)';
  }
});
document.addEventListener('mouseup', function (e) {
  var btn = e.target.closest('.btn, .btn-primary, .btn-secondary, .btn-outline, button[type="submit"]');
  if (btn) {
    setTimeout(function () { btn.style.transform = ''; btn.style.transition = ''; }, 150);
  }
});

// ── 11. Input focus label lift ────────────────────────────────
document.querySelectorAll('input, textarea, select').forEach(function (inp) {
  inp.addEventListener('focus', function () {
    var lbl = inp.closest('.form-group') && inp.closest('.form-group').querySelector('label');
    if (lbl) lbl.style.color = 'var(--green-base)';
  });
  inp.addEventListener('blur', function () {
    var lbl = inp.closest('.form-group') && inp.closest('.form-group').querySelector('label');
    if (lbl) lbl.style.color = '';
  });
});
