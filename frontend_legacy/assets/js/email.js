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
    document.getElementById('logoutBtn').addEventListener('click', () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        window.location.href = '../login/index.html';
    });

    // Email Scanner Logic
    const scanBtn   = document.getElementById('scanEmailBtn');
    const scanInput = document.getElementById('emailContent');

    async function runScan() {
        const content = scanInput.value.trim();
        if (!content) return;

        const btnText   = document.getElementById('scanBtnText');
        const btnIcon   = document.getElementById('scanIcon');
        const resultBox = document.getElementById('scanResult');

        // Loading state
        btnText.textContent  = 'Queued...';
        btnIcon.className    = 'fa-solid fa-circle-notch fa-spin mr-2';
        scanBtn.disabled     = true;
        resultBox.classList.add('hidden');

        let dotCount = 0;
        const dotTimer = setInterval(() => {
            dotCount = (dotCount + 1) % 4;
            btnText.textContent = 'Analyzing' + '.'.repeat(dotCount || 1);
        }, 600);

        try {
            // pollJob handles Celery async (job_id) and sync fallback transparently
            const data = await pollJob('/scan/email', { content });

            const result = data.result;
            const score  = result.risk_score.toFixed(1);

            // Update UI
            resultBox.classList.remove('hidden');

            const rIcon   = document.getElementById('resultIcon');
            const rStatus = document.getElementById('resultStatus');
            const rScore  = document.getElementById('resultScore');

            if (result.status === 'safe') {
                resultBox.className = 'mt-8 p-6 rounded-xl border border-green-500/30 bg-green-500/5 transition-all block';
                rIcon.className     = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-green-500/20 text-green-400';
                rIcon.innerHTML     = '<i class="fa-solid fa-shield-check"></i>';
                rStatus.textContent = 'Safe / Benign';
                rStatus.className   = 'text-xl font-bold text-green-400';
            } else if (result.status === 'suspicious') {
                resultBox.className = 'mt-8 p-6 rounded-xl border border-yellow-500/30 bg-yellow-500/5 transition-all block';
                rIcon.className     = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-yellow-500/20 text-yellow-400';
                rIcon.innerHTML     = '<i class="fa-solid fa-triangle-exclamation"></i>';
                rStatus.textContent = 'Suspicious';
                rStatus.className   = 'text-xl font-bold text-yellow-400';
            } else {
                resultBox.className = 'mt-8 p-6 rounded-xl border border-red-500/30 bg-red-500/5 transition-all block';
                rIcon.className     = 'w-12 h-12 rounded-full flex items-center justify-center text-xl mr-4 bg-red-500/20 text-red-400';
                rIcon.innerHTML     = '<i class="fa-solid fa-skull-crossbones"></i>';
                rStatus.textContent = 'Critical Phishing Threat';
                rStatus.className   = 'text-xl font-bold text-red-400';
            }

            rScore.textContent = `Risk Score: ${score}/100`;

            // Show real NLP features from the API response
            const featuresBox = document.getElementById('emailFeatures');
            if (result.features) {
                featuresBox.classList.remove('hidden');
                featuresBox.innerHTML = '';

                const f     = result.features;
                const items = [
                    { label: 'Urgency Keywords',  value: f.urgency_keyword_count   ?? 0,      icon: 'fa-clock' },
                    { label: 'Financial Keywords', value: f.financial_keyword_count ?? 0,      icon: 'fa-money-bill' },
                    { label: 'Suspicious Links',   value: f.link_count              ?? 0,      icon: 'fa-link' },
                    { label: 'IP-Based Link',      value: f.has_ip_link ? 'Yes' : 'No',        icon: 'fa-network-wired' },
                    { label: 'Suspicious Sender',  value: f.suspicious_sender ? 'Yes' : 'No',  icon: 'fa-user-secret' },
                    { label: 'Body Length',        value: (f.body_length ?? 0) + ' chars',     icon: 'fa-align-left' },
                ];

                items.forEach(item => {
                    featuresBox.innerHTML += `
                        <div class="bg-cyber-800/50 p-3 rounded-lg border border-cyber-600 flex items-center justify-between">
                            <span class="text-gray-400 text-sm"><i class="fa-solid ${item.icon} mr-2"></i> ${item.label}</span>
                            <span class="text-white font-medium">${item.value}</span>
                        </div>
                    `;
                });
            } else {
                featuresBox.classList.add('hidden');
            }

            // Explainability rendering
            const explanationDiv = document.getElementById('scanExplanation');
            const evidenceList   = document.getElementById('evidenceList');
            if (result.explanation && result.explanation.evidence && result.explanation.evidence.length > 0) {
                evidenceList.innerHTML = '';
                result.explanation.evidence.forEach(item => {
                    let color = 'text-gray-400';
                    if (item.severity === 'CRITICAL')     color = 'text-red-500';
                    else if (item.severity === 'HIGH')    color = 'text-red-400';
                    else if (item.severity === 'MEDIUM')  color = 'text-yellow-400';
                    else if (item.severity === 'LOW')     color = 'text-blue-400';

                    const li        = document.createElement('li');
                    li.className    = 'text-sm text-gray-400 flex items-start gap-2';
                    li.innerHTML    = `<i class="fa-solid fa-circle text-[8px] mt-1.5 ${color}"></i> <span><strong class="text-gray-300">[${item.category}]</strong> ${escapeHtml(item.description)}</span>`;
                    evidenceList.appendChild(li);
                });
                explanationDiv.classList.remove('hidden');
            } else {
                explanationDiv.classList.add('hidden');
            }

        } catch (error) {
            alert('Analysis failed: ' + error.message);
        } finally {
            clearInterval(dotTimer);
            btnText.textContent = 'Analyze Content';
            btnIcon.className   = 'fa-solid fa-envelope-open-text mr-2'; // Fix 1: valid FA icon
            scanBtn.disabled    = false;
        }
    }

    if (scanBtn && scanInput) {
        // Button click
        scanBtn.addEventListener('click', runScan);

        // Fix 4: Ctrl+Enter or Cmd+Enter triggers scan from the textarea
        scanInput.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                runScan();
            }
        });
    }
});

