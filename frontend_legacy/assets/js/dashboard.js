document.addEventListener('DOMContentLoaded', () => {
    // Auth Check
    const token = localStorage.getItem('access_token');
    const user = JSON.parse(localStorage.getItem('user'));
    
    if (!token) {
        window.location.href = '../login/index.html';
        return;
    }

    if (user) {
        document.getElementById('navUsername').textContent = user.username;
    }

    // Logout
    document.getElementById('logoutBtn').addEventListener('click', async () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        localStorage.removeItem('splashDone'); // Reset splash so next login shows it fresh
        
        // Notify extension to logout silently
        try {
            const config = await fetchApi('/auth/config');
            if (config.extension_id && typeof chrome !== 'undefined' && chrome.runtime) {
                chrome.runtime.sendMessage(config.extension_id, { type: 'SHA_LOGOUT' });
            }
        } catch (e) {
            console.warn('Logout extension sync failed:', e);
        }

        window.location.href = '../login/index.html';
    });

    // Load real stats from backend
    loadStats();

    // Load live charts from backend (no hardcoded data!)
    loadCharts();

    // Load real recent scans into the table
    loadRecentScans();

    // URL Scanner Logic
    const scanBtn = document.getElementById('scanBtn');
    const scanInput = document.getElementById('scanUrlInput');
    
    if (scanBtn && scanInput) {
        scanBtn.addEventListener('click', async () => {
            const url = scanInput.value.trim();
            if (!url) return;
            
            const btnText = document.getElementById('scanBtnText');
            const btnIcon = document.getElementById('scanIcon');
            const resultBox = document.getElementById('scanResult');
            let laserElement;
            if (window.startScanAnimation) {
                laserElement = window.startScanAnimation(scanInput);
            }
            
            // Loading state
            btnText.textContent = 'Queued...';
            btnIcon.className = 'fa-solid fa-circle-notch fa-spin mr-2';
            scanBtn.disabled = true;
            resultBox.classList.add('hidden');

            let dotCount = 0;
            const dotTimer = setInterval(() => {
                dotCount = (dotCount + 1) % 4;
                btnText.textContent = 'Analyzing' + '.'.repeat(dotCount || 1);
            }, 600);
            
            try {
                const data = await pollJob('/scan/url', { url });
                
                const result = data.result;
                const score  = result.risk_score.toFixed(1);

                // Fetch verified explanation & timeline if scan_id is present
                const scanId = result.id || data.scan_id;
                if (scanId) {
                    Promise.allSettled([
                        fetchApi('/scan/explain', { method: 'POST', body: JSON.stringify({ scan_id: scanId }) }),
                        fetchApi(`/scan/${scanId}/timeline`)
                    ]).then(([expRes, tlRes]) => {
                        let extra = document.getElementById('aegisExplainTimeline');
                        if (!extra) {
                            extra = document.createElement('div');
                            extra.id = 'aegisExplainTimeline';
                            extra.className = 'mt-4 pt-3 border-t border-slate-700/50 text-xs text-slate-300 space-y-2';
                            resultBox.appendChild(extra);
                        }
                        const parts = [];
                        if (expRes.status === 'fulfilled' && expRes.value?.summary) {
                            parts.push(`<p><strong class="text-sky-400">Verified Summary:</strong> ${expRes.value.summary}</p>`);
                        }
                        if (tlRes.status === 'fulfilled' && Array.isArray(tlRes.value?.events) && tlRes.value.events.length) {
                            const items = tlRes.value.events.map(e => `<li>${e.description}${e.timestamp ? ` (${e.timestamp})` : ''}</li>`).join('');
                            parts.push(`<div><strong class="text-sky-400">Investigation Timeline:</strong><ul class="list-disc list-inside mt-1 text-slate-400">${items}</ul></div>`);
                        }
                        extra.innerHTML = parts.join('');
                    });
                }
                
                resultBox.classList.remove('hidden');
                
                const rIcon   = document.getElementById('resultIcon');
                const rStatus = document.getElementById('resultStatus');
                const rScore  = document.getElementById('resultScore');
                
                if (result.status === 'safe') {
                    resultBox.className = 'mt-6 p-6 rounded-xl border border-green-500/30 bg-green-500/5 transition-all block';
                    rIcon.className = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-green-500/20 text-green-400';
                    rIcon.innerHTML = '<i class="fa-solid fa-shield-check"></i>';
                    rStatus.textContent = 'Safe / Benign';
                    rStatus.className = 'text-xl font-bold text-green-400';
                } else if (result.status === 'suspicious') {
                    resultBox.className = 'mt-6 p-6 rounded-xl border border-yellow-500/30 bg-yellow-500/5 transition-all block';
                    rIcon.className = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-yellow-500/20 text-yellow-400';
                    rIcon.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i>';
                    rStatus.textContent = 'Suspicious';
                    rStatus.className = 'text-xl font-bold text-yellow-400';
                } else {
                    resultBox.className = 'mt-6 p-6 rounded-xl border border-red-500/30 bg-red-500/5 transition-all block';
                    rIcon.className = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-red-500/20 text-red-400';
                    rIcon.innerHTML = '<i class="fa-solid fa-skull-crossbones"></i>';
                    rStatus.textContent = 'Critical Phishing Threat';
                    rStatus.className = 'text-xl font-bold text-red-400';
                }

                const cacheHint = (data.result && data.result.cache_hit)
                    ? ' <span class="text-xs text-blue-400 ml-2"><i class="fa-solid fa-bolt"></i> Cached</span>'
                    : '';
                rScore.innerHTML = `Risk Score: ${score}/100${cacheHint}`;

                // Refresh stats + charts + recent scans table after each scan
                loadStats();
                loadCharts();
                loadRecentScans();
                
                // Explainability rendering
                const explanationDiv = document.getElementById('scanExplanation');
                const evidenceList = document.getElementById('evidenceList');
                if (result.explanation && result.explanation.evidence && result.explanation.evidence.length > 0) {
                    evidenceList.innerHTML = '';
                    result.explanation.evidence.forEach(item => {
                        let color = 'text-gray-400';
                        if (item.severity === 'CRITICAL') color = 'text-red-500';
                        else if (item.severity === 'HIGH') color = 'text-red-400';
                        else if (item.severity === 'MEDIUM') color = 'text-yellow-400';
                        else if (item.severity === 'LOW') color = 'text-blue-400';
                        
                        const li = document.createElement('li');
                        li.className = 'text-sm text-gray-400 flex items-start gap-2';
                        li.innerHTML = `<i class="fa-solid fa-circle text-[8px] mt-1.5 ${color}"></i> <span><strong class="text-gray-300">[${item.category}]</strong> ${escapeHtml(item.description)}</span>`;
                        evidenceList.appendChild(li);
                    });
                    explanationDiv.classList.remove('hidden');
                } else {
                    explanationDiv.classList.add('hidden');
                }

                // Trigger the premium GSAP animation for the result box
                if (window.playScanAnimation) {
                    window.playScanAnimation(resultBox, result, laserElement);
                }
                
            } catch (error) {
                alert('Scan failed: ' + error.message);
            } finally {
                clearInterval(dotTimer);
                btnText.textContent = 'Scan Target';
                btnIcon.className = 'fa-solid fa-crosshairs';
                scanBtn.disabled = false;
            }
        });
    }

    // ── Header Quick Scan Input ────────────────────────────────────────────────
    // Pressing Enter in the header bar pre-fills the main scan input, scrolls
    // to the hero section, and fires the scan — so it's not decorative.
    const headerQuickInput = document.getElementById('headerQuickScanInput');
    if (headerQuickInput && scanInput && scanBtn) {
        headerQuickInput.addEventListener('keydown', (e) => {
            if (e.key !== 'Enter') return;
            const val = headerQuickInput.value.trim();
            if (!val) return;
            // Mirror value into the main input
            scanInput.value = val;
            headerQuickInput.value = '';
            // Scroll hero section into view, then trigger scan
            scanInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setTimeout(() => scanBtn.click(), 300); // small delay to let scroll settle
        });
    }
});

