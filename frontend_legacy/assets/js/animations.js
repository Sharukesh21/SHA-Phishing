/**
 * animations.js
 * GSAP Timelines and Interactive Effects for SHA Premium UI
 * Fully fixed version — no blinking, no hidden login, no broken paths
 */

document.addEventListener('DOMContentLoaded', () => {
    // ── FAILSAFE: make everything visible immediately ───────────────────────
    // This runs before GSAP, so if GSAP crashes or takes too long the
    // user still sees the page. GSAP will then animate on top of this.
    document.querySelectorAll('aside, main, header, #main-content-area').forEach(el => {
        el.style.opacity = '1';
        el.style.visibility = 'visible';
        el.style.transform = 'none';
    });

    // Always make body visible immediately — prevent any hidden state
    document.body.classList.add('app-ready');

    // 1. Initialize Hologram Background
    initHologramBackground();

    // 2. Cursor Parallax Effect
    initCursorParallax();

    // 3. Splash Screen Logic (Once per session, only on login page)
    const isLoginPage = document.querySelector('#authForm') !== null;
    const isInnerPage = document.querySelector('aside') !== null;

    if (isLoginPage) {
        // Always show login page immediately — no splash
        showLoginPage();
    } else if (isInnerPage) {
        // Dashboard/inner pages: splash once then smooth entry
        const hasToken = localStorage.getItem('access_token');
        if (hasToken && !localStorage.getItem('splashDone')) {
            playSplashScreen();
        } else {
            playPageEntry();
        }
    } else {
        playPageEntry();
    }

    // 4. Hook up page transitions to all sidebar links
    initPageTransitions();
});

function showLoginPage() {
    // Fade in login card cleanly
    const card = document.querySelector('.glass-panel');
    if (card) {
        card.style.opacity = '0';
        card.style.transform = 'translateY(20px)';
        // Use a tiny delay to let Tailwind render
        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                card.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
                card.style.opacity = '1';
                card.style.transform = 'translateY(0)';
            });
        });
    }
}

function initHologramBackground() {
    const bg = document.createElement('div');
    bg.className = 'hologram-bg';
    
    const orb1 = document.createElement('div');
    orb1.className = 'orb-1';
    
    const orb2 = document.createElement('div');
    orb2.className = 'orb-2';
    
    const scanLine = document.createElement('div');
    scanLine.className = 'scan-line';
    
    bg.appendChild(orb1);
    bg.appendChild(orb2);
    bg.appendChild(scanLine);
    document.body.prepend(bg);
}

function initCursorParallax() {
    const sidebarLogo = document.querySelector('.sidebar-logo');
    if (!sidebarLogo) return;

    document.addEventListener('mousemove', (e) => {
        const x = (e.clientX / window.innerWidth - 0.5) * 10;
        const y = (e.clientY / window.innerHeight - 0.5) * 10; 
        
        gsap.to(sidebarLogo, {
            x: x,
            y: y,
            duration: 0.5,
            ease: "power2.out"
        });
    });
}