function escapeHtml(unsafe) {
    return (unsafe || '').toString()
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}


// ── Phase 14 Email Forensics Panel ────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    const main = document.querySelector('main') || document.body;
    if (!main || document.getElementById('shaForensicsPanel')) return;

    const panel = document.createElement('section');
    panel.id = 'shaForensicsPanel';
    panel.className = 'mt-8 p-6 rounded-2xl border border-slate-800 bg-slate-900/60';
    panel.innerHTML = `
        <h3 class="text-lg font-semibold text-white mb-2">Email Forensics (SPF / DKIM / DMARC &amp; Attachments)</h3>
        <p class="text-xs text-slate-400 mb-4">Run deep header, Reply-To mismatch, URL, and attachment safety analysis via /api/scan/email/forensics.</p>
        <textarea id="forensicsRawInput" rows="4" placeholder="Paste raw email headers/body..." class="w-full p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-200 mb-3"></textarea>
        <button id="runForensicsBtn" type="button" class="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold">Run Email Forensics</button>
        <pre id="forensicsOutput" class="mt-4 p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-300 hidden overflow-x-auto"></pre>
    `;
    main.appendChild(panel);

    document.getElementById('runForensicsBtn').addEventListener('click', async () => {
        const raw = document.getElementById('forensicsRawInput').value.trim();
        const out = document.getElementById('forensicsOutput');
        if (!raw) return;
        out.classList.remove('hidden');
        out.textContent = 'Analyzing...';
        try {
            const res = await fetchApi('/scan/email/forensics', {
                method: 'POST',
                body: JSON.stringify({ raw_email: raw }),
            });
            out.textContent = JSON.stringify(res, null, 2);
        } catch (err) {
            out.textContent = 'Error: ' + err.message;
        }
    });
});