// ── Chart instances (kept so we can update them) ─────────────────────────────
let timelineChart = null;
let distributionChart = null;

async function loadCharts() {
    // Common Chart.js defaults
    Chart.defaults.color = '#9ca3af';
    Chart.defaults.font.family = 'Inter';

    try {
        // Fetch live data from backend
        const [timelineData, distData] = await Promise.all([
            fetchApi('/reports/timeline'),
            fetchApi('/reports/distribution'),
        ]);

        // ── Timeline Chart ──────────────────────────────────────────────────
        const ctxTimeline = document.getElementById('timelineChart').getContext('2d');

        const gradientBlue = ctxTimeline.createLinearGradient(0, 0, 0, 400);
        gradientBlue.addColorStop(0, 'rgba(59, 130, 246, 0.5)');
        gradientBlue.addColorStop(1, 'rgba(59, 130, 246, 0.0)');

        const gradientRed = ctxTimeline.createLinearGradient(0, 0, 0, 400);
        gradientRed.addColorStop(0, 'rgba(239, 68, 68, 0.5)');
        gradientRed.addColorStop(1, 'rgba(239, 68, 68, 0.0)');

        if (timelineChart) {
            // Update existing chart in-place (no flicker)
            timelineChart.data.labels = timelineData.labels;
            timelineChart.data.datasets[0].data = timelineData.safe;
            timelineChart.data.datasets[1].data = timelineData.threats;
            timelineChart.update('none');
        } else {
            timelineChart = new Chart(ctxTimeline, {
                type: 'line',
                data: {
                    labels: timelineData.labels,
                    datasets: [
                        {
                            label: 'Safe URLs',
                            data: timelineData.safe,
                            borderColor: '#3b82f6',
                            backgroundColor: gradientBlue,
                            borderWidth: 2,
                            tension: 0.4,
                            fill: true,
                            pointBackgroundColor: '#0a0a0f',
                            pointBorderColor: '#3b82f6'
                        },
                        {
                            label: 'Threats Detected',
                            data: timelineData.threats,
                            borderColor: '#ef4444',
                            backgroundColor: gradientRed,
                            borderWidth: 2,
                            tension: 0.4,
                            fill: true,
                            pointBackgroundColor: '#0a0a0f',
                            pointBorderColor: '#ef4444'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: { boxWidth: 10, usePointStyle: true }
                        }
                    },
                    scales: {
                        y: {
                            grid: { color: 'rgba(255, 255, 255, 0.05)' },
                            border: { display: false },
                            ticks: { precision: 0 }
                        },
                        x: {
                            grid: { display: false },
                            border: { color: 'rgba(255, 255, 255, 0.05)' }
                        }
                    },
                    interaction: { intersect: false, mode: 'index' },
                }
            });
        }

        // ── Distribution Donut Chart ────────────────────────────────────────
        const ctxDist = document.getElementById('distributionChart').getContext('2d');
        const total = distData.total;

        // Update center label
        const centerLabel = document.getElementById('chartCenterTotal');
        if (centerLabel) centerLabel.textContent = total.toLocaleString();
        const centerSub = document.getElementById('chartCenterSub');
        if (centerSub) centerSub.textContent = 'My Scans';

        if (distributionChart) {
            distributionChart.data.datasets[0].data = [distData.safe, distData.suspicious, distData.phishing];
            distributionChart.update('none');
        } else {
            distributionChart = new Chart(ctxDist, {
                type: 'doughnut',
                data: {
                    labels: ['Safe', 'Suspicious', 'Phishing'],
                    datasets: [{
                        data: [distData.safe, distData.suspicious, distData.phishing],
                        backgroundColor: ['#10b981', '#f59e0b', '#ef4444'],
                        borderWidth: 0,
                        hoverOffset: 4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '75%',
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: { padding: 20, boxWidth: 10, usePointStyle: true }
                        }
                    }
                }
            });
        }

    } catch (err) {
        console.error('Failed to load chart data:', err);
    }
}

