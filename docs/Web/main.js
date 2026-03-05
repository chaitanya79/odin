// ============================================
//  ODIN — Interactive Architecture JS
// ============================================

// ---- Neural Canvas Background ----
(function initNeural() {
    const canvas = document.getElementById('neural-canvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let W, H, nodes = [], animId;

    const NODE_COUNT = 55;
    const MAX_DIST = 160;
    const COLORS = ['129,140,248', '34,211,238', '192,132,252', '245,158,11'];

    function resize() {
        W = canvas.width = window.innerWidth;
        H = canvas.height = window.innerHeight;
    }

    function initNodes() {
        nodes = Array.from({ length: NODE_COUNT }, () => ({
            x: Math.random() * W,
            y: Math.random() * H,
            vx: (Math.random() - 0.5) * 0.5,
            vy: (Math.random() - 0.5) * 0.5,
            r: Math.random() * 2 + 1,
            color: COLORS[Math.floor(Math.random() * COLORS.length)]
        }));
    }

    function draw() {
        ctx.clearRect(0, 0, W, H);

        // Draw edges
        for (let i = 0; i < nodes.length; i++) {
            for (let j = i + 1; j < nodes.length; j++) {
                const dx = nodes[i].x - nodes[j].x;
                const dy = nodes[i].y - nodes[j].y;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist < MAX_DIST) {
                    const alpha = (1 - dist / MAX_DIST) * 0.35;
                    ctx.beginPath();
                    ctx.moveTo(nodes[i].x, nodes[i].y);
                    ctx.lineTo(nodes[j].x, nodes[j].y);
                    ctx.strokeStyle = `rgba(${nodes[i].color},${alpha})`;
                    ctx.lineWidth = .8;
                    ctx.stroke();
                }
            }
        }

        // Draw nodes
        nodes.forEach(n => {
            ctx.beginPath();
            ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(${n.color},0.7)`;
            ctx.fill();
            n.x += n.vx; n.y += n.vy;
            if (n.x < 0 || n.x > W) n.vx *= -1;
            if (n.y < 0 || n.y > H) n.vy *= -1;
        });

        animId = requestAnimationFrame(draw);
    }

    window.addEventListener('resize', () => { resize(); });
    resize();
    initNodes();
    draw();

    // Pause when hero is out of view to save CPU
    const hero = document.getElementById('hero');
    const obs = new IntersectionObserver(([e]) => {
        if (e.isIntersecting) draw();
        else cancelAnimationFrame(animId);
    });
    obs.observe(hero);
})();

// ---- Scroll Fade-Up Animations ----
(function initFadeUp() {
    const targets = [
        '.problem-card', '.law-card', '.layer-header',
        '.agent-card', '.artifact-showcase', '.forge-innovation',
        '.svc-row', '.sec-card', '.pipe-node', '.stat'
    ].join(',');

    const els = document.querySelectorAll(targets);
    els.forEach((el, i) => {
        el.classList.add('fade-up');
        el.style.transitionDelay = `${(i % 4) * 80}ms`;
    });

    const io = new IntersectionObserver((entries) => {
        entries.forEach(e => {
            if (e.isIntersecting) { e.target.classList.add('visible'); io.unobserve(e.target); }
        });
    }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });

    els.forEach(el => io.observe(el));
})();

// ---- Active Nav Highlight ----
(function initActiveNav() {
    const sections = document.querySelectorAll('section[id]');
    const navLinks = document.querySelectorAll('.nav-links a');

    const io = new IntersectionObserver((entries) => {
        entries.forEach(e => {
            if (e.isIntersecting) {
                navLinks.forEach(a => {
                    a.style.color = a.getAttribute('href') === `#${e.target.id}` ? '#fff' : '';
                });
            }
        });
    }, { threshold: 0.4 });

    sections.forEach(s => io.observe(s));
})();

// ---- Nav scroll shadow ----
window.addEventListener('scroll', () => {
    const nav = document.getElementById('topnav');
    nav.style.boxShadow = window.scrollY > 20 ? '0 4px 40px rgba(0,0,0,.5)' : '';
});

// ---- Layer hover glow effect ----
document.querySelectorAll('.agent-card').forEach(card => {
    card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = ((e.clientX - rect.left) / rect.width) * 100;
        const y = ((e.clientY - rect.top) / rect.height) * 100;
        card.style.background = `radial-gradient(circle at ${x}% ${y}%, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.02) 60%)`;
    });
    card.addEventListener('mouseleave', () => {
        card.style.background = '';
    });
});

// ---- Stat counter animation ----
(function initCounters() {
    const stats = document.querySelectorAll('.stat-n');
    const io = new IntersectionObserver((entries) => {
        entries.forEach(e => {
            if (!e.isIntersecting) return;
            const el = e.target;
            const targetText = el.textContent.trim();
            const num = parseInt(targetText.replace(/\D/g, ''));
            if (isNaN(num) || num === 0) return;
            const suffix = targetText.replace(/[0-9]/g, '');
            let start = 0;
            const duration = 1200;
            const step = 16;
            const increment = num / (duration / step);
            const timer = setInterval(() => {
                start += increment;
                if (start >= num) { el.textContent = targetText; clearInterval(timer); return; }
                el.textContent = Math.floor(start) + suffix;
            }, step);
            io.unobserve(el);
        });
    }, { threshold: 1 });
    stats.forEach(s => io.observe(s));
})();

// ---- Code block copy on click ----
document.querySelectorAll('.code-block').forEach(block => {
    block.title = 'Click to copy';
    block.style.cursor = 'pointer';
    block.addEventListener('click', () => {
        const text = block.innerText;
        navigator.clipboard.writeText(text).then(() => {
            const label = document.createElement('span');
            label.textContent = '✓ Copied';
            label.style.cssText = 'position:fixed;bottom:1.5rem;right:1.5rem;background:#10b981;color:#fff;padding:.5rem 1rem;border-radius:8px;font-size:.85rem;z-index:999;transition:opacity .5s';
            document.body.appendChild(label);
            setTimeout(() => { label.style.opacity = '0'; setTimeout(() => label.remove(), 500); }, 2000);
        });
    });
});
