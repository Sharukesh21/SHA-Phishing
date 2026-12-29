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

    // Load History
    loadHistory();
    
    document.getElementById('refreshBtn').addEventListener('click', () => {
        loadHistory();
    });
});

function escapeHtml(unsafe) {
    return (unsafe || '').toString()
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

async function loadHistory() {
    const tbody = document.getElementById('historyTableBody');
    const countSpan = document.getElementById('scanCount');
    
    tbody.innerHTML = `
        <tr>
            <td colspan="5" class="text-center py-12 text-gray-500">
                <i class="fa-solid fa-circle-notch fa-spin text-2xl mb-2"></i>
                <p>Retrieving intel...</p>
            </td>
        </tr>
    `;
    
    try {
        const scans = await fetchApi('/reports/history');
        
        if (scans.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="5" class="text-center py-12 text-gray-500">
                        <i class="fa-solid fa-ghost text-2xl mb-2"></i>
                        <p>No scans found in your history.</p>
                    </td>
                </tr>
            `;
            countSpan.textContent = '0 records';
            return;
        }
        
        countSpan.textContent = `${scans.length} recent records`;
        tbody.innerHTML = '';
        
        scans.forEach(scan => {
            const safeTarget = escapeHtml(scan.target);
            
            // Target truncate logic
            let displayTarget = safeTarget;
            if (displayTarget.length > 50) {
                displayTarget = displayTarget.substring(0, 47) + '...';
            }
            
            // Icon and colors based on type
            let iconStr = scan.scan_type === 'url' ? '<i class="fa-solid fa-globe text-blue-400 mr-2"></i>' : '<i class="fa-solid fa-envelope text-purple-400 mr-2"></i>';
            let typeLabel = scan.scan_type === 'url' ? 'URL' : 'Email';
            
            // Score progress bar
            let scoreColor = 'bg-green-500';
            if (scan.risk_score > 40) scoreColor = 'bg-yellow-500';
            if (scan.risk_score > 75) scoreColor = 'bg-red-500';
            
            // Status badge
            let badgeHtml = '';
            if (scan.status === 'safe') {
                badgeHtml = `<span class="px-2.5 py-1 bg-green-500/10 text-green-400 border border-green-500/20 rounded text-xs font-medium uppercase tracking-wider">Benign</span>`;
            } else if (scan.status === 'suspicious') {
                badgeHtml = `<span class="px-2.5 py-1 bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 rounded text-xs font-medium uppercase tracking-wider">Suspicious</span>`;
            } else {
                badgeHtml = `<span class="px-2.5 py-1 bg-red-500/10 text-red-400 border border-red-500/20 rounded text-xs font-medium uppercase tracking-wider">Phishing</span>`;
            }
            
            const tr = document.createElement('tr');
            tr.className = 'hover:bg-cyber-800/30 transition-colors';
            
            tr.innerHTML = `
                <td class="px-6 py-4">
                    <div class="flex items-center">
                        <span class="text-white font-medium block truncate max-w-sm" title="${safeTarget}">${iconStr}${displayTarget}</span>
                    </div>
                </td>
                <td class="px-6 py-4 text-gray-400">
                    ${typeLabel}
                </td>
                <td class="px-6 py-4 text-gray-400">
                    ${scan.created_at}
                </td>
                <td class="px-6 py-4">
                    <div class="w-full bg-cyber-800 rounded-full h-2 mt-2">
                        <div class="${scoreColor} h-2 rounded-full" style="width: ${scan.risk_score}%"></div>
                    </div>
                    <span class="text-xs text-gray-400 mt-1 block">${scan.risk_score}/100</span>
                </td>
                <td class="px-6 py-4">
                    ${badgeHtml}
                </td>
            `;
            
            tbody.appendChild(tr);
        });
        
    } catch (error) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center py-12 text-red-400">
                    <i class="fa-solid fa-triangle-exclamation text-2xl mb-2"></i>
                    <p>Failed to load history: ${error.message}</p>
                </td>
            </tr>
        `;
    }
}