// Animate a number counting up from 0 to target value
function animateCount(el, target, isFloat = false, suffix = '') {
    const duration = 1200; // ms
    const steps = 60;
    const interval = duration / steps;
    let current = 0;
    const increment = target / steps;

    const timer = setInterval(() => {
        current += increment;
        if (current >= target) {
            current = target;
            clearInterval(timer);
        }
        el.textContent = isFloat
            ? current.toFixed(1) + suffix
            : Math.round(current).toLocaleString() + suffix;
    }, interval);
}

async function loadStats() {
    try {
        const stats = await fetchApi('/reports/stats');

        // Animate count-up for each card
        animateCount(document.getElementById('statTotalScans'), stats.total_scans);
        animateCount(document.getElementById('statThreats'), stats.threats_blocked);
        animateCount(document.getElementById('statSafe'), stats.safe_urls);
        animateCount(document.getElementById('statAccuracy'), stats.ml_accuracy, true, '%');

        // Update sub-labels
        const safeNote = document.getElementById('statSafeNote');
        if (safeNote) safeNote.textContent = `${stats.safety_rate}% safety rate`;

        const totalNote = document.getElementById('statTotalScansNote');
        if (totalNote) {
            totalNote.innerHTML = `<i class="fa-solid fa-circle-check mr-1"></i> Live data`;
            totalNote.className = 'text-xs text-green-400 mt-4 flex items-center';
        }

        const threatsNote = document.getElementById('statThreatsNote');
        if (threatsNote) {
            const level = stats.threats_blocked === 0 ? 'All Clear' :
                          stats.threats_blocked < 5  ? 'Low threat level' : 'Active threat level';
            threatsNote.innerHTML = `<i class="fa-solid fa-triangle-exclamation mr-1"></i> ${level}`;
        }

    } catch (err) {
        // Show graceful error state
        ['statTotalScans', 'statThreats', 'statSafe', 'statAccuracy'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.textContent = '—';
        });
        const totalNote = document.getElementById('statTotalScansNote');
        if (totalNote) {
            totalNote.innerHTML = `<i class="fa-solid fa-exclamation-circle mr-1"></i> Failed to load`;
            totalNote.className = 'text-xs text-red-400 mt-4 flex items-center';
        }
        console.error('Failed to load stats:', err);
    }
}