function playSplashScreen() {
    // Find the correct asset path (works from any page depth)
    const scriptTags = document.querySelectorAll('script[src]');
    let assetBase = '../assets/img/logo-transparent.png';
    // Try to detect depth
    const pathname = window.location.pathname;
    const depth = (pathname.match(/\//g) || []).length - 1;
    if (depth <= 1) {
        assetBase = 'frontend/assets/img/logo-transparent.png';
    }

    const splash = document.createElement('div');
    splash.id = 'splash-screen';
    splash.style.cssText = 'position:fixed;inset:0;background:#05070B;z-index:9999;display:flex;flex-direction:column;justify-content:center;align-items:center;overflow:hidden;';
    
    const logoWrapper = document.createElement('div');
    logoWrapper.style.cssText = 'position:relative;z-index:10;';
    
    const logoImg = document.createElement('img');
    logoImg.src = '../assets/img/logo-transparent.png';
    logoImg.onerror = function() {
        this.src = 'assets/img/logo-transparent.png';
    };
    logoImg.className = 'splash-logo';
    // Use padding to ensure the shield tip (bottom point) is never clipped
    logoImg.style.cssText = 'width:130px;height:160px;object-fit:contain;object-position:center;padding-bottom:10px;opacity:0;transform:scale(0.5);filter:drop-shadow(0 0 0px rgba(87,199,255,0));display:block;';
    
    logoWrapper.appendChild(logoImg);
    splash.appendChild(logoWrapper);
    
    const textWrapper = document.createElement('div');
    textWrapper.style.cssText = 'margin-top:2rem;text-align:center;z-index:10;';
    
    const shaText = document.createElement('div');
    shaText.style.cssText = 'font-family:"Space Grotesk",sans-serif;font-size:3.5rem;font-weight:700;letter-spacing:0.3em;color:white;display:flex;justify-content:center;gap:10px;';
    shaText.innerHTML = '<span class="sha-char" style="opacity:0;transform:translateY(30px);filter:blur(8px);display:inline-block;">S</span><span class="sha-char" style="opacity:0;transform:translateY(30px);filter:blur(8px);display:inline-block;">H</span><span class="sha-char" style="opacity:0;transform:translateY(30px);filter:blur(8px);display:inline-block;">A</span>';
    
    const subtitle = document.createElement('div');
    subtitle.style.cssText = 'font-family:"Inter",sans-serif;font-size:0.9rem;color:#57C7FF;letter-spacing:0.2em;opacity:0;margin-top:0.5rem;text-transform:uppercase;white-space:nowrap;';
    subtitle.textContent = 'PHISHING DETECTION SYSTEM';
    
    const poweredBy = document.createElement('div');
    poweredBy.style.cssText = 'font-size:0.7rem;color:#6b7280;letter-spacing:0.1em;opacity:0;margin-top:0.5rem;';
    poweredBy.textContent = 'POWERED BY AI SECURITY';
    
    textWrapper.appendChild(shaText);
    textWrapper.appendChild(subtitle);
    textWrapper.appendChild(poweredBy);
    splash.appendChild(textWrapper);
    
    document.body.appendChild(splash);
    
    const tl = gsap.timeline({
        onComplete: () => {
            gsap.to(splash, {
                opacity: 0,
                duration: 0.5,
                onComplete: () => {
                    splash.remove();
                    localStorage.setItem('splashDone', 'true');
                    playPageEntry();
                }
            });
        }
    });

    // 1. Shield fades in
    tl.to('.splash-logo', {
        opacity: 1,
        scale: 1,
        duration: 1.2,
        ease: "back.out(1.5)"
    })
    // 2. Shield glows
    .to('.splash-logo', {
        filter: "drop-shadow(0 0 30px rgba(87,199,255,0.8))",
        duration: 0.8,
        yoyo: true,
        repeat: 1
    }, "-=0.3")
    // 3. SHA letters
    .to('.sha-char', {
        opacity: 1,
        y: 0,
        filter: "blur(0px)",
        duration: 0.6,
        stagger: 0.15,
        ease: "power3.out"
    }, "-=0.4")
    // 4. Subtitle
    .to(subtitle, { opacity: 1, duration: 0.6 }, "-=0.2")
    // 5. Powered by
    .to(poweredBy, { opacity: 1, duration: 0.5 }, "-=0.3")
    // 6. Hold for 1.5s
    .to({}, {duration: 1.5})
    // 7. Exit
    .to([textWrapper], { opacity: 0, y: -20, duration: 0.4 })
    .to('.splash-logo', {
        scale: 0.3,
        y: -window.innerHeight / 2 + 60,
        x: -window.innerWidth / 2 + 80,
        opacity: 0,
        duration: 0.8,
        ease: "power3.inOut"
    }, "-=0.4");
}

function playPageEntry() {
    document.body.classList.add('app-ready');
    document.body.classList.remove('page-transitioning');

    // Safety net: ensure all structural elements are visible immediately
    // in case GSAP has any issue
    document.querySelectorAll('aside, main, header').forEach(el => {
        el.style.opacity = '1';
        el.style.visibility = 'visible';
    });
    
    const mainContent = document.querySelector('main');
    const sidebar = document.querySelector('aside');
    
    if (mainContent) {
        gsap.fromTo(mainContent, 
            { opacity: 0, y: 20 },
            { opacity: 1, y: 0, duration: 0.5, ease: "power2.out", clearProps: 'opacity,transform' }
        );
    }
    
    if (sidebar) {
        gsap.fromTo(sidebar,
            { opacity: 0, x: -20 },
            { opacity: 1, x: 0, duration: 0.4, ease: "power2.out", clearProps: 'opacity,transform' }
        );
    }

    // Animate only the inner content cards, not the structural sidebar/header
    const cards = document.querySelectorAll('main .glass-panel');
    if (cards.length > 0) {
        gsap.fromTo(cards, 
            { y: 20, opacity: 0 },
            { y: 0, opacity: 1, duration: 0.5, stagger: 0.07, ease: "power2.out", delay: 0.15, clearProps: 'opacity,transform' }
        );
    }
}

function initPageTransitions() {
    const links = document.querySelectorAll('aside nav a');
    links.forEach(link => {
        link.addEventListener('click', (e) => {
            const href = link.getAttribute('href');
            if (!href || href.startsWith('#') || link.target === '_blank') return;
            
            e.preventDefault();
            document.body.classList.add('page-transitioning');
            
            gsap.to('main', {
                opacity: 0,
                y: -15,
                filter: "blur(4px)",
                duration: 0.3,
                ease: "power2.in",
                onComplete: () => {
                    window.location.href = href;
                }
            });
        });
    });
}

/**
 * Scan Animation — laser beam inside the input field
 */
window.startScanAnimation = function(inputElement) {
    if (!inputElement) return;
    
    const laser = document.createElement('div');
    laser.style.cssText = 'position:absolute;top:0;left:0;height:100%;width:3px;background:linear-gradient(to bottom,transparent,#00D9FF,transparent);box-shadow:0 0 12px #00D9FF,0 0 24px #1E90FF;pointer-events:none;z-index:10;border-radius:2px;';
    
    const wrapper = inputElement.parentElement;
    wrapper.style.position = 'relative';
    wrapper.style.overflow = 'hidden';
    wrapper.style.borderRadius = window.getComputedStyle(inputElement).borderRadius;
    wrapper.appendChild(laser);
    
    gsap.fromTo(laser, 
        { x: 0, opacity: 0 },
        { x: wrapper.offsetWidth - 3, opacity: 1, duration: 1.5, repeat: -1, yoyo: true, ease: "power2.inOut" }
    );
    
    return laser;
};

window.stopScanAnimation = function(laser) {
    if (laser) {
        gsap.killTweensOf(laser);
        gsap.to(laser, { opacity: 0, duration: 0.3, onComplete: () => laser.remove() });
    }
};

window.playScanAnimation = function(resultBox, resultData, laserElement) {
    window.stopScanAnimation(laserElement);
    
    if (!resultBox) return;

    gsap.set(resultBox, { opacity: 0, scale: 0.95, y: 20 });
    resultBox.classList.remove('hidden');

    const tl = gsap.timeline();
    tl.to(resultBox, {
        opacity: 1,
        scale: 1,
        y: 0,
        duration: 0.5,
        ease: "back.out(1.7)"
    });

    if (resultData && resultData.status === 'phishing') {
        tl.call(() => {
            gsap.to(resultBox, {
                x: "random(-8, 8)",
                y: "random(-4, 4)",
                duration: 0.08,
                repeat: 6,
                yoyo: true,
                ease: "none",
                onComplete: () => gsap.set(resultBox, {x: 0, y: 0})
            });
            gsap.to(resultBox, {
                boxShadow: '0 0 40px rgba(239, 68, 68, 0.4)',
                duration: 0.3,
                yoyo: true,
                repeat: 1
            });
        });
    }
};

// Global Mouse Spotlight for Premium Cards
document.addEventListener('mousemove', (e) => {
    document.querySelectorAll('.premium-card').forEach(card => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        card.style.setProperty('--mouse-x', `${x}px`);
        card.style.setProperty('--mouse-y', `${y}px`);
    });
});