function escapeHtml(unsafe) {
    return (unsafe || '').toString()
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

async function loadRecentScans() {
    const tbody = document.getElementById('recentScansBody');
    if (!tbody) return;

    try {
        const scans = await fetchApi('/reports/history');
        const recent = scans.slice(0, 5); // Show only latest 5

        if (recent.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="5" class="text-center py-8 text-gray-500">
                        <i class="fa-solid fa-ghost mr-2"></i> No scans yet — run your first scan above!
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = '';

        recent.forEach(scan => {
            const safeTarget = escapeHtml(scan.target);
            const displayTarget = safeTarget.length > 52 ? safeTarget.substring(0, 49) + '...' : safeTarget;

            let barColor = 'bg-green-500';
            let scoreColor = 'text-green-400';
            if (scan.risk_score > 40) { barColor = 'bg-yellow-500'; scoreColor = 'text-yellow-400'; }
            if (scan.risk_score > 75) { barColor = 'bg-red-500'; scoreColor = 'text-red-400'; }

            const badges = {
                safe:       `<span class="px-2.5 py-1 bg-green-500/10 text-green-400 border border-green-500/20 rounded text-xs font-medium uppercase tracking-wider">Benign</span>`,
                suspicious: `<span class="px-2.5 py-1 bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 rounded text-xs font-medium uppercase tracking-wider">Suspicious</span>`,
                phishing:   `<span class="px-2.5 py-1 bg-red-500/10 text-red-400 border border-red-500/20 rounded text-xs font-medium uppercase tracking-wider">Phishing</span>`
            };
            const badge = badges[scan.status] || badges.safe;

            const typeIcon = scan.scan_type === 'url'
                ? `<i class="fa-solid fa-globe text-blue-400 mr-1"></i> URL`
                : `<i class="fa-solid fa-envelope text-purple-400 mr-1"></i> Email`;

            const tr = document.createElement('tr');
            tr.className = 'hover:bg-cyber-800/30 transition-colors';
            tr.innerHTML = `
                <td class="px-6 py-4">
                    <span class="text-white font-medium block truncate max-w-xs" title="${safeTarget}">${displayTarget}</span>
                </td>
                <td class="px-6 py-4 text-gray-400 text-xs">${typeIcon}</td>
                <td class="px-6 py-4">
                    <div class="w-28 bg-cyber-800 rounded-full h-2 mt-1">
                        <div class="${barColor} h-2 rounded-full" style="width: ${scan.risk_score}%"></div>
                    </div>
                    <span class="text-xs ${scoreColor} mt-1 block">${scan.risk_score}/100</span>
                </td>
                <td class="px-6 py-4">${badge}</td>
                <td class="px-6 py-4 text-right text-xs text-gray-500">${scan.created_at}</td>
            `;
            tbody.appendChild(tr);
        });

    } catch (err) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center py-8 text-red-400">
                    <i class="fa-solid fa-triangle-exclamation mr-2"></i> Failed to load recent scans.
                </td>
            </tr>`;
        console.error('Failed to load recent scans:', err);
    }
}


// ── Threat Graph & Sandbox Quick Panels ───────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const main = document.querySelector('main') || document.body;
    if (!main || document.getElementById('shaAdvancedPanels')) return;

    const wrap = document.createElement('section');
    wrap.id = 'shaAdvancedPanels';
    wrap.className = 'mt-8 grid grid-cols-1 lg:grid-cols-2 gap-6';
    wrap.innerHTML = `
        <div class="p-6 rounded-2xl border border-slate-800 bg-slate-900/60">
            <h3 class="text-base font-semibold text-white mb-2">Threat Intelligence Graph</h3>
            <div class="flex gap-2 mb-3">
                <input id="tgSearchInput" type="text" placeholder="Search domain, URL, or IP..." class="flex-1 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-200" />
                <button id="tgSearchBtn" type="button" class="px-3 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold">Search</button>
            </div>
            <pre id="tgOutput" class="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-300 max-h-48 overflow-y-auto">Enter a query and click Search.</pre>
        </div>
        <div class="p-6 rounded-2xl border border-slate-800 bg-slate-900/60">
            <h3 class="text-base font-semibold text-white mb-2">File Analysis Sandbox</h3>
            <div class="flex gap-2 mb-3 items-center">
                <input id="sbFileInput" type="file" class="flex-1 text-xs text-slate-300" />
                <button id="sbSubmitBtn" type="button" class="px-3 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold">Submit</button>
            </div>
            <pre id="sbOutput" class="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-300 max-h-48 overflow-y-auto">Upload a file to compute SHA-256 and register a sandbox job.</pre>
        </div>
    `;
    main.appendChild(wrap);

    document.getElementById('tgSearchBtn').addEventListener('click', async () => {
        const q = encodeURIComponent(document.getElementById('tgSearchInput').value.trim());
        const out = document.getElementById('tgOutput');
        out.textContent = 'Searching...';
        try {
            const res = await fetchV1(`/threat-graph/search?q=${q}`);
            out.textContent = JSON.stringify(res, null, 2);
        } catch (err) {
            out.textContent = 'Error: ' + err.message;
        }
    });

    document.getElementById('sbSubmitBtn').addEventListener('click', async () => {
        const fileInput = document.getElementById('sbFileInput');
        const out = document.getElementById('sbOutput');
        if (!fileInput.files.length) return;
        out.textContent = 'Submitting...';
        try {
            const fd = new FormData();
            fd.append('file', fileInput.files[0]);
            const token = localStorage.getItem('access_token');
            const headers = token ? { Authorization: `Bearer ${token}` } : {};
            const resp = await fetch('/api/v1/sandbox/submit', { method: 'POST', credentials: 'include', headers, body: fd });
            const data = await resp.json();
            out.textContent = JSON.stringify(data, null, 2);
        } catch (err) {
            out.textContent = 'Error: ' + err.message;
        }
    });
});


// ── Post-Login Stealth Reveal Intro (Dashboard Only) ──────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    if (sessionStorage.getItem('sha_post_login_intro_seen')) return;
    sessionStorage.setItem('sha_post_login_intro_seen', '1');

    const style = document.createElement('style');
    style.textContent = `
        @keyframes stealthSheen {
            0%   { transform: translateX(-140%) skewX(-25deg); opacity: 0; }
            25%  { opacity: 0.65; }
            100% { transform: translateX(160%) skewX(-25deg); opacity: 0; }
        }
        .stealth-sheen {
            background: linear-gradient(90deg, transparent, rgba(255,255,255,0.28), transparent);
            animation: stealthSheen 0.9s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }
    `;
    document.head.appendChild(style);

    const overlay = document.createElement('div');
    overlay.id = 'shaIntroOverlay';
    overlay.className = 'fixed inset-0 z-50 flex items-center justify-center bg-black';
    overlay.innerHTML = `
        <button id="skipIntroBtn" type="button" class="absolute top-6 right-6 text-xs tracking-widest uppercase text-slate-500 hover:text-slate-200 transition-colors">Skip</button>
        <div class="relative flex flex-col items-center">
            <div class="relative w-36 h-36 overflow-hidden flex items-center justify-center">
                <svg id="introEyes" viewBox="0 0 120 120" class="absolute inset-0 w-full h-full opacity-0">
                    <path d="M44 48 Q50 45 54 51 Q48 54 44 48 Z" fill="#ffffff"/>
                    <path d="M76 48 Q70 45 66 51 Q72 54 76 48 Z" fill="#ffffff"/>
                </svg>
                <img id="introCatLogo" src="../assets/img/logo.svg" alt="SHA" class="w-36 h-36 object-contain opacity-0" />
                <div id="introSheen" class="pointer-events-none absolute inset-y-0 w-20 opacity-0"></div>
            </div>
            <div id="introBrandTitle" class="mt-3 text-center opacity-0 translate-y-2">
                <div class="text-2xl font-bold tracking-[0.28em] text-white">SHA CORE</div>
                <div class="text-[11px] uppercase tracking-[0.22em] text-slate-400 mt-1">Threat Intelligence</div>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);

    const finish = () => {
        overlay.style.transition = 'opacity 0.35s ease';
        overlay.style.opacity = '0';
        setTimeout(() => overlay.remove(), 360);
    };
    document.getElementById('skipIntroBtn').addEventListener('click', finish);

    const eyes = document.getElementById('introEyes');
    const logo = document.getElementById('introCatLogo');
    const sheen = document.getElementById('introSheen');
    const title = document.getElementById('introBrandTitle');

    setTimeout(() => { eyes.style.transition = 'opacity 0.3s ease'; eyes.style.opacity = '1'; }, 50);
    setTimeout(() => { sheen.classList.add('stealth-sheen'); }, 350);
    setTimeout(() => { logo.style.transition = 'opacity 0.55s ease'; logo.style.opacity = '1'; }, 450);
    setTimeout(() => { title.style.transition = 'all 0.35s ease'; title.style.opacity = '1'; title.style.transform = 'translateY(0)'; }, 800);
    setTimeout(finish, 1650);
});
